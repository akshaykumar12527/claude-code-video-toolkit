"""Use independent projections to check the common distance for several portraits."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from portrait_frame import (
    camera_points,
    common_distance,
    frame_bounds,
    orbit_distance,
    wave_shapes,
    wave_weights,
)

FRONT = np.eye(3)
SIDE = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
P = np.array([[2, 0, 0, 0], [0, 2, 0, 0], [0, 0, -1.02, -0.202], [0, 0, -1, 0.0]])
CLIP = (0.1, 10.1)


def borders(points, centre, rotations, projection, distance):
    """Project using a different full 4 by 4 transform for each view."""
    margins = []
    for r in rotations:
        pose = np.eye(4)
        pose[:3, :3] = r
        pose[:3, 3] = centre + distance * r[:, 2]
        clip = projection @ np.linalg.inv(pose) @ np.column_stack((points, np.ones(len(points)))).T
        assert np.all(clip[3] > 0) and np.all(abs(clip[2]) <= clip[3])
        margins.append(0.5 - np.max(abs(clip[:2] / clip[3])) * 0.5)
    return margins


class MovingArtwork(unittest.TestCase):
    def test_wave_reprojects_at_any_phase(self):
        rng = np.random.default_rng(59)
        size = (91, 3)
        centre = rng.uniform((-0.1, 0, 0.9), (0.85, 1.15, 9.0), size)
        sine, cosine = rng.uniform(-0.2, 0.2, (2, *size))
        # Include a stationary point, constant depth and fixed image coordinates.
        sine[0] = cosine[0] = 0
        sine[1, 2] = cosine[1, 2] = 0
        sine[2, :2] = cosine[2, :2] = 0
        p = P.copy()
        p[:2, :3] = [[1.7, 0.1, -0.18], [0.2, 2.4, 0.12]]
        base, delta = wave_shapes(centre, sine, cosine, p, clip=CLIP)
        self.assertEqual(delta.shape, (4, *size))
        np.testing.assert_array_equal(wave_weights(0), np.zeros(4))
        np.testing.assert_array_equal(delta[:, 0], 0)
        np.testing.assert_array_equal(delta[2:, 1:3], 0)
        for t in (0, np.pi, -np.pi / 2, *rng.uniform(-20, 20, 50)):
            weights = wave_weights(t)
            self.assertTrue(np.all((-2 <= weights) & (weights <= 1)))
            xyz = base + np.einsum("i,ijk->jk", weights, delta)
            # Check x, y and depth with an independent homogeneous projection.
            xyzw = np.column_stack((xyz, np.ones(len(xyz)))) @ p.T
            uv = 0.5 + 0.5 * xyzw[:, :2] / xyzw[:, 3:]
            desired = centre + sine * np.sin(t) + cosine * np.cos(t)
            np.testing.assert_allclose(np.column_stack((uv, xyzw[:, 3])), desired, rtol=0, atol=1e-13)

    def test_wave_needs_all_phases_in_front_of_camera(self):
        centre, still = [[0.5, 0.5, 1]], [[0, 0, 0]]
        for x in (0.7, 7):
            # Each displacement alone fits. At diagonal phases the combined excursion clips.
            d = [[0, 0, x]]
            with self.assertRaises(ValueError):
                wave_shapes(centre if x < 1 else [[0.5, 0.5, 8]], d, d, P, clip=(0.1, 16))
        for bad in ([], [0, 0, 1], [[0, 0]], [[0, np.nan, 0]], [*still, *still]):
            with self.assertRaises(ValueError):
                wave_shapes(centre, bad, still, P, clip=CLIP)
        for phase in (True, "5", np.inf, np.nan, 10**400, [0]):
            with self.assertRaises(ValueError):
                wave_weights(phase)


class Artwork(unittest.TestCase):
    def test_positions_across_depths_with_shift_and_aspect(self):
        uv = np.array([[0, 0], [1, 1], [1.1, 0.6], [0.2, -0.07], [0.18, 0.73]])
        depth = np.array([0.2, 1.3, 5, 6, 9.2])
        for sx, sy, dx, dy in ((1.8, 2.8, 0, 0), (3.4, 1.2, 0.16, -0.21), (2, 2, 1.4, 0)):
            p = P.copy()
            p[0, 0], p[1, 1], p[0, 2], p[1, 2] = sx, sy, dx, dy
            xyz = camera_points(uv, depth, p, clip=CLIP)
            np.testing.assert_array_equal(xyz[:, 2], -depth)
            pose = np.eye(4)
            pose[:3, :3], pose[:3, 3] = SIDE, (7, -3, 5)
            world = pose @ np.column_stack((xyz, np.ones(len(xyz)))).T
            projected = p @ np.linalg.inv(pose) @ world
            recovered = 0.5 * (1 + projected[:2] / projected[3]).T
            np.testing.assert_allclose(recovered, uv, atol=1e-12)
            np.testing.assert_allclose(frame_bounds(xyz, p, clip=CLIP), (0, -0.07, 1.1, 1), atol=1e-12)

    def test_depth_along_axis_and_frame_origin(self):
        points = camera_points([[0, 0], [0.5, 0.5], [1, 1]], 4, P, clip=CLIP)
        np.testing.assert_array_equal(points, [[-2, -2, -4], [0, 0, -4], [2, 2, -4]])
        self.assertEqual(frame_bounds([[1, 2, -2]], P, clip=CLIP), (1.0, 1.5, 1.0, 1.5))
        self.assertEqual(frame_bounds([[0, 0, -0.1], [0, 0, -10.1]], P, clip=CLIP), (0.5,) * 4)

    def test_reject_invalid_anchors_and_clipped_vertices(self):
        for uv in ([], [0.5, 0.5], [[1]], [[0, 1, 2]], [[np.inf, 1]]):
            with self.assertRaises(ValueError):
                camera_points(uv, 1, P, clip=CLIP)
        for depth in (0, -2, np.nan, 0.04, 10.2, [1, 2], [[1]]):
            with self.assertRaises(ValueError):
                camera_points([[0.5, 0.5]], depth, P, clip=CLIP)
        for points in ([], [0, 0, -1], [[0, 1]], [[1, np.inf, -1]], [[0, 0, -1], [0, 0, -11]], [[1, 1, 2]]):
            with self.assertRaises(ValueError):
                frame_bounds(points, P, clip=CLIP)
        singular = P.copy()
        singular[0, :2] = singular[1, :2] = (2, 2)
        with self.assertRaises(ValueError):
            camera_points([[0.4, 0.5]], 1, singular, clip=CLIP)
        for p, clip in ((np.eye(4), CLIP), (P, (0, 1)), (P, (1, np.inf))):
            with self.assertRaises(ValueError):
                camera_points([[0.4, 0.5]], 1, p, clip=clip)
            with self.assertRaises(ValueError):
                frame_bounds([[0, 0, -1]], p, clip=clip)


class FrameTests(unittest.TestCase):
    def test_depth_and_another_view_can_set_distance(self):
        points = np.array([[0.4, 0, 0.6], [0, 0.25, 0], [0, 0, -1.2]])
        centre = np.zeros(3)
        distance = common_distance(points, centre, [FRONT], P, clip=CLIP, margin=0.1)
        self.assertAlmostEqual(distance, 1.6)
        both = common_distance(points, centre, [FRONT, SIDE], P, clip=CLIP, margin=0.1)
        self.assertAlmostEqual(both, 3.0)
        first, second = borders(points, centre, [FRONT, SIDE], P, both)
        self.assertGreater(first, 0.1)
        self.assertAlmostEqual(second, 0.1)

    def test_shifted_lens_landscape_portrait_and_off_axis_rotations(self):
        rng = np.random.default_rng(128)
        centre = np.array([3, -1.2, 1.8])
        rotations = [np.linalg.qr(rng.normal(size=(3, 3)))[0] for _ in range(5)]
        points = centre + rng.uniform(-0.7, 0.7, size=(100, 3))
        for x, y in ((1.85, 3.2), (3.2, 1.85)):
            for offset in ((-0.18, 0.07), (0.24, -0.2), (0, 0)):
                lens = P.copy()
                lens[0, 0], lens[1, 1] = x, y
                lens[:2, 2] = offset
                distance = common_distance(points, centre, rotations, lens, clip=CLIP)
                self.assertAlmostEqual(min(borders(points, centre, rotations, lens, distance)), 0.045)
                self.assertLess(min(borders(points, centre, rotations, lens, distance - 1e-4)), 0.045)

    def test_near_and_far_planes(self):
        self.assertAlmostEqual(common_distance([[0, 0, 2]], [0, 0, 0], [FRONT], P, clip=CLIP), 2.1)
        with self.assertRaisesRegex(ValueError, "clipping range"):
            common_distance([[0, 0, 2], [0, 0, -9]], [0, 0, 0], [FRONT], P, clip=CLIP)

    def test_intermediate_orbit_view_can_be_tighter_than_both_ends(self):
        points = np.array([[1.0, 0, 0]])
        centre = np.zeros(3)
        ends = common_distance(points, centre, [FRONT, SIDE], P, clip=CLIP, margin=0)
        free = orbit_distance(points, centre, P, clip=CLIP, margin=0)
        self.assertAlmostEqual(ends, 2)
        self.assertAlmostEqual(free, np.sqrt(5))
        # The limiting ray is at a tangent to the sphere. Rotate until the
        # point has local coordinates (2, 0, 1) / sqrt(5).
        c, s = np.array([2, 1]) / np.sqrt(5)
        between = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        self.assertLess(borders(points, centre, [between], P, ends)[0], 0)
        self.assertAlmostEqual(borders(points, centre, [between], P, free)[0], 0)

    def test_orbit_follows_the_selected_part_and_shifted_lens(self):
        target = np.array([3.5, 2.7, -1.2])
        points = target + np.array([[0, -0.5, 0.3], [0, 0, 0.9], [0.07, 0.02, 0.01]])
        projection = P.copy()
        projection[0, 0] = 3.2
        projection[0, 2] = 0.15
        projection[1, 2] = -0.1
        distance = orbit_distance(points, target, projection, clip=CLIP, margin=0.05)
        # A horizontal shift narrows the left side to 0.75 of a half-width.
        self.assertAlmostEqual(distance, 0.9 * np.hypot(1, 3.2 / 0.75))
        rng = np.random.default_rng(16)
        poses = [np.linalg.qr(rng.normal(size=(3, 3)))[0] for _ in range(120)]
        self.assertGreaterEqual(min(borders(points, target, poses, projection, distance)), 0.05)
        tiny = orbit_distance(points[-1:], target, projection, clip=CLIP)
        self.assertLess(tiny, 0.4)

    def test_orbit_needs_clearance_on_both_sides_of_target(self):
        centre = [0, 0, 0]
        self.assertAlmostEqual(orbit_distance([centre], centre, P, clip=CLIP), 0.1)
        self.assertAlmostEqual(orbit_distance([[0.01, 0, 0]], centre, P, clip=CLIP), 0.11)
        with self.assertRaisesRegex(ValueError, "clipping range"):
            orbit_distance([[0, 0, 4]], centre, P, clip=CLIP)

    def test_require_valid_geometry_and_an_interior_target(self):
        settings = dict(points=[[1, 1, 0]], centre=[0, 0, 0], rotations=[FRONT], projection=P, clip=CLIP)
        shifted = P.copy()
        shifted[0, 2] = -0.92
        for key, invalid in {
            "points": [[], [[0, 0]], [[0, 0, np.inf]]],
            "centre": [[1, 2], [1, np.nan, 3]],
            "rotations": [[], FRONT, [-FRONT], [2 * SIDE]],
            "projection": [np.eye(4), np.eye(3), shifted],
            "margin": [-0.01, 0.5, False, np.nan],
            "clip": [(0, 1), (10, 5), (1, np.inf)],
        }.items():
            for value in invalid:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    common_distance(**(settings | {key: value}))


if __name__ == "__main__":
    unittest.main()
