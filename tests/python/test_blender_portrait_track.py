"""Check the whole camera track by projecting each pose independently."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from portrait_frame import common_distance, smooth_targets, tracking_range

R = np.eye(3)
P = np.array([[2, 0, 0, 0], [0, 2, 0, 0], [0, 0, -1.02, -0.202], [0, 0, -1, 0.0]])
CLIP = (0.1, 10.1)


class TrackingTests(unittest.TestCase):
    def test_smooth_each_shot_separately(self):
        points = np.zeros((9, 3))
        points[4] = [16, -16, 8]
        result = smooth_targets(points)
        np.testing.assert_array_equal(result[:, 0], [0, 1, 2, 3, 4, 3, 2, 1, 0])
        np.testing.assert_array_equal(result[:, 1], -result[:, 0])
        np.testing.assert_array_equal(result[:, 2], result[:, 0] / 2)
        np.testing.assert_array_equal(smooth_targets([[1, 2, 3]]), [[1, 2, 3]])
        np.testing.assert_array_equal(smooth_targets([[16, 0, 0], [0, 0, 0]])[:, 0], [10, 6])

    def test_frame_by_frame_fit_can_fail_across_time(self):
        targets = np.zeros((2, 3))
        clouds = [[[0, 0, -8]], [[1.5, 0, 0]]]
        for points, target in zip(clouds, targets):
            common_distance(points, target, [R], P, clip=CLIP, margin=0)
        with self.assertRaisesRegex(ValueError, "whole camera track"):
            tracking_range(clouds, targets, R, P, clip=CLIP, margin=0)

    def test_distances_for_moving_targets_and_changing_vertex_counts(self):
        rng = np.random.default_rng(42)
        targets = smooth_targets(rng.normal(size=(11, 3)))
        rotation = np.array([[0, -1, 0], [0.6, 0, -0.8], [0.8, 0, 0.6]])
        projection = P.copy()
        projection[0, 2], projection[1, 1] = -0.14, 3
        clouds = [t + rng.uniform(-0.7, 0.7, size=(i, 3)) for i, t in enumerate(targets, 1)]
        near, far = tracking_range(
            iter(clouds), iter(targets), rotation, projection, clip=CLIP, margin=0.08
        )
        self.assertLess(near, far)

        def project(distance):
            result = []
            for t, points in zip(targets, clouds):
                pose = np.eye(4)
                pose[:3, :3] = rotation
                pose[:3, 3] = t + distance * rotation[:, 2]
                coords = np.vstack([points, t])
                projected = projection @ np.linalg.inv(pose) @ np.c_[coords, np.ones(len(coords))].T
                result.append(projected[:3] / projected[3])
            x, y, z = np.hstack(result)
            return 0.5 - 0.5 * np.max(np.abs([x, y])), np.max(z)

        self.assertAlmostEqual(project(near)[0], 0.08)
        self.assertLess(project(near - 0.001)[0], 0.08)
        self.assertAlmostEqual(project(far)[1], 1)
        self.assertGreater(project(far + 0.001)[1], 1)

    def test_keep_target_and_near_plane(self):
        bounds = tracking_range([[[0, 0, 1.5]]], [[0, 0, 0]], R, P, clip=CLIP)
        self.assertEqual(bounds, (1.6, 10.1))

    def test_missing_data_or_invalid_view(self):
        for invalid in ([], [1, 2, 3], [[0, 0]], [[0, 0, np.nan]]):
            with self.assertRaises(ValueError):
                smooth_targets(invalid)
        t = [0, 0, 0]
        for clouds, targets in [([], []), ([[t]], []), ([], [t]), ([[]], [t]), ([[t]], [t, t])]:
            with self.assertRaises(ValueError):
                tracking_range(clouds, targets, R, P, clip=CLIP)
        with self.assertRaises(ValueError):
            tracking_range([[t]], [t], R * 2, P, clip=CLIP)


if __name__ == "__main__":
    unittest.main()
