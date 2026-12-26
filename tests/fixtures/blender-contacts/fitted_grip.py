"""Compare a fitted kitchen grip against the unedited action in a checked scene."""

import itertools
import json
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "lib/blender"))
from contacts import Surface, fitted_fingers, geometry
from joints import joint_motion
from mug_grip import calibrate

scene = bpy.context.scene
objects = scene.objects
name = "mara" if "mara_rig" in objects else "conal"
profile = json.loads((root / "examples/blender-kitchen/grips.json").read_text())[name]
events = json.loads(Path(bpy.data.filepath).with_name("events.json").read_text())["events"]
rig, body = objects[name + "_rig"], objects[name + "_body"]
pads = fitted_fingers(body, "left")
faces = {d: p.faces() for d, p in pads.items()}
bones = ["hand.L"] + [f"{d}.{part}.L" for d in pads for part in "ab"]
switches = [e["frame"] - (e["kind"] == "pick_up") for e in events if e["kind"] in ("pick_up", "put_down")]
assert len(switches) == 2

# Include palm and boundary faces in the collision test, even when only
# one vertex belongs to the hand. Use complete finger faces for self contact.
def patch(ids):
    polys = [tuple(p.vertices) for p in body.data.polygons if ids.intersection(p.vertices)]
    indices = sorted({i for p in polys for i in p})
    lookup = {v: i for i, v in enumerate(indices)}
    return indices, [[lookup[i] for i in p] for p in polys]


def hand_patch(side, fingers):
    palm = body.vertex_groups["hand." + side].index
    ids = {i for p in fingers.values() for i in p.indices}
    ids.update(v.index for v in body.data.vertices if v.groups and max(v.groups, key=lambda g: g.weight).group == palm)
    return patch(ids)


left = hand_patch("L", pads)
right = hand_patch("R", fitted_fingers(body, "right"))


# Include seams at the edge of the shirt.
spine = body.vertex_groups["spine"].index
torso = patch({v.index for v in body.data.vertices
               if v.groups and max(v.groups, key=lambda g: g.weight).group == spine})
assert torso[0]
if name == "conal":
    neck = body.vertex_groups["neck"].index
    head = patch({v.index for v in body.data.vertices
                  if v.groups and max(v.groups, key=lambda g: g.weight).group == neck})
    assert head[0]
    # This fitted mouth has only the lower lip in material slot zero.
    lip = {i for p in objects["conal_mouth"].data.polygons if p.material_index == 0 for i in p.vertices}
    assert len(lip) == 33 * 8


def surface_tree(mesh, patch):
    indices, polygons = patch
    vertices = mesh.data.vertices
    mat = mesh.matrix_world
    return BVHTree.FromPolygons([mat @ vertices[i].co for i in indices], polygons)


def samples():
    start = scene.frame_start
    dense = "--dense" in sys.argv
    for f in range(start, scene.frame_end + 1):
        steps = 128 if f in switches else 4 if dense and f < scene.frame_end else 1
        for i in range(steps):
            scene.frame_set(f, subframe=i / steps)
            graph = bpy.context.evaluated_depsgraph_get()
            held = objects["cup_hand"].scale.x > .5
            prefix = "cup_hand_" if held else "cup_table_"
            handle = objects[prefix + "handle"]
            wrist = rig.pose.bones["hand.L"].matrix.copy() if held else None
            yield f + i / steps, graph, prefix, handle, wrist


def pairs(graph):
    trees = {d: BVHTree.FromPolygons(p.points(graph), faces[d]) for d, p in pads.items()}
    return {(a, b) for a, b in itertools.combinations(pads, 2) if trees[a].overlap(trees[b])}


def peaks():
    result = []
    for f in switches:
        start, end = f - 14, f + 16
        if name == "conal":
            start, end = (26, 64) if f == 48 else (233, 284)
        rows = joint_motion(bpy.context, rig, bones, start, end, subdivisions=8)
        for wrist in (True, False):
            result.append(max(row["speed_deg_s"] or 0 for row in rows if (row["bone"] == "hand.L") == wrist))
    if name == "conal":
        rows = joint_motion(bpy.context, rig, ["hand.L"], switches[0] + 1, switches[1], subdivisions=8)
        result.append(max(row["speed_deg_s"] or 0 for row in rows))
    return result


def same(a, b):
    return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb)) < 1e-6


# On a calibrated source build compare the same rig with the correction
# off and on. The uncalibrated fixtures still compare the two actions.
smooth = body.modifiers.get("Skin correction") if "--check-skin" in sys.argv else None
if "--check-skin" in sys.argv:
    assert smooth and smooth.show_render and smooth.show_viewport and smooth.iterations == (11 if name == "mara" else 20)
    smooth.show_viewport = False


def finger_points(graph):
    return [point for patch in pads.values() for point in patch.points(graph)]


landmarks = (1, 330, 363, 405, 467, 483, 660) if name == "mara" else (49, 106, 148, 170, 247)
original_points = {}
before = {}
for t, graph, _, handle, wrist in samples():
    before[t] = handle.matrix_world.copy(), wrist, pairs(graph)
    if smooth and t in landmarks:
        original_points[t] = finger_points(graph)
