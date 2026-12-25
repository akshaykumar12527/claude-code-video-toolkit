"""One prop picked up, carried and set down somewhere else."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from carry_check import hooked, judge

BLENDER = shutil.which("blender")
RUN = ["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "3", "--python-exit-code", "1"]


def take():
    standing = dict(held=False, copies=1, crossings={}, rest_move_mm=0, rest_gap_mm=1)
    holding = dict(held=True, copies=1, crossings={}, slip_mm=0, gap_mm=.1, tilt_deg=3, hooked=["middle", "ring"])
    rows = [dict(standing), dict(holding), dict(holding), dict(standing)]
    for frame, row in enumerate(rows, 1):
        row["frame"] = frame
    return rows


class JudgeTest(unittest.TestCase):
    def test_a_good_take_passes(self):
        self.assertEqual(judge(take()), {})

    def test_each_fault_is_named_alone(self):
        for index, change, name in (
            (2, {"slip_mm": 12}, "slip"),
            (2, {"gap_mm": 9}, "lost contact"),
            (2, {"tilt_deg": 20}, "tilt"),
            (2, {"hooked": ["ring"]}, "not gripped"),
            (2, {"copies": 2}, "copies"),
            (2, {"crossings": {"hand in handle": 0}}, "hand in handle"),
            (3, {"rest_move_mm": 4}, "moved untouched"),
            (3, {"rest_gap_mm": -7}, "not standing"),
            (3, {"handoff_mm": 7}, "handoff jump"),
            (3, {"seen": {"prop": .1}}, "prop hidden"),
            (2, {"slip_mm": float("nan")}, "slip"),
        ):
            with self.subTest(name=name):
                rows = take()
                rows[index].update(change)
                found = judge(rows)
                self.assertEqual(list(found), [name])
                self.assertEqual((found[name]["frame"], found[name]["frames"]), (index + 1, 1))

    def test_limits_and_empty_takes(self):
        rows = take()
        rows[1]["slip_mm"] = 3
        self.assertEqual(judge(rows, {"slip_mm": 4}), {})
        with self.assertRaises(ValueError):
            judge(rows, {"slip": 4})
        for part in ([], rows[:1], rows[1:3]):
            with self.assertRaises(ValueError):
                judge(part)

    def test_only_a_digit_through_the_loop_counts(self):
        loop = (.058, .054, .0465)
        self.assertTrue(hooked([(.12, -.04, 0), (.08, -.01, 0), (.08, .02, 0)], *loop))
        self.assertFalse(hooked([(.12, -.04, 0), (.08, -.02, 0), (.08, -.01, 0)], *loop))  # beside it
        self.assertFalse(hooked([(.13, -.04, 0), (.13, .02, 0)], *loop))  # past the bar
        self.assertFalse(hooked([(.08, -.04, .07), (.08, .02, .07)], *loop))  # over the top
        self.assertFalse(hooked([(.095, -.04, .04), (.095, .02, .04)], *loop))  # outside the arc's corner
        self.assertFalse(hooked([(.05, -.04, 0), (.05, .02, 0)], *loop))  # inside the wall
        self.assertFalse(hooked([(.08, .02, 0), (.08, 0, 0), (.08, .02, 0)], *loop))  # touches and returns
        self.assertTrue(hooked([(.08, .02, 0), (.08, 0, 0), (.08, -.02, 0)], *loop))

    def test_a_whole_take_ends_where_it_should(self):
        rows = take()
        for row in rows:
            row["at"] = (1, 0, 1)
        self.assertEqual(judge(rows, goal=(1, 0, 1)), {})
        self.assertEqual(list(judge(rows[:3], goal=(1, 0, 1))), ["not one whole carry"])
        self.assertEqual(list(judge(rows, goal=(1, .02, 1))), ["wrong place"])


@unittest.skipUnless(BLENDER, "Blender required")
class CarryTest(unittest.TestCase):
    def test_a_mug_stays_where_it_was_until_it_is_picked_up(self):
        script = """
import sys
sys.path.insert(0, "lib/blender")
import bpy
from mathutils import Vector
import acting, cast, kit
from character import ClayPerson
from kitchen import Kitchen

class Mug(Kitchen):
    def __init__(self):
        self.m, self.kp, self.mug_cfg = {}, {"accent1": "#D9482B"}, {}

bpy.ops.wm.read_factory_settings(use_empty=True)
kit.setup_render(24, (320, 180))
who = ClayPerson("dev", cast.resolve({"id": "dev", "seed": 8}, "."))
who.place("stand", (0, 0), 0)
bpy.context.view_layer.update()
shoulder = who.spine.matrix_world @ Vector(who.SH[1])
held, standing = Mug()._mug("cup_hand"), Mug()._mug("cup_table")
held.scale = (0, 0, 0)
a = shoulder + Vector((0, -.32, -.22))
b = a + Vector((.12, 0, .03))
standing.location = a
acting.take_up(who, held, standing, 5, 25, "left")
turned = standing.rotation_euler.copy()
acting.put_down(who, held, standing, b, 50, 70, "left")
scene = bpy.context.scene
# A pub or a lecture hall has no mug_handoffs. The new copy must not grow at the old place.
scene.frame_set(70, subframe=.5)
assert (standing.matrix_world.translation - b).length < 1e-5, standing.location
acting.mug_handoffs(held, standing)
for f in range(1, 90):
    scene.frame_set(f)
    if 25 <= f <= 70:
        assert held.scale.x == 1 and standing.scale.x == 0, f
        continue
    want = a if f < 25 else b
    assert standing.scale.x == 1 and held.scale.x == 0, f
    assert (standing.matrix_world.translation - want).length < 1e-5, (f, standing.location, want)
    if f < 25:
        assert abs(standing.rotation_euler.z - turned.z) < 1e-5, f
