"""Integration checks with factory Blender geometry. No rendering required."""

import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class ContactTest(unittest.TestCase):
    def test_grip_timing(self):
        self.run_blender("""
import bpy
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, "lib/blender")
from mug_grip import calibrate, validate
from timeline import SpecError

case = unittest.TestCase()
bpy.context.scene.frame_end = 300
rig = SimpleNamespace(pose=SimpleNamespace(bones={"ring.a.L": None}))
cup = SimpleNamespace(parent_bone="hand.L", parent=rig)
profile = json.loads(Path("examples/blender-kitchen/grips.json").read_text())["conal"]
validate(profile)
def reject(message, pickup=49, release=247, sips=(103, 170), **changes):
    events = [{"frame": pickup, "kind": "pick_up"}, {"frame": release, "kind": "put_down"}]
    events.extend({"kind": "sip", "frame": f} for f in sips)
    with case.assertRaisesRegex(SpecError, message):
        calibrate(rig, {1: None}, cup, None, events, {**profile, **changes})

reject("free first frame", pickup=21)
reject("free first frame", pickup=247, release=49)
reject("withdrawal", frames={**profile["frames"], "release_span": 45})
reject("both transfers", pickup=78)
reject("both transfers", carry=profile["carry"][::-1])
reject("Rest must follow", rest=[263, 280, .02])
reject("Rest must follow", rest=[265, 301, .02])
move = profile["carry"][0]
reject("pause needs", carry=[{**move, "pause": [103, 163, .5]}])
reject("forward needs", carry=[{**move, "forward": [[76, 0], [96, .1], [162, .1]]}])
reject("two increasing frames", rest=[280, 265, .02])
reject("two increasing frames", rest=[265, 280, False])
reject("peak frame", sip={"peak": True, "path": []})
reject("Sip path needs", sip={"peak": 170, "path": [[162, 0, 0], [168, 0, -.01], [190, 0, .1]]})
reject("Sip path needs", sip={"peak": 170, "path": [[162, 0, 0], [162, 0, -.01], [190, 0, 0]]})
reject("join two", carry=[move])
reject("one sip event", sips=(103, 171))
reject("one sip event", sips=(170, 172))

# Fail before pinning any handles on a rig with incomplete channels.
pole = bpy.data.objects["Cube"]
arm = SimpleNamespace(constraints=[])
rig.pose.bones["hand.L"] = SimpleNamespace(parent=arm, path_from_id=lambda name: name)
reject("elbow pole")
arm.constraints.append(SimpleNamespace(type="IK", target=None, pole_target=pole))
reject("keyed elbow")
pole.keyframe_insert("location", frame=79)
reject("start and end on elbow")

profile = json.loads(Path("examples/blender-kitchen/grips.json").read_text())["mara"]
bpy.context.scene.frame_end = 662
paths = profile["put_down_first"]
def bad_path(message, **edits):
    reject(message, pickup=467, release=363, put_down_first={**paths, **edits})

bad_path("arrival, empty", extra=[])
bad_path("start and finish together", pole=[[395, 0, 0, 0], [417, 0, 0, 0]])
bad_path("zero offsets", pole=[[394, 0, 0, 0], [417, 0, 0, -.2]])
bad_path("zero offsets", arrival=[[1, 0, 0, 0], [356, 0, .1, 0]])
bad_path("zero offsets", departure=[[474, 0, .02, 0], [662, 0, 0, 0]])
bad_path("increasing", empty=[[400, 0, 0, 0], [400, 0, 0, 0]])
bad_path("increasing", empty=[[400, 0, 0, 0], [402, 0, False, 0]])
bad_path("span the scene", arrival=[[2, 0, 0, 0], [356, 0, 0, 0]])
bad_path("span the scene", departure=[[474, 0, 0, 0], [661, 0, 0, 0]])
bad_path("both transfers", arrival=[[1, 0, 0, 0], [362, 0, 0, 0]])
bad_path("both transfers", departure=[[468, 0, 0, 0], [662, 0, 0, 0]])
bad_path("both transfers", empty=[[375, 0, 0, 0], [410, 0, 0, 0]])
bad_path("both transfers", empty=[[395, 0, 0, 0], [455, 0, 0, 0]])
reject("both transfers", pickup=363, release=467)
print("contact checks passed")
""")

    def test_fitted_fingers(self):
        self.run_blender("""
import bpy
import sys
import unittest
sys.path.insert(0, "lib/blender")
from contacts import fitted_fingers, grip_samples

case = unittest.TestCase()
handle = bpy.data.objects["Cube"]
mesh = bpy.data.meshes.new("Skin")
mesh.from_pydata([(1, 0, 0), (1.1, 0, 0), (0, 0, 0), (-.8, 0, 0), (0, 0, 0)], [], [])
body = bpy.data.objects.new("Hands", mesh)
bpy.context.scene.collection.objects.link(body)
body.parent = handle
body.vertex_groups.new(name="ring.a.L").add([0, 2], .4, "REPLACE")
body.vertex_groups.new(name="ring.b.L").add([1], 1, "REPLACE")
body.vertex_groups.new(name="hand.L").add([2], .6, "REPLACE")
body.vertex_groups.new(name="ring.a.R").add([3], 1, "REPLACE")
body.vertex_groups.new(name="thumb.a.L").add([4], 0, "REPLACE")
body.shape_key_add(name="Basis")
curl = body.shape_key_add(name="Curl")
curl.data[1].co.x = .7
for f, value in enumerate((0, 0, 1, 0), 1):
    handle.location.z = f
    handle.keyframe_insert("location", frame=f)
    curl.value = value
    curl.keyframe_insert("value", frame=f)

left = fitted_fingers(body, "left")
case.assertEqual(list(left), ["ring"])
frames = [(1, "approach"), (2, "closure"), (3, "hold"), (4, "release")]
def sample(pads, **limits):
    return list(grip_samples(bpy.context, handle, pads, frames, **limits))

rows = sample(left, contact_start=2, contact_end=3)
case.assertIsNone(rows[0]["drift"])
case.assertAlmostEqual(rows[1]["depth"], 0)
case.assertAlmostEqual(rows[1]["gap"], 0)
case.assertAlmostEqual(rows[2]["depth"], .3, places=5)
case.assertAlmostEqual(rows[2]["drift"], .4, places=5)
case.assertIsNone(rows[3]["drift"])
for row in sample(fitted_fingers(body, "right")):
    case.assertAlmostEqual(row["depth"], .2, places=5)
    case.assertIsNone(row["drift"])
with case.assertRaisesRegex(ValueError, "both contact"):
    sample(left, contact_start=2)
with case.assertRaisesRegex(ValueError, "No weighted"):
    fitted_fingers(handle, "left")
with case.assertRaisesRegex(ValueError, "anatomical"):
    fitted_fingers(body, "L")
handle.scale = (0, 0, 0)
with case.assertRaisesRegex(ValueError, "Cube.*frame 1"):
    sample(left)
handle.scale = (1, 1, 1)
body.modifiers.new("Double", "ARRAY").count = 2
with case.assertRaisesRegex(ValueError, "vertex count"):
    sample(left)
print("contact checks passed")
""")

    def test_face_crossing_between_clear_vertices(self):
        self.run_blender("""
import bpy
import sys
import unittest
sys.path.insert(0, "lib/blender")
from contacts import fitted_fingers, grip_samples

case = unittest.TestCase()
handle = bpy.data.objects["Cube"]
mesh = bpy.data.meshes.new("Pad")
mesh.from_pydata([(-2, 0, 0), (2, 0, 0), (0, 2, 0), (0, -2, 0)], [], [(0, 1, 2), (0, 3, 1)])
body = bpy.data.objects.new("Skin", mesh)
bpy.context.scene.collection.objects.link(body)
body.vertex_groups.new(name="ring.a.L").add([0, 1], 1, "REPLACE")
body.vertex_groups.new(name="ring.b.L").add([2], 1, "REPLACE")
body.vertex_groups.new(name="index.a.L").add([3], 1, "REPLACE")
for frame, z in enumerate((2, 0, 2), 1):
    body.location.z = z
    body.keyframe_insert("location", frame=frame)
frames = [(1, "approach"), (2, "closure"), (3, "release")]
pads = fitted_fingers(body, "left")
def sample(parts, **opts):
    return list(grip_samples(bpy.context, handle, parts, frames, **opts))

case.assertNotIn("face_overlap", sample(pads)[0])
for parts in (pads, {"ring": body}):
    rows = sample(parts, check_faces=True)
    ring = [r for r in rows if r["finger"] == "ring"]
    case.assertEqual([r["face_overlap"] for r in ring], [False, True, False])
    case.assertEqual(ring[1]["depth"], 0)
    case.assertAlmostEqual(ring[1]["gap"], 1)
    for row in rows:
        if row["finger"] == "index":
            case.assertIsNone(row["face_overlap"])
print("contact checks passed")
""")

    def test_mug_calibration(self):
        self.run_blender("""
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, "lib/blender")
from mug_grip import validate
from timeline import SpecError

case = unittest.TestCase()
profiles = json.loads(Path("examples/blender-kitchen/grips.json").read_text())
for profile in profiles.values():
    validate(profile)
p = profiles["conal"]
for changes in ({"curl": {"ring": [4]}}, {"path": [True, 0, 0]}, {"extra": 0},
                {"initial_curl": {"other": [1, 2]}}, {"initial_curl": {"middle": [1]}},
                {"frames": dict(p["frames"], release_span=4)}, {"frames": dict(p["frames"], release_span=True)},
                {"frames": dict(p["frames"], span=4)}, {"align_pickup": "false"},
                {"free_hand": [[1, 0, 0, 0], [1, 0, 0, 0]]},
                {"free_hand": [[1, 0, 0, 0], [3, 1, 0, 0]]},
                {"fold": dict(p["fold"], axis=[0, 0, 0])}, {"ring_tip": [[0, 1], [0, 2]]}):
    with case.assertRaisesRegex(SpecError, "mug.grip"):
        validate(dict(p, **changes))
print("contact checks passed")
""")

    def test_flared_grip(self):
        fixture = Path(__file__).resolve().parents[1] / "fixtures/blender-contacts/flared_grip.py"
        self.run_blender(fixture.read_text(encoding="utf-8"))

    def test_swivel_moves_wrist_and_fingers_together(self):
        self.run_blender("""
import math
import sys
import unittest
from mathutils import Quaternion, Vector
sys.path.insert(0, "lib/blender")
from contacts import swivel_grip

case = unittest.TestCase()
x, y, z = (Vector(axis) for axis in ((1,0,0), (0,1,0), (0,0,1)))
centre = Vector((3, -2, 4))
base = Quaternion(y, .7)
axis = base @ z
start = centre + base @ (2*x + z)
wrist, pose = swivel_grip(start, base, centre, axis * 3, math.pi / 2)
case.assertLess((wrist - centre - base @ (2*y + z)).length, 1e-5)
# A pad one unit inward stays on the cylinder and turns with the hand.
case.assertLess((wrist - pose @ x - centre - base @ (y + z)).length, 1e-5)
for direction, angle in ((z-z, 1), (z, math.nan)):
    with case.assertRaises(ValueError):
        swivel_grip(start, base, centre, direction, angle)
print("contact checks passed")
""")

    def test_hand_orientation(self):
        self.run_blender("""
import sys
import unittest
from mathutils import Matrix, Vector
sys.path.insert(0, "lib/blender")
from contacts import check_hand

case = unittest.TestCase()
x, y, z = (Vector(axis) for axis in ((1,0,0), (0,1,0), (0,0,1)))
rot = Matrix.Rotation(1.9, 3, "Y")
for side, across in (("left", x), ("right", -x)):
    nail = across - y
    check_hand(side, z, y, across, nail, contact_normal=across)
    check_hand(side, rot @ z, rot @ y, rot @ across, rot @ nail, contact_normal=rot @ across)
    with case.assertRaisesRegex(ValueError, "handedness"):
        check_hand(side, z, y, -across, -across-y)
    with case.assertRaisesRegex(ValueError, "towards index"):
        check_hand(side, z, y, across, -across-y)
    with case.assertRaisesRegex(ValueError, "away from palm"):
        check_hand(side, z, y, across, across+y)
    with case.assertRaisesRegex(ValueError, "away from prop"):
        check_hand(side, z, y, across, nail, contact_normal=-across)
    with case.assertRaisesRegex(ValueError, "Invalid"):
        check_hand(side, z, y, across, x-x)
print("contact checks passed")
""")

    def test_evaluated_surface_and_moving_anchor(self):
        self.run_blender("""
import bpy
import sys
import unittest
from mathutils import Vector
sys.path.insert(0, "lib/blender")
from contacts import Surface, geometry, relative_drift

case = unittest.TestCase()
cube = bpy.data.objects["Cube"]
cube.scale = (2, 1, 1)
cube.location.x = 5
cube.modifiers.new("Smooth", "SUBSURF").levels = 1
dg = bpy.context.evaluated_depsgraph_get()
points, faces = geometry(cube, dg)
case.assertGreater(len(points), 8)
case.assertGreater(len(faces), 6)
cube.modifiers.clear()
dg.update()
surface = Surface(cube, dg)
result = surface.measure([Vector((7.25, 0, 0)), Vector((6.6, 0, 0))])
case.assertAlmostEqual(result["gap"], .25, places=5)
case.assertAlmostEqual(result["depth"], .4, places=5)
with case.assertRaises(ValueError):
    surface.measure([])
cube.scale.y = -1
dg.update()
mirrored = Surface(cube, dg).measure([Vector((6.6, 0, 0))])
case.assertAlmostEqual(mirrored["depth"], .4, places=5)
anchor = cube.matrix_world.inverted() @ Vector((7, 0, 0))
cube.rotation_euler.z = 1.570796327
cube.location.z = 4
dg.update()
case.assertAlmostEqual(relative_drift(cube.matrix_world, Vector((5, 2, 4)), anchor), 0, places=5)
case.assertAlmostEqual(relative_drift(cube.matrix_world, Vector((5, 2, 3)), anchor), 1, places=5)
bpy.ops.curve.primitive_bezier_circle_add()
ring = bpy.context.object
ring.data.bevel_depth = .1
dg.update()
handle = Surface(ring, dg)
case.assertAlmostEqual(handle.measure([Vector((1, 0, .3))])["gap"], .2, places=3)
print("contact checks passed")
""")

    def test_box_clearance(self):
        self.run_blender("""
import bpy
import sys
import unittest
from math import pi
sys.path.insert(0, "lib/blender")
from contacts import box_clearance

case = unittest.TestCase()
bpy.ops.object.empty_add(location=(4, -2, 1))
root = bpy.context.object
root.rotation_euler.z = pi / 2
root.scale = (2, 1, .5)
root.keyframe_insert("location", frame=1)
root.location.y += 3
root.keyframe_insert("location", frame=2)
cube = bpy.data.objects["Cube"]
cube.parent = root
cube.scale = (.25, .5, .25)
cube.location.x = -.25
cube.keyframe_insert("location", frame=1)
cube.location.x = 2
cube.keyframe_insert("location", frame=2)
bpy.ops.curve.primitive_bezier_circle_add(radius=.5)
ring = bpy.context.object
ring.parent = root
ring.data.bevel_depth = .125
dg = bpy.context.evaluated_depsgraph_get()
def check(parts, lo=(-1, -1, -1), hi=(1, 1, 1)):
    return box_clearance(parts, root, lo, hi, dg)

bpy.context.scene.frame_set(1)
for face, expected in zip(check([cube])["x"], (.5, 1.0)):
    case.assertAlmostEqual(face, expected, places=5)
case.assertAlmostEqual(check([cube])["y"][0], .5, places=5)
case.assertAlmostEqual(check([cube, ring])["y"][0], .375, places=4)
bpy.context.scene.frame_set(2)
case.assertAlmostEqual(check([cube])["x"][1], -1.25, places=5)
for bounds in [(1, 0, 0), (0, 0), (0, float("nan"), 0)]:
    case.assertRaisesRegex(ValueError, "increasing 3D bounds", check, [cube], bounds)
case.assertRaisesRegex(ValueError, "at least one part", check, [])
root.scale.x = 0
dg.update()
case.assertRaises(ValueError, check, [cube])
print("contact checks passed")
""")

    def test_sphere_clearance(self):
        self.run_blender("""
import bpy
import sys
import unittest
from mathutils import Vector
sys.path.insert(0, "lib/blender")
from contacts import Surface, geometry

case = unittest.TestCase()
obj = bpy.context.object
obj.location.x = 2
graph = bpy.context.evaluated_depsgraph_get()
surface = Surface(obj, graph)
centre = Vector((2, 0, 1.25))
points, _ = geometry(obj, graph)
case.assertGreater(min((p - centre).length for p in points), .5)
case.assertAlmostEqual(surface.sphere_clearance(centre, .5), -.25)
case.assertAlmostEqual(surface.sphere_clearance(centre, .25), 0)
case.assertAlmostEqual(surface.sphere_clearance((2, 0, 0), .25), .75)
obj.location.z = -1
bpy.context.view_layer.update()
case.assertAlmostEqual(Surface(obj, graph).sphere_clearance(centre, .5), .75)
case.assertAlmostEqual(surface.sphere_clearance(centre, .5), -.25)
for radius in (0, -1, float("inf"), float("nan")):
    case.assertRaises(ValueError, surface.sphere_clearance, centre, radius)
for invalid in ((0, 0), (0, 0, float("nan"))):
    case.assertRaises(ValueError, surface.sphere_clearance, invalid, .5)
print("contact checks passed")
""")

    def run_blender(self, script):
        result = subprocess.run(
            [
                "blender",
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "2",
                "--python-exit-code",
                "1",
                "--python-expr",
                script,
            ],
            check=False,
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("contact checks passed", result.stdout)
