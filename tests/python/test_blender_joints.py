"""Measure evaluated two-bone arms without rendering."""

import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class JointTest(unittest.TestCase):
    def test_motion(self):
        script = """
import bpy
import math
import sys
import unittest

sys.path.insert(0, "lib/blender")
from joints import joint_motion
from mathutils import Quaternion

case = unittest.TestCase()
scene = bpy.context.scene
scene.render.fps = 30
scene.render.fps_base = 1.001
bpy.ops.object.armature_add(enter_editmode=True)
rig = bpy.context.object
bones = rig.data.edit_bones
upper = bones[0]
upper.name = "upper"
fore = bones.new("fore")
fore.parent = upper
fore.head = upper.tail
fore.tail = (0, 0, 2)
fore.use_connect = True
bpy.ops.object.mode_set(mode="POSE")
arm = rig.pose.bones["upper"]
elbow = rig.pose.bones["fore"]
arm.rotation_mode = elbow.rotation_mode = "XYZ"


def animate(bends, twists):
    for frame, (bend, twist) in enumerate(zip(bends, twists, strict=True), 1):
        arm.rotation_euler.z = math.radians(30 * frame)
        elbow.rotation_euler = (math.radians(bend), math.radians(twist), 0)
        for bone in (arm, elbow):
            bone.keyframe_insert("rotation_euler", frame=frame)


animate([0] * 5, [0, 0, 60, 0, 0])
tips = []
for frame in range(1, 6):
    scene.frame_set(frame)
    tips.append(arm.matrix.inverted() @ elbow.tail)
case.assertLess(max((tip - tips[0]).length for tip in tips), 1e-5)

scene.frame_set(9, subframe=.25)


def measure():
    rows = joint_motion(bpy.context, rig, ["fore"], 1, 5)
    case.assertEqual((scene.frame_current, scene.frame_subframe), (9, .25))
    case.assertEqual([r["frame"] for r in rows], list(range(1, 6)))
    case.assertIsNone(rows[0]["speed_deg_s"])
    return rows


for size in (.65, 1.25):
    rig.scale = (size,) * 3
    animate([0] * 5, [0, 0, 60, 0, 0])
    rows = measure()
    case.assertLess(max(r["bend_deg"] for r in rows), .05)
    case.assertEqual([r["frame"] for r in rows[1:] if r["speed_deg_s"] > 180], [3, 4])
    case.assertAlmostEqual(rows[2]["speed_deg_s"], 60 * 30 / 1.001, delta=.01)

    animate([10, 12, 75, 16, 18], [0] * 5)
    rows = measure()
    case.assertEqual([r["frame"] for r in rows if r["bend_deg"] > 45], [3])
    case.assertAlmostEqual(rows[2]["bend_deg"], 75, delta=.01)
    case.assertAlmostEqual(rows[2]["speed_deg_s"], 63 * 30 / 1.001, delta=.01)

    animate([10, 12, 14, 16, 18], [0] * 5)
    rows = measure()
    for row in rows[1:]:
        case.assertLess(row["bend_deg"], 45)
        case.assertAlmostEqual(row["speed_deg_s"], 2 * 30 / 1.001, delta=.01)

    animate([0] * 5, [177, 179, -179, -177, -175])
    for row in measure()[1:]:
        case.assertAlmostEqual(row["speed_deg_s"], 2 * 30 / 1.001, delta=.01)

case.assertEqual(measure(), joint_motion(bpy.context, rig, "fore", 1, 5))
case.assertEqual(measure(), joint_motion(bpy.context, rig, ["fore", "fore"], 1, 5))
for name in ("missing", "upper"):
    with case.assertRaisesRegex(ValueError, name):
        joint_motion(bpy.context, rig, [name], 1, 5)
    case.assertEqual(scene.frame_current, 9)
with case.assertRaises(ValueError):
    joint_motion(bpy.context, rig, ["fore"], 1, 1)

# Both encodings end ten degrees from rest. One interpolates through a half turn.
elbow.rotation_mode = "QUATERNION"
for sign in (-1, 1):
    elbow.rotation_quaternion = Quaternion()
    elbow.keyframe_insert("rotation_quaternion", frame=6)
    turn = Quaternion((1, 0, 0), math.radians(10))
    elbow.rotation_quaternion = -turn if sign < 0 else turn
    elbow.keyframe_insert("rotation_quaternion", frame=7)
    whole = joint_motion(bpy.context, rig, "fore", 6, 7)
    case.assertAlmostEqual(whole[1]["speed_deg_s"], 10 * 30 / 1.001, delta=.01)
    sampled = joint_motion(bpy.context, rig, "fore", 6, 7, subdivisions=2)
    case.assertEqual([row["frame"] for row in sampled], [6, 6.5, 7])
    case.assertIsNone(sampled[0]["speed_deg_s"])
    step_angle = 175 if sign < 0 else 5
    for row in sampled[1:]:
        case.assertAlmostEqual(row["speed_deg_s"], step_angle * 60 / 1.001, delta=.1)
    case.assertEqual((scene.frame_current, scene.frame_subframe), (9, .25))

rows = joint_motion(bpy.context, rig, "fore", 5, 7, subdivisions=4)
case.assertEqual([r["frame"] for r in rows], [5, 5.25, 5.5, 5.75, 6, 6.25, 6.5, 6.75, 7])
case.assertTrue(all(isinstance(row["frame"], int) for row in rows[::4]))
for bad in (0, -1, 1.5, True):
    with case.assertRaisesRegex(ValueError, "subdivisions"):
        joint_motion(bpy.context, rig, "fore", 6, 7, subdivisions=bad)
print("motion checks passed")
"""
        result = subprocess.run(
            ["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "2",
             "--python-exit-code", "1", "--python-expr", script],
            cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("motion checks passed", result.stdout)
