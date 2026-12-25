"""Fit a hands-on-head still for a standing, front-facing ClayPerson with a fitted face and fingers.

Use a separate review scene. Each attempt writes pose keys, including on failure. This does
not plan the path into the pose or change the toolkit's default animation.
"""
import json

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def side_gap(surface, point, across, radius):
    """Clearance of a palm or finger sample from the outside of the head, in metres."""
    hit = surface.ray_cast(point + across, -across)[0]
    if hit is not None and (point - hit).dot(across) < 0:
        return (point - hit).dot(across) - radius
    return surface.find_nearest(point)[3] - radius


def fit_temples(p, frame):
    """Key open hands beside the temples. Return two minimum sample gaps in metres or None on failure.

    Call after pose(..., frame, "hands_on_head") on an upright body with the head at rest.
    Inspect the result from the front and side. The probes only approximate the skin.
    """
    if not p.body.get("face") or not all(p.fingers.get(side) for side in (-1, 1)):
        return None
    bpy.context.scene.frame_set(frame)
    eyes = [Vector(e) + p.seat for e in json.loads(p.body["face"])["eyes"]]
    origin = Vector((0, 0, p.seat_h))
    mid = (eyes[0] + eyes[1]) / 2 - origin
    rot = p.spine.matrix_world.to_3x3()
    arm = p._arm_mask()
    ev = p.body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.data
    if len(mesh.vertices) != len(arm):
        return None
    local = p.spine.matrix_world.inverted() @ ev.matrix_world
    faces = [tuple(t.vertices) for t in mesh.polygons if not arm[list(t.vertices)].any()]
    if not faces:
        return None
    surface = BVHTree.FromPolygons([local @ v.co for v in mesh.vertices], faces)
    p.hand_shape(frame - 12, frame, "open")
    result = {}
    for side, sd in ((-1, "R"), (1, "L")):
        across = Vector((side, 0, 0))
        upper = p.rig.data.bones["upper." + sd]
        shoulder = upper.head_local - origin
        length = upper.length + p.rig.data.bones["fore." + sd].length
        at = mid + Vector((0, .7 * p.head_r, -.55 * p.hand_len))
        face = surface.ray_cast(at + across, -across)[0]
        if face is None:
            return None
        at.x = face.x + side * p._girth()["hand"]
        direction = rot @ Vector((0, .16, 1)).normalized()
        palm = rot @ -across
        pole = Vector((side, -.85, -.6))
        radius = .8 * p._girth()["hand"]
        for _ in range(6):
            if (at - shoulder).length > .99 * length:
                return None
            p._arm_key(side, frame, at, pole, lambda f, lay=(palm, direction): lay, free=True)
            bpy.context.view_layer.update()
            bones = p.rig.pose.bones
            to_local = p.spine.matrix_world.inverted() @ p.rig.matrix_world
            hand = bones["hand." + sd]
            probes = [(hand.head.lerp(hand.tail, u), radius) for u in (.35, .8)]
            probes.extend((bones[g["name"] + ".b." + sd].tail, .012) for g in p.fingers[side])
            gap = min(side_gap(surface, to_local @ co, across, r) for co, r in probes)
            if 0 <= gap < .002:
                result[sd] = gap
                break
            at += across * (.001 - gap)
        else:
            return None
    return result