print("carry passed")
"""
        result = subprocess.run([*RUN, "--python-expr", script], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-3000:])
        self.assertIn("carry passed", result.stdout)

    def test_a_hidden_or_turned_prop_is_caught(self):
        script = """
import math, sys
sys.path[:0] = ["lib/blender", "examples/blender-studio"]
import bpy
import carry_check, kit
from carry import Mug
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rig = bpy.data.objects.new("rig", bpy.data.armatures.new("rig"))
kit.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
names = ["hand.L", "spine"] + [f"{d}.{p}.L" for d in ("thumb", "index", "middle", "ring", "little") for p in "ab"]
for name in names:
    bone = rig.data.edit_bones.new(name)
    bone.head, bone.tail = (0, 3, 0), (0, 3, .1)
bpy.ops.object.mode_set(mode="OBJECT")
body = bpy.data.objects.new("body", bpy.data.meshes.new("body"))
kit.link(body)
body.data.from_pydata([(i * .1 + j, 3 + k, 0) for i in range(len(names)) for j, k in ((0, 0), (.05, 0), (0, .05))], [],
                      [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(names))])
for i, name in enumerate(names):
    body.vertex_groups.new(name=name).add([3 * i, 3 * i + 1, 3 * i + 2], 1, "REPLACE")
room = Mug()
held, standing = room._mug("cup_hand"), room._mug("cup_table")
stand = kit.box("stand", (.2, .2, 1), None, loc=(0, 0, .5))
for ob in (held, standing):
    ob.location = (0, 0, 1 + room.MUG_H / 2 + .001)
for f, on in ((1, 0), (2, 1), (3, 0)):
    kit.key(held, "scale", f, (on,) * 3)
    kit.key(standing, "scale", f, (1 - on,) * 3)
kit.key(standing, "rotation_euler", 2, (0, 0, 0))
kit.key(standing, "rotation_euler", 3, (0, 0, math.pi))
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
kit.link(camera)
camera.location, camera.rotation_euler = (0, -2, 1.06), (math.pi / 2, 0, 0)
scene.camera = camera


def rows():
    return list(carry_check.sample(bpy.context, body, rig, held, standing, {"stand": stand}, (1, 2, 3),
                                   watch={"prop": None}, look_every=1))


seen = rows()
assert all(r["seen"]["prop"] > .9 for r in seen), seen
assert seen[1]["handoff_mm"] < .01 and seen[2]["handoff_mm"] > 190, seen
shift = Matrix.Translation((.0008, -.0013, .0008)) @ Matrix.Rotation(.008, 4, Vector((-1, 0, 1)).normalized())
assert abs(carry_check.moved(Matrix(), shift) - shift.translation.length) < 1e-7
kit.box("panel", (1, .01, 1), None, loc=(0, -.12, 1))  # just in front of the mug
assert all(r["seen"]["prop"] == 0 for r in rows())
print("caught")
"""
        result = subprocess.run([*RUN, "--python-expr", script], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-3000:])
        self.assertIn("caught", result.stdout)

    def test_the_example_passes_and_its_faults_fail(self):
        fixture = ROOT / "tests/fixtures/blender-fitted"
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            shutil.copy(fixture / "mara.json", tmp)
            fit = subprocess.run([sys.executable, "tools/blender_render.py", "fit", "--model", fixture / "mara.glb",
                                  "--fit", fixture / "fit.json", "--out", tmp / "mara-fitted.blend"],
                                 cwd=ROOT, capture_output=True, text=True, timeout=300)
            self.assertEqual(fit.returncode, 0, fit.stdout[-3000:] + fit.stderr[-3000:])
            jobs = {}
            for name, wanted in (("clean", "clean"), ("again", "clean"), ("clip", "clip"), ("slip", "slip")):
                with open(tmp / f"{name}.log", "w") as log:
                    jobs[name] = subprocess.Popen([*RUN, "-P", "examples/blender-studio/carry.py", "--", tmp,
                                                   tmp / name, "--take", wanted],
                                                  cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            try:
                codes = {name: job.wait(timeout=300) for name, job in jobs.items()}
            finally:
                for job in jobs.values():
                    job.kill()
            logs = {name: (tmp / f"{name}.log").read_text()[-3000:] for name in jobs}
            self.assertEqual(codes, {"clean": 0, "again": 0, "clip": 3, "slip": 3}, logs)
            report = {name: json.loads((tmp / name / "report.json").read_text()) for name in jobs}
        self.assertEqual(report["clean"]["failures"], {})
        self.assertEqual(report["clean"]["digest"], report["again"]["digest"])
        self.assertEqual(list(report["clip"]["failures"]), ["hand in handle"])
        self.assertAlmostEqual(report["slip"]["failures"]["slip"]["value"], 12, delta=.1)
        for row in report["clip"]["rows"]:
            if row["held"]:
                self.assertLess(row["slip_mm"], .1)  # a steady grip can still be a clipped one


if __name__ == "__main__":
    unittest.main()
