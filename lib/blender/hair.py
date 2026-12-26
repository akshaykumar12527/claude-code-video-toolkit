"""A ponytail that sways, on a fitted model whose hair is part of the head (no simulation, nothing cached).

A generated head comes with its hair as one rigid shell on the neck's bone: in a walk or a turn the tail is a
handle. `tail()` finds the hanging part behind the neck by its colour and place, gives it a bone of its own (a
child of the neck's, pivoting where the hair is tied) and moves those vertices' weight to it, more the further
down the tail they are, so it bends from the tie and not as a stick. `sway()` then reads where the head goes on
every frame and keys the bone as a damped spring trailing it: the tip follows where a rigid tail's tip would be,
late and with one small overshoot.

ClayPerson.sway_hair(f0, f1) does both. It is called after everything else is keyed (it reads the finished move).
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

BONE = "tail"


def _colours(ob):
    """Each vertex's colour (sRGB as stored) from the texture of the material its faces use; black where none."""
    me = ob.data
    n = len(me.vertices)
    col = np.zeros((n, 3), dtype=np.float32)
    lv = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", lv)
    uv = np.empty(len(me.loops) * 2, dtype=np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    mi = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    lt = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("loop_total", lt)
    loop_mat = np.repeat(mi, lt)
    known = np.zeros(n, dtype=bool)
    for i, m in enumerate(me.materials):
        img = next((nd.image for nd in (m.node_tree.nodes if m and m.use_nodes else ())
                    if nd.type == "TEX_IMAGE" and nd.image and nd.image.size[0] and nd.outputs[0].links), None)
        if img is None:
            continue
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        sel = loop_mat == i
        col[lv[sel]] = px[np.minimum(h - 1, (uv[sel, 1] % 1 * h).astype(int)),
                          np.minimum(w - 1, (uv[sel, 0] % 1 * w).astype(int)), :3]
        known[lv[sel]] = True
    return col, known


def tail(body, rig, dark: float = 0.3, half: float = 0.085, ramp: float = 0.05, least: int = 150) -> dict | None:
    """Find the ponytail and give it a bone. Works in the rig's rest space (front is -y). The tail is the hair
    (every channel under `dark`) on the neck's bone that is behind the neck's own line, within `half` of the
    middle, and below where it is tied: the first height, going down the back of the skull, at which the hair
    behind is under 0.7 of the skull's width. Its weight goes from the neck's group to the tail's over `ramp` metres below the tie.
    Returns what it found ({"tie", "tip", "length", "verts"}), or None when there is no tail to speak of."""
    if BONE in rig.data.bones:
        return dict(body.get("hair_tail_found") or {}) or None
    me = body.data
    to_rig = rig.matrix_world.inverted() @ body.matrix_world
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ np.array(to_rig.to_3x3(), dtype=np.float32).T + np.array(to_rig.translation, dtype=np.float32)
    gi = {g.name: g.index for g in body.vertex_groups}
    if "neck" not in gi:
        return None
    wn = np.zeros(len(me.vertices), dtype=np.float32)
    for v in me.vertices:
        for g in v.groups:
            if g.group == gi["neck"]:
                wn[v.index] = g.weight
    col, known = _colours(body)
    nb = rig.data.bones["neck"]
    mid, back, base, top = nb.head_local.x, nb.head_local.y, nb.head_local.z, float(co[wn > 0.5][:, 2].max())
    hair = known & (col.max(1) < dark) & (wn > 0.5)
    behind = hair & (co[:, 1] > back + 0.035) & (np.abs(co[:, 0] - mid) < half)
    if behind.sum() < least:
        return None
    # the tie: going down from the middle of the skull, where the hair behind first narrows to a tail
    zs = np.arange(top - 0.10, base - 0.02, -0.006)
    width = []
    for z in zs:
        s = behind & (np.abs(co[:, 2] - z) < 0.006)
        width.append(float(np.ptp(co[s, 0])) if s.sum() > 8 else np.nan)
    width = np.array(width)
    if np.all(np.isnan(width)):
        return None
    # (not the narrowest of all: that is the tail's own tip)
    widest, tie_z = 0.0, None
    for z, wd in zip(zs, width):
        if np.isnan(wd):
            continue
        widest = max(widest, wd)
        if wd < 0.7 * widest:
            tie_z = float(z)
            break
    if tie_z is None:
        return None
    sel = behind & (co[:, 2] < tie_z + 0.01)
    # (flecks in the tail that are not dark, the faces that close its cut end, go with the hair they touch)
    ed = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ed)
    ed = ed.reshape(-1, 2)
    box = (wn > 0.5) & (co[:, 1] > back + 0.035) & (np.abs(co[:, 0] - mid) < half) & (co[:, 2] < tie_z)
    for _ in range(3):
        grow = np.zeros(len(sel), dtype=bool)
        grow[ed[sel[ed[:, 1]], 0]] = True
        grow[ed[sel[ed[:, 0]], 1]] = True
        sel |= grow & box
    if sel.sum() < least:
        return None
    pts = co[sel]
    low = float(pts[:, 2].min())
    if tie_z - low < 0.04:
        return None
    tie = pts[pts[:, 2] > tie_z - 0.015].mean(0)
    tie[2] = tie_z
    tip = pts[pts[:, 2] < low + 0.02].mean(0)
    # the weights: nothing at the tie, all of it `ramp` further down
    t = np.clip((tie_z - co[:, 2]) / ramp, 0.0, 1.0)
    t = t * t * (3 - 2 * t)
    grp = body.vertex_groups.new(name=BONE)
    neck = body.vertex_groups["neck"]
    for i in np.nonzero(sel)[0]:
        i = int(i)
        w = float(wn[i])
        grp.add([i], w * float(t[i]), "REPLACE")
        neck.add([i], w * (1.0 - float(t[i])), "REPLACE")
    # the bone
    was = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    b = rig.data.edit_bones.new(BONE)
    b.head, b.tail, b.roll = Vector(tie.tolist()), Vector(tip.tolist()), 0
    b.parent = rig.data.edit_bones["neck"]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = was
    rig.pose.bones[BONE].rotation_mode = "QUATERNION"
    found = {"tie": [round(float(v), 4) for v in tie], "tip": [round(float(v), 4) for v in tip],
             "length": round(float(np.linalg.norm(tip - tie)), 4), "verts": int(sel.sum())}
    body["hair_tail_found"] = found
    return found


