"""Check fitted weights in Blender near the collar and on grafted hands."""

from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class SkinWeights(unittest.TestCase):
    def test_blending_at_the_end_of_the_collar(self):
        scene = """
import bpy
import sys
import unittest

sys.path.insert(0, "lib/blender")
from fit_model import skin

case = unittest.TestCase()
body = bpy.data.objects["Cube"]
groups = [body.vertex_groups.new(name=n) for n in ("spine", "neck", "upper.L", "upper.R")]
for g, value in zip(groups, (0.50, 0.43, 0.25, 0.25)):
    g.add(list(range(7)), value, 'REPLACE')
fraction = [0.0, 0.00005, 0.5, 0.9997, 0.99985, 0.99995, 1.0, 0.4]
case.assertEqual(skin(body, fraction), 1)
for v, expected in zip(body.data.vertices, fraction, strict=True):
    weights = {g.group: g.weight for g in v.groups}
    case.assertAlmostEqual(sum(weights.values()), 1.0, delta=1e-6)
    case.assertAlmostEqual(weights.get(groups[1].index, 0), expected, delta=1e-6)
    if expected == 1:
        case.assertEqual(len(weights), 1)
case.assertAlmostEqual(groups[0].weight(7), 0.6, delta=1e-6)
"""
        self._probe(scene)

    def test_grafted_hand_keeps_the_ratios_after_pruning(self):
        scene = """
import sys
import unittest
import numpy as np

sys.path.insert(0, "lib/blender")
from hands import _hand_weights

case = unittest.TestCase()
original = {
    "fore": np.array([0.4995, 0.0004, 0.0]),
    "hand": np.array([0.4995, 0.7497, 0.9988]),
    "index.a": np.array([0.001, 0.2499, 0.0012]),
}
kept = _hand_weights(original)
np.testing.assert_allclose(sum(kept.values()), 1, atol=1e-7)
np.testing.assert_allclose(kept["fore"], [0.5, 0, 0])
np.testing.assert_allclose(kept["hand"], [0.5, 0.75, 0.9988])
np.testing.assert_allclose(kept["index.a"], [0, 0.25, 0.0012])
case.assertEqual(original["index.a"][0], 0.001)
with case.assertRaisesRegex(ValueError, "no usable"):
    _hand_weights({"hand": np.array([1.0, 0.0009])})
"""
        self._probe(scene)

    def test_sleeve_blend_uses_the_chosen_collar(self):
        scene = """
import bpy
import sys
import unittest

sys.path.insert(0, "lib/blender")
from fit_model import shoulder_blend

case = unittest.TestCase()
src = {"shL": (0, 0, 0), "elL": (1, 0, 0)}

def sleeve(mask, split=False):
    # Two strips. The proxy puts the first middle point on the neck.
    # The fitted collar instead protects the second, split at a UV seam.
    mesh = bpy.data.meshes.new("Sleeve")
    points = [(x, y, 0) for y in (0, 0.1) for x in (-0.5, 0, 0.5)]
    points.append(points[4])
    mesh.from_pydata(points, [(0, 1), (1, 2), (3, 4), (6, 5)], [])
    body = bpy.data.objects.new("Sleeve", mesh)
    spine, neck, arm = [body.vertex_groups.new(name=n) for n in ("spine", "neck", "upper.L")]
    spine.add([0, 3, 4, 6], 1, 'REPLACE')
    spine.add([1], 0.9, 'REPLACE')
    neck.add([1], 0.1, 'REPLACE')
    arm.add([2, 5], 1, 'REPLACE')
    if split:
        spine.add([6], 0.75, 'REPLACE')
        arm.add([6], 0.25, 'REPLACE')
    moved = shoulder_blend(body, src, 0.35, 1, rounds=2, head_weights=mask)
    return moved["L"], [next((g.weight for g in mesh.vertices[i].groups if g.group == arm.index), 0)
                         for i in (1, 4, 6)]

case.assertEqual(sleeve(None), (1, [0, 0.5, 0.5]))
case.assertEqual(sleeve([0, 0, 0, 0, 0.01, 0, 0]), (1, [0.5, 0, 0]))
case.assertEqual(sleeve([1] * 7), (0, [0, 0, 0]))
case.assertEqual(sleeve([0, 0, 0, 0, 0.01, 0, 0], split=True), (1, [0.5, 0, 0.25]))
"""
        self._probe(scene)

    def _probe(self, scene):
        result = subprocess.run(
            [
                shutil.which("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                scene,
            ],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
