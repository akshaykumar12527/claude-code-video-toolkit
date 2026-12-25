"""Check that one hand picks up, carries and sets down one prop.

`sample` reads a finished scene inside Blender. `judge` compares its rows with
limits and needs no Blender, so a saved report can be judged again.
Distances are millimetres. See docs/blender/discoveries/carry-shot.md.
"""

import math

LIMITS = {
    "slip_mm": 2.0,       # wrist or digits against the prop, from the first held frame
    "gap_mm": 3.0,        # nearest digit to the prop while it is held
    "rest_move_mm": 0.1,  # a prop nobody is holding stays where it stands
    "rest_gap_mm": 2.0,   # and stands on one of its supports
    "handoff_mm": 1.6,    # the solver stops within 1.5 mm of the resting place
    "tilt_deg": 12.0,
    "hooked": 2,          # least number of digits through the loop of the handle
    "seen": 0.25,         # least share of a watched thing in view of the camera
}


def judge(rows, limits=None, *, goal=None):
    """Return named failures, each with its worst frame, value and frame count.

    Without `goal` the rows may be part of a take. For a whole one pass where the
    middle of the prop should end up: it must then stand, be held once and stand
    again within 5 mm of that point.

    An empty result means these samples passed. It cannot speak for frames that
    were not sampled, or for how the acting looks.
    """
    unknown = set(limits or {}) - set(LIMITS)
    if unknown:
        raise ValueError(f"Unknown limits {sorted(unknown)}")
    limit = {**LIMITS, **(limits or {})}
    if not any(r["held"] for r in rows) or all(r["held"] for r in rows):
        raise ValueError("Sample frames with the prop held and frames with it standing")
    found = {}

    def fail(kind, row, value):
        entry = found.setdefault(kind, {"value": value, "frame": row["frame"], "frames": 0})
        entry["frames"] += 1
        if value > entry["value"]:
            entry.update(value=value, frame=row["frame"])

    def over(kind, row, field):
        value = abs(row[field])
        # (written this way round so a value that is not a number fails too)
        if not value <= limit[field]:
            fail(kind, row, value)

    for row in rows:
        if row["copies"] != 1:
            fail("copies", row, row["copies"])
        if row["held"]:
            over("slip", row, "slip_mm")
            over("lost contact", row, "gap_mm")
            over("tilt", row, "tilt_deg")
            if not len(row["hooked"]) >= limit["hooked"]:
                fail("not gripped", row, limit["hooked"] - len(row["hooked"]))
        else:
            over("moved untouched", row, "rest_move_mm")
            over("not standing", row, "rest_gap_mm")
        if "handoff_mm" in row:
            over("handoff jump", row, "handoff_mm")
        # Any crossing fails. Depth is only how bad: faces can cross with every vertex outside.
        for pair, depth in row["crossings"].items():
            fail(pair, row, depth)
        for name, share in row.get("seen", {}).items():
            if not share >= limit["seen"]:
                fail(f"{name} hidden", row, 1 - share)
    if goal is not None:
        stages = [r["held"] for i, r in enumerate(rows) if not i or r["held"] != rows[i - 1]["held"]]
        if stages != [False, True, False]:
            fail("not one whole carry", rows[-1], len(stages))
        missed = 1000 * math.dist(rows[-1]["at"], goal)
        if not missed <= 5:
            fail("wrong place", rows[-1], missed)
    return found


def hooked(joints, wall, centre, radius):
    """Whether a digit goes through a handle, given its joints in the prop's own space.

    The handle is an arc in the XZ plane about (`centre`, 0), `radius` to the inside
    of its bar, closed by the prop's wall at x = `wall`. A digit beside the handle,
    or one that only touches that plane, does not go through.
    """
    side, last = 0, None
    for point in joints:
        if last is not None:
            a, b = last, point
            if side and b[1] * side < 0:
                t = a[1] / (a[1] - b[1])
                x, z = (a[i] + t * (b[i] - a[i]) for i in (0, 2))
                if x > wall and math.hypot(x - centre, z) < radius:
                    return True
        if point[1]:
            side = math.copysign(1, point[1])
        last = point
    return False


def moved(before, after):
    """How far a prop went between two poses, turning on the spot included, in scene units."""
    from mathutils import Vector

    # The middle too: a turn can cancel part of a shift at every point away from it.
    points = [Vector(v) for v in ((0, 0, 0), (.1, 0, 0), (0, .1, 0), (0, 0, .1))]
    return max((after @ p - before @ p).length for p in points)