def sway(rig, f0: int, f1: int, period: float = 0.36, damping: float = 0.5, most: float = 22.0, gain: float = 1.0,
         fps: float | None = None, hide=()) -> dict:
    """Key the tail's bone from f0 to f1 as a spring trailing the head: `period` seconds a swing, `damping` its
    share of critical (under 1 overshoots once or twice), never more than `most` degrees off where a rigid tail
    would be, `gain` scaling how much of the lag is kept. `hide` are objects not to evaluate while the head's
    path is read (the body's mesh: reading 300 frames with it costs a minute). Returns the widest swing."""
    sc = bpy.context.scene
    fps = fps or sc.render.fps / sc.render.fps_base
    pb, nb = rig.pose.bones[BONE], rig.pose.bones["neck"]
    rest_t, rest_n = rig.data.bones[BONE].matrix_local, rig.data.bones["neck"].matrix_local
    rel = rest_n.inverted() @ rest_t                      # the tail's rest frame in the neck's
    length = rig.data.bones[BONE].length
    pb.rotation_quaternion = Quaternion()
    shown = [(o, o.hide_viewport) for o in hide]
    for o, _ in shown:
        o.hide_viewport = True
    now = sc.frame_current
    frames = list(range(f0, f1 + 1))
    rigid = []
    for f in frames:
        sc.frame_set(f)
        rigid.append((rig.matrix_world @ nb.matrix @ rel).copy())
    for o, was in shown:
        o.hide_viewport = was
    w = 2 * math.pi / period
    sub = 6
    dt = 1.0 / fps / sub
    x = rigid[0].translation + rigid[0].to_3x3() @ Vector((0, length, 0))
    v = Vector()
    last = x.copy()
    widest = 0.0
    for i, (f, M) in enumerate(zip(frames, rigid)):
        P, Rm = M.translation, M.to_3x3()
        prev = rigid[max(0, i - 1)]
        for s in range(sub):
            a = (s + 1) / sub
            pp = prev.translation.lerp(P, a)
            rr = prev.to_quaternion().slerp(M.to_quaternion(), a).to_matrix()
            target = pp + rr @ Vector((0, length, 0))
            # (damped against the target's own speed, not the room's: a head that walks at a steady pace does
            # not drag its tail behind it, only a start, a stop or a turn does)
            tv = (target - last) / dt
            last = target
            acc = w * w * (target - x) - 2 * damping * w * (v - tv)
            v += acc * dt
            x += v * dt
        d = (x - P).normalized()
        want = (Rm @ Vector((0, 1, 0))).normalized()
        ang = want.angle(d, 0.0)
        ang_kept = min(math.radians(most), ang * gain)
        if ang > 1e-5:
            axis = want.cross(d).normalized()
            d = Quaternion(axis, ang_kept) @ want
            if ang * gain > math.radians(most):               # (held at the limit: the spring's point comes back too)
                x = P + d * length
                v *= 0.5
        widest = max(widest, math.degrees(ang_kept))
        local = Rm.inverted() @ d
        pb.rotation_quaternion = Vector((0, 1, 0)).rotation_difference(local)
        pb.keyframe_insert("rotation_quaternion", frame=f)
    sc.frame_set(now)
    return {"widest_deg": round(widest, 1), "frames": [f0, f1]}
