"""Small swept solids. One Blender mesh for each family of guides."""

from __future__ import annotations

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from hair_base import coords, linear, put
from hair_fit import ease, norm, unit


def surface(g, name, rings, col, rough=0.52, metal=0.0):
    """rings is (guide,station,sides,xyz). A cross B follows the guide."""
    m, n, k = rings.shape[:3]
    idx = np.arange(m * n * k, dtype=np.int32).reshape(m, n, k)
    nxt = np.roll(idx, -1, 2)
    quads = np.stack([idx[:, :-1], nxt[:, :-1], nxt[:, 1:], idx[:, 1:]], -1).reshape(-1, 4)
    caps = np.vstack([idx[:, 0, ::-1], idx[:, -1]])
    me = bpy.data.meshes.new(name)
    me.vertices.add(idx.size)
    put(me.vertices, g.head(rings.reshape(-1, 3)))
    me.loops.add(quads.size + caps.size)
    me.loops.foreach_set("vertex_index", np.concatenate([quads.ravel(), caps.ravel()]))
    me.polygons.add(len(quads) + len(caps))
    starts = np.concatenate(
        [
            np.arange(0, quads.size, 4, dtype=np.int32),
            np.arange(quads.size, quads.size + caps.size, k, dtype=np.int32),
        ]
    )
    me.polygons.foreach_set("loop_start", starts)
    me.polygons.foreach_set("use_smooth", np.ones(len(starts), dtype=bool))
    me.update(calc_edges=True)
    obj = bpy.data.objects.new(g.person.id + "_" + name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = g.person.head
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nd = mat.node_tree
    bs = next(n for n in nd.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.31
    bs.inputs["Metallic"].default_value = metal
    colour = linear(np.clip(np.asarray(col), 0.0, 1.0))
    if colour.ndim == 1:
        bs.inputs["Base Color"].default_value = (*colour, 1)
    else:
        attr = me.color_attributes.new("Fibre colour", "FLOAT_COLOR", "POINT")
        rgba = np.ones((idx.size, 4), dtype="f")
        rgba[:, :3] = np.broadcast_to(colour, rings.shape).reshape(-1, 3)
        attr.data.foreach_set("color", rgba.ravel())
        node = nd.nodes.new("ShaderNodeVertexColor")
        node.layer_name = attr.name
        node.location = bs.location.x - 240, bs.location.y + 25
        nd.links.new(node.outputs["Color"], bs.inputs["Base Color"])
    me.materials.append(mat)
    g.objects.append(obj)
    return obj


def axis_frame(path, up):
    tangent = unit(np.gradient(path, axis=1))
    across = np.cross(up, tangent)
    too_short = norm(across) < 1e-4
    if np.any(too_short):
        fallback = np.eye(3)[np.argmin(np.abs(tangent[too_short]), 1)]
        across[too_short] = np.cross(fallback, tangent[too_short])
    across = unit(across)
    flip = np.sum(across[:, :-1] * across[:, 1:], axis=-1) < 0
    across[:, 1:] *= np.cumprod(1 - 2 * flip[:, :, None], axis=1)
    return across, np.cross(tangent, across)


def sweep(g, label, path, up, width, thickness, colour, *, sides=10, rough=0.52, groove=0.0, metal=0.0):
    """Sweep tapered oval sections, with an optional shallow fluting across their width."""
    a, b = axis_frame(path, up)
    theta = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    depth = np.sin(theta) * (1.0 + groove * np.cos(6 * theta + 0.68))
    rings = path[:, :, None, :] + g.width * (
        a[:, :, None, :] * np.asarray(width)[..., None, None] * np.cos(theta)[:, None]
        + b[:, :, None, :] * np.asarray(thickness)[..., None, None] * depth[:, None]
    )
    return surface(g, label, rings, colour, rough, metal)


class Skin:
    """Project onto the visible face after all changes to bone weights."""

    def __init__(self, g):
        self.g = g
        # A collar blend can reach under the jaw. Read the weights *after* fitting.
        gi = g.body.vertex_groups["neck"].index
        neck = np.array([sum(m.weight for m in v.groups if m.group == gi) for v in g.body.data.vertices])
        self.rigid = (neck[g.tri] > 0.99999).all(1)
        # Hiding a soft triangle from the tree may put a root behind the cheek.
        self.front = np.flatnonzero((g.v[g.tri, 1] < 0.94 * g.skull.centre[1]).all(1))
        if not len(self.front):
            raise ValueError("Cannot find the front of the head")
        self.faces = g.tri[self.front]
        self.tree = BVHTree.FromPolygons(g.v.tolist(), self.faces.tolist(), all_triangles=True)

    def hits(self, x, z):
        x, z = np.broadcast_arrays(x, z)
        hits = [
            self.tree.ray_cast((float(a), -2.0, float(c)), (0, 1, 0)) for a, c in zip(x.ravel(), z.ravel())
        ]
        if any(h[0] is None for h in hits):
            raise ValueError("A facial guide misses the skin")
        v = np.array([h[0][:] for h in hits])
        visible = self.front[[h[2] for h in hits]]
        if not self.rigid[visible].all():
            raise ValueError("A facial guide touches skin outside the rigid neck group")
        tri = self.g.tri[visible]
        return v.reshape(*x.shape, 3), tri

    def follow(self, obj, points, tri, names):
        """One triangle per anchor. Copy its interpolated movement to the swept form."""
        g = self.g
        me = g.body.data
        keys = me.shape_keys
        if not keys:
            return
        p = points.reshape(-1, 3)
        verts = g.v[tri]
        edges = verts[:, 1:] - verts[:, :1]
        a, b = np.moveaxis(edges, 1, 0)
        n = np.cross(a, b)
        total = np.sum(n**2, 1)
        if np.any(total < 1e-20):
            raise ValueError("A facial anchor is on a collapsed triangle")
        w1 = np.sum(np.cross(p - verts[:, 0], b) * n, 1) / total
        w2 = np.sum(np.cross(a, p - verts[:, 0]) * n, 1) / total
        weights = np.column_stack([1 - w1 - w2, w1, w2])
        if len(obj.data.vertices) % len(p):
            raise ValueError("Each facial anchor needs the same number of vertices")
        g.anchors.append((obj, tri, weights))
        obj.shape_key_add(name="Basis", from_mix=False)
        basis = coords(obj.data.vertices)
        skin = coords(me.vertices)
        for tag in names:
            source = keys.key_blocks.get(tag)
            if source is None:
                continue
            delta = coords(source.data) - skin
            sampled = (weights[:, :, None] * delta[tri]).sum(1) / g.size
            target = obj.shape_key_add(name=tag, from_mix=False)
            put(target.data, basis + np.repeat(sampled, len(basis) // len(p), axis=0))
            target.slider_min = source.slider_min
            target.slider_max = source.slider_max
            driver = target.driver_add("value").driver
            driver.type = "SUM"
            var = driver.variables.new()
            var.type = "SINGLE_PROP"
            link = var.targets[0]
            link.id_type = "KEY"
            link.id = keys
            link.data_path = source.path_from_id("value")


def brow_profile(half, cx, pale, bold, u):
    along = cx + half * (u * 2 - 1)
    arc = 0.043 * (1 - (2 * u - 1) ** 2) - 0.048 * u**4 - 0.007 - 0.030 * pale * (2 * u - 1)
    if bold:
        arc += 0.173 * (u - 0.5) + 0.043 - 0.077 * u**7
    taper = (
        np.minimum(1.0, np.sqrt(u / 0.13)) * np.minimum(1.0, np.sqrt((1 - u) / 0.48)) * (1.07 - 0.33 * u)
    )
    return along, arc, taper


def eyebrows(g, skin, colour=None, bold=False, fine=False):
    """A single tapered brow on each side, anchored to the refitted forehead."""
    h = g.frame
    # Match the width and thickness to the measured paint. A pale brow reads thinner.
    pale = float(np.mean(g.hair) > 0.58)
    half = np.clip(h.brow_size[0] * 0.487, 0.235, 0.355)
    height = np.clip(h.brow_size[1] * 0.314, 0.052, 0.11) + 0.017 * pale
    if bold:
        height *= 1.41
        half *= 1.146
    cx = np.clip(np.mean(np.abs(h.brows[:, 0])), 0.495, 0.596)
    cz = max(np.mean(h.brows[:, 2]), 0.394) + 0.071 * pale
    x, y, z = g.v.T
    me = g.body.data
    basis = coords(me.vertices)
    sides = np.array([-1.0, 1.0])[:, None, None]
    for side, label in ((-1, "R"), (1, "L")):
        dx = x - side * cx
        weight = (
            ease((z - 0.184) / 0.165)
            * ease((cz + 0.52 - z) / 0.386)
            * ease((side * x - 0.045) / 0.17)
            * ease((0.88 - y) / 0.50)
            * ease((0.59 - np.abs(dx)) / 0.20)
        )
        for key, dz in (("up", g.size * weight), ("tilt", -0.68 * dx * h.scale * weight)):
            if not me.shape_keys:
                continue
            kb = me.shape_keys.key_blocks.get("brow_" + key + "." + label)
            if kb:
                v = basis.copy()
                v[:, 2] += dz
                back = dz * np.clip((z - g.skull.centre[2]) / g.skull.radii[2], -0.2, 0.6) * 0.94
                v += back[:, None] * h.axes[1]
                put(kb.data, v)
    tint = g.hair * (0.94 + 0.08 * pale) if colour is None else colour
    if fine:
        return brow_cards(g, skin, tint, cx, cz, half, height, pale, bold)
    u = np.linspace(0.001, 0.999, 34)[None, :, None]
    angle = np.linspace(0.0, 2 * np.pi, 12, endpoint=False)[None, None, :]
    along, arc, taper = brow_profile(half, cx, pale, bold, u)
    x = sides * along
    z = cz + arc + height * taper * np.cos(angle)
    pts, tri = skin.hits(x, z)
    rings = pts.copy()
    rings[..., 1] -= height * taper * (0.10 + 0.39 * sides * np.sin(angle))
    obj = surface(g, "Arched brows", rings, tint, 0.71)
    skin.follow(obj, pts, tri, ("brow_up.R", "brow_tilt.R", "brow_up.L", "brow_tilt.L"))
    return obj


def brow_cards(g, skin, colour, cx, cz, half, height, pale, bold):
    """Two curved strips with a feathered, directional opacity pattern, one per brow."""
    nx, nz = 184, 43
    sides = np.array([-1.0, 1.0])[:, None, None]
    u = np.linspace(0.001, 0.999, nx)[None, :, None]
    t = np.linspace(-1.07, 1.07, nz)[None, None, :]
    along, arc, taper = brow_profile(half, cx, pale, bold, u)
    x = sides * along
    z = cz + arc + height * t * taper
    points, tri = skin.hits(x, z)
    position = points.copy()
    position[..., 1] -= 0.010 + 0.08 * height * taper * np.maximum(0.0, 1 - t**2)
    index = np.arange(position.size // 3, dtype=np.int32).reshape(2, nx, nz)
    faces = np.stack([index[:, :-1, :-1], index[:, 1:, :-1], index[:, 1:, 1:], index[:, :-1, 1:]], -1)
    faces[0] = faces[0, :, :, ::-1]
    me = bpy.data.meshes.new("Brow cards")
    me.from_pydata(
        g.head(position.reshape(-1, 3)).tolist(), [], faces.reshape(-1, 4).tolist(), shade_flat=False
    )
    me.update()
    obj = bpy.data.objects.new(g.person.id + "_Brow cards", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = g.person.head
    mat = bpy.data.materials.new("Brow strokes")
    mat.use_nodes = True
    nd = mat.node_tree
    bs = next(n for n in nd.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = (*linear(np.clip(colour, 0.0, 1.0)), 1.0)
    bs.inputs["Roughness"].default_value = 0.73
    bs.inputs["Specular IOR Level"].default_value = 0.23
    # Comb the strokes diagonally from the thick end to the tail.
    phase = u - (0.052 + 0.133 * u) * t - 0.046 * t * t
    streak = np.sin(209 * phase + np.cos(45 * phase) + 0.45 * sides)
    streak += 0.51 * np.sin(360 * phase - 0.79 * sides) + 0.22 * np.sin(83 * phase)
    alpha = ease((1.04 - np.abs(t) + 0.116 * streak) / 0.48) * (0.905 + 0.086 * streak)
    alpha *= ease(u / 0.059) * ease((1.0 - u) / 0.127)
    attr = me.color_attributes.new("Brow density", "FLOAT_COLOR", "POINT")
    rgba = np.ones((len(me.vertices), 4), dtype="f")
    rgba[:, 3] = np.clip(alpha, 0.0, 1.0).ravel()
    attr.data.foreach_set("color", rgba.ravel())
    node = nd.nodes.new("ShaderNodeVertexColor")
    node.layer_name = attr.name
    node.location = bs.location.x - 240, bs.location.y + 25
    nd.links.new(node.outputs["Alpha"], bs.inputs["Alpha"])
    me.materials.append(mat)
    g.objects.append(obj)
    skin.follow(obj, points, tri, ("brow_up.R", "brow_tilt.R", "brow_up.L", "brow_tilt.L"))
    return obj