speeds = peaks()
if smooth:
    smooth.show_viewport = True
else:
    targets = {s: objects[f"{name}_hand_t{s}"] for s in (1, -1)}
    calibrate(rig, targets, objects["cup_hand"], objects["cup_table"], events, profile)
gaps = []
lip_gaps = []
release = next(e["frame"] for e in events if e["kind"] == "put_down")
previous = None
peak_travel = 0
for t, graph, prefix, handle, wrist in samples():
    mug, original, overlaps = before[t]
    if t in original_points:
        assert finger_points(graph) == original_points[t], ("finger surface moved", t)
    changing = not smooth and any(m["forward"][0][0] < t < m["forward"][-1][0]
                                  for m in profile.get("carry", []))
    sipping = name == "conal" and 162 < t < 190
    if name == "conal" and t in (153, 197):
        # The neighbouring carry ramps run between zero and 105 mm.
        # An unpinned sip pulled the second midpoint forward by 7.47 mm.
        assert abs(objects["conal_hand_t1"].delta_location.y + .0525) < 1e-6, ("carry midpoint", t)
    walking = name == "mara" and (t < 356 or t > 474)
    if (sipping or walking) and not smooth:
        changing = True
        if t == int(t):
            assert same(original.to_3x3(), wrist.to_3x3()), ("held rotation", t)
    if changing:
        assert wrist is not None
        old_lock = (rig.matrix_world @ original).inverted() @ mug
        new_lock = (rig.matrix_world @ wrist).inverted() @ handle.matrix_world
        assert same(old_lock, new_lock), ("grip moved", t)
    else:
        assert same(mug, handle.matrix_world), ("mug moved", t)
    assert (wrist is None) == (original is None)
    if wrist is not None and not changing:
        assert same(original, wrist), ("held wrist moved", t)
    current = pairs(graph)
    assert current <= overlaps, ("new finger intersection", t)
    if name == "conal":
        assert not current, ("finger intersection", t, current)
        if t >= release:
            position = rig.matrix_world @ rig.pose.bones["hand.L"].head
            if previous:
                elapsed = (t - previous[0]) * scene.render.fps_base / scene.render.fps
                peak_travel = max(peak_travel, (position - previous[1]).length / elapsed)
            previous = t, position
    mesh = body.evaluated_get(graph)
    hand = surface_tree(mesh, left)
    other = surface_tree(mesh, right)
    bar = Surface(handle, graph)
    chest = surface_tree(mesh, torso)
    assert not hand.overlap(chest), ("hand against torso", t)
    assert not bar.tree.overlap(chest), ("handle against torso", t)
    check_face = name == "conal" and 160 <= t <= 194
    if check_face:
        face = surface_tree(mesh, head)
        points, polygons = geometry(objects["conal_mouth"], graph)
        mouth = BVHTree.FromPolygons(points, polygons)
        assert not hand.overlap(face) and not hand.overlap(mouth), ("hand against face", t)
        assert not bar.tree.overlap(face) and not bar.tree.overlap(mouth), ("handle against face", t)
    assert not hand.overlap(bar.tree) and not other.overlap(bar.tree), ("handle", t)
    for part in (prefix + "body", prefix + "rim", "desk_top", "lap_base", "lid"):
        surface = Surface(objects[part], graph)
        if part.startswith(prefix):
            assert not surface.tree.overlap(chest), (part, "against torso", t)
            if check_face:
                assert not surface.tree.overlap(face), (part, "against head", t)
                assert not surface.tree.overlap(mouth), (part, "against mouth", t)
                if part.endswith("_rim") and 165 <= t <= 185:
                    lip_gaps.append((min(surface.tree.find_nearest(points[i])[3] for i in lip), t))
        assert not hand.overlap(surface.tree), (part, t)
        # Allow intentional contact with the laptop while opening it.
        if part.startswith(prefix) or (name == "mara" and t >= 420):
            assert not other.overlap(surface.tree), ("free hand", part, t)
    if wrist is not None:
        # Sampling both surfaces gives an upper bound on the closest gap.
        points = pads["ring"].points(graph)
        ring = BVHTree.FromPolygons(points, faces["ring"])
        gap = min(bar.measure(points)["gap"], min(ring.find_nearest(p)[3] for p in geometry(handle, graph)[0]))
        gaps.append((gap, t))

if name == "conal":
    assert lip_gaps and max(lip_gaps)[0] < .001, max(lip_gaps, default=None)
    print("Largest lower lip gap", max(lip_gaps))
    assert 0 < peak_travel < .73, ("wrist speed after release", peak_travel)
assert gaps and max(gaps)[0] < .001, max(gaps)
after = peaks()
if name == "conal":
    assert after[-1] < 450, ("wrist speed during carry", after[-1])
assert all(a <= b + .1 for a, b in zip(after, speeds)), (speeds, after)
print("Grip samples", len(before), "worst ring gap", max(gaps), "peak wrist and finger speeds", speeds, after)