def sample(context, body, rig, held, standing, supports, frames, *, side="left", watch=None, look_every=4):
    """Measure every frame of a carry. Yields one row per frame, in order.

    `held` and `standing` are the root objects of the two copies of the prop. The
    copy at full scale is the visible one. Their meshes must be named
    `<root>_body`, `<root>_handle` and `<root>_rim`, with the handle on the body's
    +X side and its radius in `rim` on the root, as the kitchen's mug has them. `supports` maps names to the
    objects it stands on, level boxes. `watch` maps names to objects that the camera
    must see, None for the prop itself. Needs a toolkit fitted hand. The scene is left on its original frame.
    """
    import bpy
    import numpy as np
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    from contacts import Surface, fitted_fingers, geometry, relative_drift

    scene = context.scene
    suffix = "L" if side == "left" else "R"
    wrist = rig.pose.bones["hand." + suffix]
    patches = fitted_fingers(body, side)
    digits = sorted({i for p in patches.values() for i in p.indices})
    group = {g.index: g.name for g in body.vertex_groups}
    strongest = [group[max(v.groups, key=lambda g: g.weight).group] if v.groups else "" for v in body.data.vertices]

    def patch(wanted):
        # Every face that touches the part, so the web and the seams are in the test.
        faces = [tuple(f.vertices) for f in body.data.polygons if any(i in wanted for i in f.vertices)]
        ids = sorted({i for f in faces for i in f})
        where = {v: i for i, v in enumerate(ids)}
        return ids, [[where[i] for i in f] for f in faces]

    grip = patch(set(digits) | {i for i, name in enumerate(strongest) if name == "hand." + suffix})
    torso = patch({i for i, name in enumerate(strongest) if name in ("spine", "pelvis", "hips", "neck")})
    if not torso[0]:
        raise ValueError(f"No torso on {body.name}")
    # The opening, off the mesh: `handle` on the root is only where the hand is told to hold the bar.
    bar = bpy.data.objects[f"{held.name}_handle"]
    opening = held["rim"], bar.location.x, min(math.hypot(v.co.x, v.co.z) for v in bar.data.vertices)
    original = scene.frame_current, scene.frame_subframe
    anchors = rest = before = None
    try:
        for frame in frames:
            scene.frame_set(frame)
            graph = context.evaluated_depsgraph_get()
            shown = [ob for ob in (held, standing) if ob.evaluated_get(graph).matrix_world.to_scale().x > .01]
            prop = held if held in shown else standing
            row = {"frame": frame, "held": prop is held, "copies": len(shown)}
            mesh = body.evaluated_get(graph)
            if len(mesh.data.vertices) != len(strongest):
                raise ValueError(f"{body.name} changed vertex count during evaluation")
            world = mesh.matrix_world
            points = {i: world @ mesh.data.vertices[i].co for i in {*grip[0], *torso[0]}}
            hand_points = [points[i] for i in grip[0]]
            hand = BVHTree.FromPolygons(hand_points, grip[1])
            chest = BVHTree.FromPolygons([points[i] for i in torso[0]], torso[1])
            parts = {k: Surface(bpy.data.objects[f"{prop.name}_{k}"], graph) for k in ("body", "handle", "rim")}
            shell, _ = geometry(bpy.data.objects[f"{prop.name}_body"], graph)
            matrix = bpy.data.objects[f"{prop.name}_body"].evaluated_get(graph).matrix_world.copy()
            crossings = row["crossings"] = {}
            for name, surface in parts.items():
                if surface.tree.overlap(hand):
                    crossings[f"hand in {name}"] = 1000 * surface.measure(hand_points)["depth"]
                if surface.tree.overlap(chest):
                    crossings[f"{name} in torso"] = 0.0
            gaps = []
            for name, ob in supports.items():
                surface = Surface(ob, graph)
                if surface.tree.overlap(hand):
                    crossings[f"hand in {name}"] = 1000 * surface.measure(hand_points)["depth"]
                if any(surface.tree.overlap(p.tree) for p in parts.values()):
                    crossings[f"prop in {name}"] = 1000 * surface.measure(shell)["depth"]
                box = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
                centre = matrix.translation
                if all(min(c[i] for c in box) <= centre[i] <= max(c[i] for c in box) for i in (0, 1)):
                    gaps.append(min(p.z for p in shell) - max(c.z for c in box))
            row["at"] = [round(x, 6) for x in centre] if supports else None
            if prop is held:
                marks = [rig.matrix_world @ wrist.head, rig.matrix_world @ wrist.tail] + [points[i] for i in digits]
                if anchors is None:
                    inverse = matrix.inverted()
                    anchors = [inverse @ p for p in marks]
                row["slip_mm"] = 1000 * max(relative_drift(matrix, p, a) for p, a in zip(marks, anchors, strict=True))
                row["gap_mm"] = 1000 * min(parts[k].measure([points[i] for i in digits])["gap"] for k in ("body", "handle"))
                row["tilt_deg"] = math.degrees(matrix.to_3x3().col[2].angle(Vector((0, 0, 1))))
                back = matrix.inverted() @ rig.matrix_world
                row["hooked"] = [d for d in patches if hooked(
                    [back @ rig.pose.bones[f"{d}.a.{suffix}"].head, back @ rig.pose.bones[f"{d}.a.{suffix}"].tail,
                     back @ rig.pose.bones[f"{d}.b.{suffix}"].tail], *opening)]
                rest = None
            else:
                if rest is None:
                    rest = matrix.copy()
                row["rest_move_mm"] = 1000 * moved(rest, matrix)
                row["rest_gap_mm"] = 1000 * min(gaps, key=abs) if gaps else math.inf
                anchors = None
            if before and before[0] != row["held"]:
                row["handoff_mm"] = 1000 * moved(before[1], matrix)
            before = row["held"], matrix.copy()
            if watch and (frame - scene.frame_start) % look_every == 0:
                eye = scene.camera.evaluated_get(graph).matrix_world.translation
                row["seen"] = {}
                for name, ob in watch.items():
                    mine = {ob.name} if ob else {o.name for o in prop.children_recursive}
                    ob = ob or bpy.data.objects[f"{prop.name}_body"]
                    some, _ = geometry(ob, graph)
                    some = some[::max(1, len(some) // 40) | 1]  # (odd, or a cylinder gives one ring only)
                    count = 0
                    for p in some:
                        view = world_to_camera_view(scene, scene.camera, p)
                        if not (0 <= view.x <= 1 and 0 <= view.y <= 1 and view.z > 0):
                            continue
                        way = p - eye
                        # (its own near side in front of a far point is still the thing. No hit means nothing is in the way)
                        hit, _, _, _, first, _ = scene.ray_cast(graph, eye, way.normalized(), distance=way.length + .01)
                        count += not hit or first.name in mine
                    row["seen"][name] = round(count / len(some), 3)
            yield row
    finally:
        scene.frame_set(original[0], subframe=original[1])
