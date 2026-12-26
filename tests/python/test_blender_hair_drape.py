"""Small shoulder scans and deterministic follow through. No Blender installation needed."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from hair_drape import Clearance, hem, spring


class DrapeTests(unittest.TestCase):
    def test_outer_ear_does_not_replace_shoulder(self):
        points = [
            [1.35, 0.2, 0.1],
            [1.53, 0.1, -0.77],
            [-1.53, 0.1, -0.36],
            [0.0, 1.61, -0.12],
            [0.098, 1.58, -0.12],
        ]
        a, z = hem(points)
        self.assertAlmostEqual(np.interp(np.pi / 2, a, z), -0.36, delta=0.14)
        self.assertAlmostEqual(z[-1], -0.12, delta=0.02)
        self.assertLess(z[0], -1.0)

    def test_front_lifts_over_high_wrap(self):
        angle = 1.05
        a, z = hem([[1.22 * np.sin(angle), -1.22 * np.cos(angle), -0.68]])
        self.assertGreater(np.interp(angle, a, z), -0.76)

    def test_first_row_clears_and_end_relaxes(self):
        profile = Clearance(
            [[[0, 1.31, -0.27], [0.23, 1.48, -1.8]], [[0, 1.64, -0.25], [1.24, 2.38, -1.8]]]
        )
        basis, margin = profile.changes()
        self.assertTrue(basis)
        end = profile.room + margin + sum(c[0] * h for c, h in basis)
        self.assertGreater(np.interp(-1.8, profile.depth, profile.room - end), 0.7)
        np.testing.assert_allclose(
            end[profile.depth > -0.52], profile.room[profile.depth > -0.52], atol=1e-11
        )

    def test_compression_never_loses_depth_at_a_measured_bin(self):
        rng = np.random.default_rng(16)
        poses = []
        for _ in range(19):
            poses.append(
                np.column_stack(
                    [rng.uniform(-1.6, 1.6, 57), rng.uniform(0.8, 2.6, 57), rng.uniform(-2.9, -0.03, 57)]
                )
            )
        profile = Clearance(poses)
        for limit in (0, 1, 3, 12):
            with self.subTest(limit=limit):
                basis, margin = profile.changes(limit=limit)
                self.assertLessEqual(len(basis), limit)
                actual = np.broadcast_to(profile.room + margin, profile.poses.shape).copy()
                for coeff, row in basis:
                    self.assertLessEqual(np.abs(coeff).max(), 1.0)
                    actual += np.outer(coeff, row)
                self.assertTrue(np.all(actual >= profile.poses - 1e-10))
                for line, pose in zip(actual, poses):
                    j = np.rint((pose[:, 2] - profile.depth[0]) / 0.04).astype(int)
                    self.assertTrue(np.all(line[j] >= pose[:, 1] - 1e-10))

    def test_stationary_turn_and_replay(self):
        points = np.zeros((70, 3))
        np.testing.assert_array_equal(spring(points, 24), points)
        points[4:, 0] = 0.23
        lag = spring(points, 24)
        self.assertLess(lag[4, 0], 0.0)
        self.assertGreater(np.max(lag[5:, 0]), 0.0)
        self.assertLess(abs(lag[-1, 0]), 0.00001)
        np.testing.assert_array_equal(lag[:, 1:], 0.0)
        np.testing.assert_array_equal(lag, spring(points, 24))
        np.testing.assert_allclose(lag, spring(points + [2.0, -0.3, 1.1], 24), atol=1e-14)
        self.assertEqual(Clearance([points]).changes()[0], [])

    def test_loop_uses_the_previous_cycle_and_ignores_the_cut_point(self):
        # The first sample is moving. Compare with the last of many ordinary passes.
        for n, fps, period, damping in ((7, 24, 0.49, 0.62), (19, 30, 0.64, 0.18), (13, 12, 0.22, 1.7)):
            t = np.arange(n) * (2 * np.pi / n)
            points = np.column_stack((np.sin(t), np.cos(t), 0.2 * np.sin(2 * t)))
            actual = spring(points, fps, period, damping, loop=True)
            control = spring(np.tile(points, (45, 1)), fps, period, damping)[-n:]
            np.testing.assert_allclose(actual, control, atol=1e-10, rtol=0)
            self.assertGreater(np.linalg.norm(actual[0]), 0.01)
            shifted = np.roll(points, 3, axis=0) + [2.4, -0.5, 1.0]
            cut = spring(shifted, fps, period, damping, loop=True)
            np.testing.assert_allclose(cut, np.roll(actual, 3, axis=0), atol=1e-12, rtol=0)

    def test_loop_checks(self):
        for n in (1, 8):
            np.testing.assert_array_equal(spring(np.full((n, 3), 2.3), 24, loop=True), np.zeros((n, 3)))
        for args in (dict(loop="yes"), dict(loop=True, damping=0), dict(loop=True, period=1e16)):
            with self.assertRaises(ValueError):
                spring([[0, 0, 0], [1, 0, 0]], 24, **args)
        # A shot without a loop can still use zero damping.
        self.assertTrue(np.isfinite(spring([[1, 0, 0], [0, 0, 0]], 24, damping=0)).all())

    def test_invalid_inputs(self):
        for bad in [[], [[1, 2]], [[0, 0, np.nan]]]:
            with self.assertRaises(ValueError):
                hem(bad)
            with self.assertRaises(ValueError):
                Clearance([bad])
            with self.assertRaises(ValueError):
                spring(bad, 24)
        with self.assertRaises(ValueError):
            Clearance([])
        with self.assertRaises(ValueError):
            spring([[1, 2, 3]], 0)
        with self.assertRaises(ValueError):
            spring([[1, 2, 3]], 24, damping=np.nan)
        profile = Clearance([[[0, 0, 0]]])
        with self.assertRaises(ValueError):
            profile.changes(limit=-1)
        with self.assertRaises(ValueError):
            profile.changes(tol=float("inf"))


if __name__ == "__main__":
    unittest.main()
