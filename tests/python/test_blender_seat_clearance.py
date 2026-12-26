"""A seat can meet a face between vertices. Test the whole footprint."""

import itertools
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from seat_clearance import lowest_over


class SeatTests(unittest.TestCase):
    def test_interior_of_large_face_and_winding(self):
        # z = 7 + 2 x - y. The minimum over the seat is at (-1, 1).
        v = np.array([[-8, -8, -1], [8, -8, 31], [0, 8, -1]], dtype=float)
        before = v.copy()
        for order in itertools.permutations(range(3)):
            self.assertAlmostEqual(lowest_over(v, [order], (0, 0), (1, 1)), 4)
        np.testing.assert_array_equal(v, before)

    def test_crossing_edge_below_an_inside_vertex(self):
        v = [[0, 0, 8], [-3, 0, -1], [3, 0, 5]]
        self.assertAlmostEqual(lowest_over(v, [[0, 1, 2]], (0, 0), (1, 1)), 1)
        self.assertAlmostEqual(lowest_over(v, [[0, 1, 2]], (1, 0), (0.25, 1)), 2.75)

    def test_grazing_a_corner_or_a_side_counts(self):
        v = [[0, 2, 1], [2, 0, 5], [2, 2, 0]]
        self.assertAlmostEqual(lowest_over(v, [[0, 1, 2]], (0, 0), (1, 1)), 3)
        self.assertIsNone(lowest_over(v, [[0, 1, 2]], (0, 0), (1, 0.99)))
        wall = [[1, -2, 8], [1, 2, 0], [1, 3, 9]]
        self.assertAlmostEqual(lowest_over(wall, [[0, 1, 2]], (0, 0), (1, 1)), 2)

    def test_only_used_faces_count(self):
        v = [[0, 0, -8], [-1, -1, 4], [1, -1, 4], [0, 1, 3], [0, 1, 2]]
        high = [[1, 2, 3]]
        self.assertEqual(lowest_over(v, high, (0, 0), (1, 1)), 3)
        self.assertEqual(lowest_over(v, high + [[1, 2, 4]], (0, 0), (1, 1)), 2)
        self.assertIsNone(lowest_over(v, high, (3, 0), (1, 1)))
        self.assertIsNone(lowest_over(v, np.empty((0, 3), dtype=int), (0, 0), (1, 1)))

    def test_wrong_shapes_indices_and_footprint(self):
        base = [np.eye(3), [[0, 1, 2]], [0, 0], [1, 1]]
        for k, cases in enumerate(
            [
                [[1, 2, 3], np.eye(3, dtype=complex), [[0, 0, float("nan")]] * 3],
                [[[0, 1]], [[-1, 1, 2]], [[0, 1, 3]], [[0.0, 1, 2]], [[True, False, True]]],
                [[0], [0, np.inf], [1.0e20, 1.0e20]],
                [[1], [0, 1], [-1, 2], [np.nan, 1], [np.inf, 2]],
            ]
        ):
            for bad in cases:
                args = base.copy()
                args[k] = bad
                with self.subTest(field=k, bad=bad), self.assertRaises(ValueError):
                    lowest_over(*args)

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_evaluated_pose_and_parent_scale(self):
        code = """
import bpy, sys
sys.path.insert(0, "lib/blender")
from seat_clearance import mesh_lowest_over
scene = bpy.context.scene
body = bpy.data.objects["Cube"]
parent = bpy.data.objects.new("Rig", None)
scene.collection.objects.link(parent)
body.parent = parent
parent.location = (4, -2, 8)
parent.scale = (2, 3, 4)
body.shape_key_add(name="Basis")
key = body.shape_key_add(name="Sit")
for point in key.data:
    point.co.z -= .25
for f,value in [(1,0),(3,1)]:
    key.value = value
    key.keyframe_insert("value", frame=f)
for frame,z in [(1,4),(2,3.5),(3,3)]:
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    assert abs(mesh_lowest_over(body,(4,-2),(.1,.2),graph)-z)<1.e-6
    assert mesh_lowest_over(body,(4,2),(.1,.2),graph) is None
print("CHECKED SEAT")
"""
        result = subprocess.run(
            [
                "blender",
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                code,
            ],
            cwd=ROOT,
            timeout=90,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("CHECKED SEAT", result.stdout)
