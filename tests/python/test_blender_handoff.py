"""Exercise both mug switches in headless Blender without a fitted character."""

import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class MugTest(unittest.TestCase):
    def test_pickup_and_release(self):
        script = """
import bpy
import math
import sys
import unittest

sys.path.insert(0, "lib/blender")
import acting
import kit

case = unittest.TestCase()
scene = bpy.context.scene
wrist = kit.empty("wrist")
hand = kit.empty("hand", wrist)
table = kit.empty("table")
table.rotation_euler.z = math.radians(179)
table.location = (.2, .1, .8)
pour = kit.empty("hand_pour", hand, rot=(.02, 0, 0))
bodies = [kit.empty("hand_body", pour), kit.empty("table_body", table)]
for frame, held in [(2, False), (3, True), (6, True), (7, False)]:
    kit.key(hand, "scale", frame, (int(held),) * 3)
    kit.key(table, "scale", frame, (int(not held),) * 3)
    kit.key(wrist, "location", frame, (.2, .1 + frame * .001, .8))
    kit.key(wrist, "rotation_euler", frame, (.01, 0, math.radians(-180 + frame)))


def sample(t):
    scene.frame_set(int(t), subframe=t % 1)
    visible = bodies[0] if 2.5 <= t < 6.5 else bodies[1]
    for body in bodies:
        for scale in body.matrix_world.to_scale():
            case.assertAlmostEqual(scale, float(body == visible), delta=1e-5)
    return visible.matrix_world.copy()


def baseline():
    return [(tuple(map(tuple, sample(f))), tuple(map(tuple, wrist.matrix_world))) for f in range(1, 10)]


before = baseline()
scene.frame_set(4, subframe=.25)
acting.mug_handoffs(hand, table)
case.assertEqual((scene.frame_current, scene.frame_subframe), (4, .25))
case.assertEqual(before, baseline())
for switch in (2.5, 6.5):
    poses = [sample(switch + i / 128) for i in range(-64, 65)]
    for a, b in zip(poses, poses[1:]):
        case.assertLess((a.translation - b.translation).length, .0002)
        angle = a.to_quaternion().rotation_difference(b.to_quaternion()).angle
        case.assertLess(min(angle, math.tau - angle), .005)
    a, b = sample(switch - .002), sample(switch + .002)
    case.assertLess((a.translation - b.translation).length, .00005)
    case.assertLess(max(row.length for row in a.to_3x3() - b.to_3x3()), .001)
print("handoffs passed")
"""
        result = subprocess.run(
            ["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "2",
             "--python-exit-code", "1", "--python-expr", script],
            cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("handoffs passed", result.stdout)
