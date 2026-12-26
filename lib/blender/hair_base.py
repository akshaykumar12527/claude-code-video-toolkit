"""Refit a painted head in memory and leave its facial controls and rig in place."""

from __future__ import annotations

import json

import bpy
import numpy as np

from hair import _colours
from hair_fit import Head, reshape


def coords(data):
    a = np.empty(3 * len(data), dtype=np.float32)
    data.foreach_get("co", a)
    return a.reshape(-1, 3)


def put(data, array):
    data.foreach_set("co", np.ascontiguousarray(array, dtype=np.float32).ravel())


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def coat(body, colour, strength):
    me = body.data
    name = "Scalp colour"
    attr = me.color_attributes.get(name)
    if attr is None:
        attr = me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
        for idx, m in enumerate(list(me.materials)):
            material = m.copy()
            me.materials[idx] = material
            tree = material.node_tree
            shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
            base = shader.inputs["Base Color"]
            old = base.links[0].from_socket
            vertex = tree.nodes.new("ShaderNodeVertexColor")
            vertex.layer_name = attr.name
            vertex.location = shader.location.x - 560, shader.location.y + 340
            mix = tree.nodes.new("ShaderNodeMixRGB")
            mix.location = shader.location.x - 255, shader.location.y + 280
            tree.links.new(vertex.outputs["Alpha"], mix.inputs[0])
            tree.links.new(old, mix.inputs[1])
            tree.links.new(vertex.outputs["Color"], mix.inputs[2])
            tree.links.new(mix.outputs[0], base)
    rgba = np.column_stack([linear(colour), strength])
    attr.data.foreach_set("color", rgba.astype("f").ravel())
    me.update()


def move(mesh, delta):
    if mesh.shape_keys:
        for key in mesh.shape_keys.key_blocks:
            put(key.data, coords(key.data) + delta)
    put(mesh.vertices, coords(mesh.vertices) + delta)
    mesh.update()


def weights(body, rig, region):
    bones = {
        g.index
        for g in body.vertex_groups
        if g.name in rig.data.bones and rig.data.bones[g.name].use_deform
    }
    ids = np.flatnonzero(region).tolist()
    for g in body.vertex_groups:
        if g.index in bones and g.name != "neck":
            g.remove(ids)
    body.vertex_groups["neck"].add(ids, 1.0, "REPLACE")


class Bare:
    """Inspect an isolated ClayPerson. reshape() and apply() edit it in place."""

    def __init__(self, person):
        self.person = person
        self.objects = []
        self.anchors = []
        self.body = body = person.body
        me = body.data
        if me.users != 1 or body.mode != "OBJECT":
            raise ValueError("Use a single-user mesh in object mode")
        if me.attributes.get("Scalp colour") is not None:
            raise ValueError("Fit one style to a fresh copy of the character")
        if "face" not in body or "neck" not in body.vertex_groups or not me.uv_layers.active:
            raise ValueError("Expected a fitted painted head with landmarks, UVs and a neck group")
        if not me.shape_keys or not all(
            me.shape_keys.key_blocks.get("brow_" + action + "." + side)
            for action in ("up", "tilt")
            for side in ("R", "L")
        ):
            raise ValueError("Expected a fitted face with painted brow controls")
        keys = me.shape_keys
        if not keys.use_relative or any(
            key.relative_key != keys.reference_key or key.vertex_group or key.mute
            for key in list(keys.key_blocks)[1:]
            if key.name.startswith("brow_") or key.name in ("jaw", "smile", "pucker", "frown")
        ):
            raise ValueError("Use the original relative facial keys without masks")
        if not me.materials or any(slot.link != "DATA" for slot in body.material_slots):
            raise ValueError("Expected textured mesh materials")
        for material in me.materials:
            nodes = material.node_tree.nodes if material and material.use_nodes else ()
            bs = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
            if bs is None or not bs.inputs["Base Color"].is_linked:
                raise ValueError("Expected textured Principled materials")
        deform = {
            group.name
            for group in body.vertex_groups
            if group.name in person.rig.data.bones and person.rig.data.bones[group.name].use_deform
        }
        if "neck" not in deform:
            raise ValueError("Expected a deforming neck bone")
        bones = {group.index for group in body.vertex_groups if group.name in deform}
        totals = np.array([sum(m.weight for m in v.groups if m.group in bones) for v in me.vertices])
        if not np.all(np.abs(totals - 1) <= 0.0001):
            raise ValueError("Check body weights before fitting hair")
        self.frame = frame = Head(json.loads(body["face"]))
        self.rest = co = coords(me.vertices)
        self.p = p = frame.local(co)
        self.colour, self.known = _colours(body)
        if not self.known.all():
            raise ValueError("Missing texture samples on the fitted mesh")
        gi = body.vertex_groups["neck"].index
        self.w = np.array([sum(m.weight for m in v.groups if m.group == gi) for v in me.vertices])
        indices = np.empty(3 * len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("vertices", indices)
        self.tri = indices.reshape(-1, 3)
        self.skull, self.v, self.mask, self.paint, self.skin, self.hair, self.ears, self.tint = reshape(
            frame, p, self.colour, self.w, self.tri
        )
        # Keep the original shade for collar detection after a colour override.
        self.source_hair = self.hair.copy()
        self.shift = np.array(person.seat) - np.array(person.head_at)
        self.size = person.head.scale.x
        if (
            not np.isfinite(self.size)
            or self.size <= 0
            or not np.allclose(np.array(person.head.scale), self.size)
        ):
            raise ValueError("Use a positive uniform head scale")
        self.width = self.skull.unit

    def head(self, v):
        return (self.frame.rest(v) + self.shift) / self.size

    def reshape(self):
        delta = (self.v - self.p) @ self.frame.axes * self.frame.scale
        move(self.body.data, delta)
        weights(self.body, self.person.rig, self.mask)
        bpy.context.view_layer.update()

    def apply(self):
        coat(self.body, self.tint, self.paint)
        bpy.context.view_layer.update()
