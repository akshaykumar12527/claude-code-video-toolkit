"""Check the inscribed radius, triangles across the band, and the recovered profile."""

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from tied_band import gather


class BandTests(unittest.TestCase):
    def setUp(self):
        arc = np.arange(8) * np.pi / 4
        ring = np.column_stack([np.cos(arc), np.sin(arc), np.zeros(8)])
        self.band = np.array([ring * 0.88 - [0, 0, 0.4], ring, ring * 0.88 + [0, 0, 0.4]])
        self.hair = np.array(
            [
                [1.1, 0.0, -0.5],
                [0.0, 0.9, 0.55],
                [0.8, 0.0, 0.5],
                [1.0, 0.0, 1.0],
                [1.0, 0.0, 2.0],
                [1.0, 0.0, 0.0],
            ]
        )
        self.tri = np.array([[0, 1, 2], [1, 3, 2], [2, 3, 4]])
        self.limit = 0.88 * np.cos(np.pi / 8) * 0.94

    def test_long_edges_and_shared_ratio(self):
        other = self.hair * [1.2, 1.2, 1.0]
        (out, detail), ratio = gather(self.band, [(self.hair, self.tri), (other, self.tri)])
        # No corner lies between the ends. One triangle spans both ends.
        self.assertAlmostEqual(ratio, self.limit / (1.1 * 1.2))
        np.testing.assert_allclose(detail[0], [self.limit, 0.0, -0.5], atol=1.0e-14)
        np.testing.assert_allclose(out[:3], self.hair[:3] * [ratio, ratio, 1.0], atol=1.0e-14)
        self.assertTrue(ratio < out[3, 0] < 1.0)
        np.testing.assert_equal(out[4:], self.hair[4:])
        np.testing.assert_equal(detail[4:], other[4:])
        np.testing.assert_equal(out[:, 2], self.hair[:, 2])
        self.assertEqual(self.hair[0, 0], 1.1)

    def test_turned_and_reversed(self):
        (out,), target = gather(self.band, [(self.hair, self.tri)])
        matrix = np.array([[0, 0, 1], [0.8, 0.6, 0], [-0.6, 0.8, 0]])
        for direction in [-1, 1]:
            for winding in [-1, 1]:

                def place(rows):
                    return rows @ matrix * 0.015 + [4, -5, 6]

                rings = place(self.band[::direction, ::winding, :])
                (actual,), ratio = gather(rings, [(place(self.hair), self.tri)])
                np.testing.assert_allclose(actual, place(out), atol=1.0e-10, rtol=0.0)
                self.assertAlmostEqual(ratio, target)

    def test_small_pieces_are_unchanged(self):
        inside = self.hair * [0.1, 0.1, 1.0]
        (out,), ratio = gather(self.band, [(inside, self.tri)])
        self.assertEqual(ratio, 1.0)
        np.testing.assert_equal(out, inside)

    def test_reject_bad_rings(self):
        backtrack = self.band[:, [0, 1, 2, 3, 4, 3, 2, 1]]
        crossed = self.band.copy()
        crossed[1] = crossed[1, ::-1]
        for band in [
            [],
            self.band[:1],
            self.band[:, :, :2],
            self.band + np.inf,
            self.band[[0, 2, 1]],
            self.band[[0, 0]],
            backtrack,
            crossed,
            self.band[:, [0, 1, 0, 1, 0, 1, 0, 1]],
        ]:
            with self.assertRaises(ValueError):
                gather(band, [(self.hair, self.tri)])

    def test_reject_missing_strands_and_bad_faces(self):
        for pieces in [
            [],
            [(self.hair, self.tri[:0])],
            [(self.hair + np.nan, self.tri)],
            [(self.hair + 3.0, self.tri)],
            [(self.hair, self.tri.astype(float))],
            [(self.hair, self.tri + 2)],
            [(self.hair, self.tri - 1)],
        ]:
            with self.assertRaises(ValueError):
                gather(self.band, pieces)
