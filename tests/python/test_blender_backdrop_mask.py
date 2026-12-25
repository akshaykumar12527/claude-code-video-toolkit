"""A backdrop probe can sit between an actor's shoulder and their face."""

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from backdrop_mask import uncovered


class BackdropTests(unittest.TestCase):
    def test_inset_near_the_neck(self):
        points = [[0.56, 0.6], [0.35, 0.64], [0.54, 0.34], [0.48, 0.46]]
        # Two boxes meet in an L. The first point is inside the convex hull.
        xy = [[0.2, 0.2], [0.8, 0.2], [0.8, 0.45], [0.2, 0.45], [0.45, 0.45], [0.45, 0.85], [0.2, 0.85]]
        tri = [[0, 1, 2], [0, 3, 2], [3, 4, 5], [3, 5, 6]]
        mask = uncovered(points, [(xy, tri)], margin=0.02)
        np.testing.assert_array_equal(mask, [True, False, False, False])
        second = ([[0.53, 0.56], [0.53, 0.66], [0.61, 0.6]], [[0, 1, 2]])
        self.assertFalse(uncovered(points, iter([(xy, tri), second]), margin=0.02).any())

    def test_closed_bounds_and_repeated_corners(self):
        xy = [[0.25, 0.25], [0.5, 0.5], [0.25, 0.5]]
        tri = np.tile([[0, 2, 1]], (65537, 1)).astype(np.uint32)
        pts = [[0.5, 0.5], [0.25, 0.25], [0.625, 0.4], [0.125, 0.4], [0.64, 0.4], [0.5, 0.64]]
        np.testing.assert_array_equal(uncovered(pts, [(xy, tri)], margin=0.125), [False] * 4 + [True, True])

    def test_offscreen_and_no_faces(self):
        probes = [[0.5, 0.5], [0.125, 0.5], [0.875, 0.5], [1e100, 0.6], [0.75, -10.0]]
        empty = (np.empty((0, 2)), np.empty((0, 3), dtype=np.int64))
        outer = ([[-1e180, 0.5], [-2.0, 2.0], [-1.0, -2.0]], [[0, 1, 2]])
        np.testing.assert_array_equal(uncovered(probes, [empty, outer], margin=0.125), [True] + [False] * 4)
        self.assertEqual(uncovered(np.empty((0, 2)), [], margin=0).shape, (0,))
        crossing = ([[-1e180, 0.5], [1e180, 0.2], [1.0, 0.6]], [[0, 1, 2]])
        self.assertFalse(uncovered(probes, [crossing], margin=0.125).any())

    def test_clear_implies_no_box_overlap(self):
        rng = np.random.default_rng(42)
        xy = rng.uniform(-0.3, 1.3, (500, 1, 2)) + rng.normal(0, 0.01, (500, 3, 2))
        q = rng.random((4096, 2))
        margin = 0.017
        mask = uncovered(q, [(xy.reshape(-1, 2), np.arange(1500).reshape(-1, 3))], margin=margin)
        self.assertGreater(mask.sum(), 500)
        self.assertLess(mask.sum(), 3000)
        for tri in xy:
            lower = tri.min(axis=0) - margin
            upper = tri.max(axis=0) + margin
            hits = ((q[mask] >= lower) & (q[mask] <= upper)).all(axis=1)
            self.assertFalse(hits.any())

    def test_follow_one_patch_through_a_gap(self):
        import json
        import tempfile
        from unittest.mock import patch

        with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
            import blender_render as render

        # A tracked patch on a flat wall stays within the figure's outline.
        # The arm covers it in one frame, invalidating three triples.
        masks, probes, frames = [], [], []
        flashes = [1, 4, 7, 13, 16, 19, 22]
        for i in range(24):
            x = 0.55 + 0.002 * i
            points = np.array([[x, 0.60]])
            meshes = [
                ([[0.2, 0.2], [0.8, 0.2], [0.8, 0.4], [0.2, 0.4]], [[0, 1, 2], [0, 2, 3]]),
                ([[0.2, 0.4], [0.4, 0.4], [0.4, 0.85], [0.2, 0.85]], [[0, 1, 2], [0, 2, 3]]),
            ]
            if i == 10:
                meshes.append(([[0.4, 0.43], [0.73, 0.60], [0.4, 0.78]], [[0, 1, 2]]))
            probes.append(points)
            masks.append(uncovered(points, meshes, margin=0.07))
            picture = np.full((100, 100), 80.0, np.float32)
            if i in flashes or i == 10:
                col = int(x * 100)
                picture[55:65, col - 5 : col + 5] = 255
            frames.append(picture)

        rows = []
        for i in range(1, 23):
            for k in np.flatnonzero(masks[i - 1] & masks[i] & masks[i + 1]):
                rows.append([i, 0, *probes[i][k], *probes[i - 1][k], *probes[i + 1][k]])
        tracks = {"objects": ["wall"], "shots": {"test": {"frames": [0, 23], "points": rows}}}
        self.assertEqual([r[0] for r in rows], [i for i in range(1, 23) if i not in (9, 10, 11)])
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(render, "gray_frames", return_value=iter(frames)),
        ):
            clip = Path(folder) / "test.mkv"
            clip.touch()
            (clip.parent / "still_points.json").write_text(json.dumps(tracks))
            result = render.flicker(clip.parent, {"test": (clip, 0)}, (100, 100))
        self.assertEqual(result[0]["frames"], flashes)
        self.assertTrue(result[0]["fails"])

    def test_reject_invalid_geometry_or_margin(self):
        pts = [[0.1, 0.1]]
        for coords in ([[np.nan, 0.5]], [[True, False]], [[0.05, np.inf]], [[0.1]], [], [["0", "1"]]):
            with self.assertRaises(ValueError):
                uncovered(coords, [], margin=0.0)
            with self.assertRaises(ValueError):
                uncovered(pts, [(coords, [[0, 0, 0]])], margin=0.0)
        for faces in (
            [[0, 0, -1]],
            [[0, 1, 0]],
            [[0, 0]],
            [0, 0, 0],
            [[0.0, 0.0, 0.0]],
            [[False, False, True]],
            np.array([[0, 0, 2**64 - 1]], dtype=np.uint64),
        ):
            with self.assertRaises(ValueError):
                uncovered(pts, [(pts, faces)], margin=0.0)
        for margin in (-0.1, True, 0.5, float("inf"), float("nan"), "0.1"):
            with self.assertRaises(ValueError):
                uncovered(pts, [], margin=margin)


if __name__ == "__main__":
    unittest.main()
