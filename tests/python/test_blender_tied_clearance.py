"""Measure and smooth the room a braid or ponytail needs in a moving shot."""

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from tied_clearance import Tail, bend_weight, envelope


class TieTests(unittest.TestCase):
    def setUp(self):
        self.tri = np.array([[0, 1, 2]])
        self.points = np.array([[-0.06, 1.10, -1.56], [0.06, 1.16, -1.55], [0, 1.14, -1.50]])
        self.tail = Tail(self.points, self.tri, [0.2, 0.22, 0.21])

    def test_ties_and_middle(self):
        z = np.array([1.0, 0.58, 0.0, -0.45, -1.33, -1.8, -2.36])
        w = bend_weight(z)
        np.testing.assert_equal(w[:2], [0, 0])
        np.testing.assert_equal(w[-3:], [1, 1, 1])
        self.assertTrue(np.all(np.diff(w) >= 0))
        self.assertTrue(0 < w[2] < w[3] < 1)

    def test_crossing_triangle_with_no_vertex_in_the_slice(self):
        body = np.array([[-2.0, 1.30, -2.2], [2.0, 1.30, -2.2], [0.0, 1.30, -0.2]])
        self.assertAlmostEqual(self.tail.required(body, self.tri, 0.0), 0.235)
        self.assertEqual(self.tail.required(body - [0, 1, 0], self.tri, 0.0), 0.0)
        self.assertEqual(self.tail.required(body + [0, 0, 2], self.tri, 0.0), 0.0)
        self.assertAlmostEqual(self.tail.required(body, self.tri, 0.0, gap=0), 0.2)

    def test_swing_both_ways(self):
        for direction in [-1, 1]:
            body = self.points + [direction * 0.21, 0.02, 0]
            self.assertEqual(self.tail.required(body, self.tri, -direction), 0.0)
            self.assertEqual(self.tail.required(body, self.tri, 0.0), 0.0)
            self.assertAlmostEqual(self.tail.required(body, self.tri, direction), 0.115)

    def test_only_the_lower_length_can_move_as_a_unit(self):
        upper = self.points + [0, 0, 1.18]
        tail = Tail(upper, self.tri, np.zeros(3))
        body = upper + [0, 0.02, 0]
        amount = tail.required(body, self.tri, 0.0)
        self.assertGreater(amount, 0.115)
        self.assertAlmostEqual(bend_weight(upper[:, 2]).min() * amount, 0.115)

    def test_bend_never_falls_short_including_first_and_last(self):
        x = [0.8, 0, 0, 0, 0.4, 0, 0, 0, 0, 0.6]
        for radius in (0, 1, 4, 10):
            for data in (x, [0.1], [0.0, 0.0]):
                curve = envelope(data, radius)
                self.assertEqual(curve.shape, (len(data),))
                self.assertTrue((curve >= data).all())
                self.assertLessEqual(curve.max(), max(data) + 1.0e-10)
        self.assertTrue(0 < envelope(x)[1] < x[0])
        np.testing.assert_allclose(envelope(x)[::-1], envelope(x[::-1]))

    def test_invalid_inputs(self):
        for values in ([], [1.0, -0.01], [np.nan], [[1.0, 2.0]]):
            with self.assertRaises(ValueError):
                envelope(values)
        for radius in (True, -1, 1.5):
            with self.assertRaises(ValueError):
                envelope([1.0], radius)
        for tri in (self.tri + 1, self.tri - 1, self.tri.astype(float), self.tri[:0]):
            with self.assertRaises(ValueError):
                Tail(self.points, tri, [0, 0, 0])
        for gap in (np.nan, -0.2):
            with self.assertRaises(ValueError):
                self.tail.required(self.points, self.tri, 1.0, gap)
        with self.assertRaises(ValueError):
            Tail(self.points + [0, 0, 2], self.tri, [0, 0, 0])
        with self.assertRaises(ValueError):
            Tail(self.points, self.tri, [0, 0, np.inf])
        with self.assertRaises(ValueError):
            self.tail.required(self.points, self.tri, np.nan)
