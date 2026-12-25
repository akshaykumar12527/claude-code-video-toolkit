"""One set of distances even when the takes come from separate Blender sessions."""

import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from portrait_frame import common_distance, comparison_range

FRONT = np.eye(3)
SIDE = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
P = np.array([[2, 0, 0, 0], [0, 2, 0, 0], [0, 0, -1.02, -0.202], [0, 0, -1, 0.0]])
CLIP = (0.1, 10.1)
ZERO = np.zeros(3)


class ComparisonTests(unittest.TestCase):
    def test_round_once_for_both_sides_of_a_split(self):
        parts = [([[x / 2, 0, 0]], [FRONT]) for x in (6.999936, 7.00463)]
        a, b = [common_distance(v, ZERO, r, P, clip=CLIP, margin=0) for v, r in parts]
        self.assertNotEqual(math.ceil(10 * a), math.ceil(10 * b))
        low, high = comparison_range(iter(parts), ZERO, P, clip=CLIP, margin=0)
        self.assertEqual(low, b)
        self.assertEqual(math.ceil(10 * low) / 10, 7.1)
        self.assertGreater(high, 7.1)

    def test_only_the_requested_views_have_to_fit_each_pose(self):
        parts = [([[0, 0, -1]], [FRONT, SIDE]), ([[0, -0.5, -4], [0, -0.5, 1]], [FRONT])]
        lo, hi = comparison_range(parts, ZERO, P, clip=CLIP, margin=0)
        self.assertAlmostEqual(lo, 2)
        self.assertAlmostEqual(hi, 6.1)
        # The second pose cannot fit both views. The side camera only appears in the first.
        with self.assertRaises(ValueError):
            common_distance(np.vstack([v for v, _ in parts]), ZERO, [FRONT, SIDE], P, clip=CLIP, margin=0)

    def test_keep_the_earlier_far_limit(self):
        parts = [([[0, 0, -8]], [FRONT]), ([[1.5, 0, 0]], [FRONT])]
        for samples in (parts, reversed(parts)):
            with self.assertRaisesRegex(ValueError, "whole comparison"):
                comparison_range(samples, ZERO, P, clip=CLIP, margin=0)

    def test_rounding_can_cross_the_far_plane(self):
        points = [[0, 0, -7.04], [1.51, 0, 0]]
        lo, hi = comparison_range([(points, [FRONT])], ZERO, P, clip=CLIP, margin=0)
        self.assertLess(lo, hi)
        self.assertGreater(math.ceil(10 * lo) / 10, hi)

    def test_one_buffer_can_be_reused(self):
        def generate():
            a = np.zeros((2, 3))
            a[1, 1] = -3.2
            yield a, [FRONT]
            a[1] = np.array([0, 0, -3])
            yield a, [SIDE, FRONT]

        self.assertEqual(comparison_range(generate(), ZERO, P, clip=CLIP, margin=0), (6.4, 7.1))

    def test_reproject_partial_view_sets_at_both_ends(self):
        target = np.array([3, -5, 1])
        rng = np.random.default_rng(42)
        samples = [
            (target + rng.uniform(-0.9, 0.9, size=(i, 3)), [FRONT, SIDE] if i == 1 else [SIDE])
            for i in range(1, 7)
        ]
        shifted = P.copy()
        shifted[0, 2] = 0.25
        lo, hi = comparison_range(samples, target, shifted, clip=CLIP, margin=0.07)

        def project(distance):
            values = []
            for points, views in samples:
                for r in views:
                    world = np.eye(4)
                    world[:3, :3] = r
                    world[:3, 3] = target + r[:, 2] * distance
                    coords = np.vstack([points, target])
                    clip = shifted @ np.linalg.inv(world) @ np.c_[coords, np.ones(len(coords))].T
                    values.append(clip[:3] / clip[3])
            x, y, z = np.hstack(values)
            return 0.5 - 0.5 * np.max(np.abs([x, y])), np.max(z)

        self.assertAlmostEqual(project(lo)[0], 0.07)
        self.assertLess(project(lo - 0.001)[0], 0.07)
        self.assertAlmostEqual(project(hi)[1], 1)
        self.assertGreater(project(hi + 0.001)[1], 1)

    def test_invalid_inputs(self):
        for poses in [[], [([], [FRONT])], [([ZERO], [])], [([ZERO], [2 * SIDE])]]:
            with self.assertRaises(ValueError):
                comparison_range(poses, ZERO, P, clip=CLIP)


if __name__ == "__main__":
    unittest.main()
