"""Soft furniture: cushions that are not boxes, and a sofa or an armchair made of them (runs inside Blender).

A bevelled box reads as a block of foam. A cushion here is a box blown up from inside: its sides bow, its
corners are round in every direction, its top can rise in the middle (a `crown`), and a line of piping runs
round its seam. A sofa is a low base, an arm at each end, and a seat and a back cushion for each place.

    cushion(name, size, m, parent, loc, rot, crown=(0.02, 0), thin="z", piping=m2)
    seating(parent, seats, seat_z, hide, dark, wood, u=1.0, sitter=1)   -> {"seat", "back", "x0", "x1", "arm"}

`seating` is written for someone who sits in it: the place `sitter` has a flat seat whose top is at `seat_z` and
a back cushion whose face is where a fitted sitter's back expects it (0.40 behind the middle of the seat, leaning
9 degrees), so a character placed for a plain chair fits this one. `u` scales everything that is not that fit.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector

from kit import R, box, cyl, mesh_obj

D = bpy.data
AXES = {"x": 0, "y": 1, "z": 2}


def cushion(name, size, m, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), crown=(0.0, 0.0), thin: str = "z",
            power: float = 4.5, cuts: int = 9, piping=None, pipe: float = 0.007):
    """A cushion that fills the box `size`: round at every edge (`power` 2 is an egg, 8 nearly a box), bowed out
    on its two big faces by `crown` (metres at the middle: the +thin face, the -thin face), with a tube of
    `piping` (a material) round its seam. `thin` is the axis it is thin along."""
    t = AXES[thin]
    a, b = [i for i in range(3) if i != t]
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    for v in bm.verts:
        p = v.co * 2.0
        n = (abs(p.x) ** power + abs(p.y) ** power + abs(p.z) ** power) ** (1.0 / power) or 1.0
        q = p / n                                   # (on the round shape that fills the cube -1 to 1)
        rise = (1 - q[a] ** 2) * (1 - q[b] ** 2)
        out = [q[i] * size[i] / 2 for i in range(3)]
        if q[t] > 0:
            out[t] += crown[0] * rise * q[t]
        else:
            out[t] += crown[1] * rise * q[t]
        v.co = Vector(out)
    ob = mesh_obj(name, bm, m, parent, loc, rot)
    if piping is not None:
        _piping(name + "_piping", size, a, b, t, power, pipe, piping, ob)
    return ob


def _piping(name, size, a, b, t, power, r, m, parent, seg=64, ring=8):
    """A tube round the widest line of a cushion (its seam), following the same round shape."""
    bm = bmesh.new()
    rows = []
    for i in range(seg):
        u = 2 * math.pi * i / seg
        ca, sa = math.cos(u), math.sin(u)
        e = 2.0 / power
        pa = math.copysign(abs(ca) ** e, ca) * (size[a] / 2 + r * 0.4)
        pb = math.copysign(abs(sa) ** e, sa) * (size[b] / 2 + r * 0.4)
        # (the way out from the line, in the seam's plane: good enough for a tube this thin)
        na, nb = math.copysign(abs(ca) ** (2 - e), ca) / size[a], math.copysign(abs(sa) ** (2 - e), sa) / size[b]
        ln = math.hypot(na, nb) or 1.0
        na, nb = na / ln, nb / ln
        row = []
        for j in range(ring):
            w = 2 * math.pi * j / ring
            co = [0.0, 0.0, 0.0]
            co[a] = pa + na * r * math.cos(w)
            co[b] = pb + nb * r * math.cos(w)
            co[t] = r * math.sin(w)
            row.append(bm.verts.new(co))
        rows.append(row)
    for i in range(seg):
        for j in range(ring):
            bm.faces.new((rows[i][j], rows[i][(j + 1) % ring], rows[(i + 1) % seg][(j + 1) % ring], rows[(i + 1) % seg][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, m, parent)


def seating(parent, seats: int, seat_z: float, hide, dark, wood, u: float = 1.0, sitter: int | None = None,
            name: str = "sofa") -> dict:
    """A sofa of `seats` places (1 is an armchair) under `parent`, facing -y, the middle of the sitter's seat at
    x = 0 (with no sitter, the middle of the whole). Returns its sitter's seat and back cushions, how far it
    reaches along x ("x0", "x1": the arms' outer faces) and the height of the top of an arm ("arm")."""
    sw = 0.78 * u                               # a place's width
    th = 0.13 * u                               # a seat cushion's thickness
    front, back_at, bt = -0.215 * u, 0.40, 0.22  # the seat's front edge; the face of the back, and its thickness
    lean = R(-9)
    mid_i = sitter if sitter is not None else (seats - 1) / 2
    xs = [(i - mid_i) * sw for i in range(seats)]
    x0, x1 = xs[0] - sw / 2, xs[-1] + sw / 2
    mid, wide = (x0 + x1) / 2, x1 - x0
    foot = 0.05 * u
    base_h = max(0.04, seat_z - th - foot)
    depth = back_at - 0.02 - front
    aw = 0.27 * u
    box(name + "_base", (wide + 0.04, depth + 0.3, base_h), hide, parent, (mid, front + (depth + 0.3) / 2 + 0.03, foot + base_h / 2), bevel=0.03 * u)
    out = {}
    for i, x in enumerate(xs):
        mine = sitter is not None and i == sitter
        seat = cushion(name + "_seat", (sw - 0.012, depth, th), dark, parent, (x, front + depth / 2, seat_z - th / 2),
                       crown=(0.0 if mine else 0.022 * u, 0.0), piping=hide, pipe=0.006 * u)
        hb = 0.56 * u
        # (its face where a plain chair's back is: 0.40 behind the seat's middle at the height of the hips)
        zc = seat_z + 0.33 + (hb - 0.86) / 2 + 0.12
        yc = 0.51 + (zc - seat_z - 0.33) * math.tan(-lean)
        back = cushion(name + "_back", (sw - 0.02, bt, hb), dark, parent, (x, yc, zc), (lean, 0, 0),
                       crown=(0.03, 0.0 if mine else 0.045 * u), thin="y", piping=hide, pipe=0.006 * u)
        if mine or (sitter is None and i == 0):
            out["seat"], out["back"] = seat, back
    fh = seat_z + 0.36 * u
    box(name + "_frame", (wide + aw * 1.2, 0.2, fh - foot), hide, parent, (mid, 0.51 + bt / 2 + 0.115, foot + (fh - foot) / 2 + 0.02),
        (lean, 0, 0), bevel=0.07 * u)
    ah = seat_z + 0.2 * u - foot
    for sx, x in ((-1, x0), (1, x1)):
        cushion(name + "_arm", (aw, depth + 0.42, ah), hide, parent, (x + sx * (aw / 2 - 0.02), front + (depth + 0.42) / 2 - 0.02, foot + ah / 2),
                crown=(0.03 * u, 0.0), power=3.6, piping=dark, pipe=0.006 * u, thin="x")
        for fy in (front + 0.08, front + depth + 0.3):
            cyl(name + "_foot", 0.035 * u, foot + 0.02, wood, parent, (x + sx * aw * 0.3, fy, foot / 2), seg=14)
    out.update(x0=x0 - aw + 0.02, x1=x1 + aw - 0.02, arm=foot + ah, sw=sw, front=front)
    return out
