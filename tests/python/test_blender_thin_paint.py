"""Find a thin painted line without colouring in the gap."""

import unittest
import numpy as np
from lib.blender.facepaint import link_thin_paint


class ThinPaintTests(unittest.TestCase):
    def test_short_gaps_and_original_colours(self):
        for gap in (1, 2):
            ink = np.zeros((15, 31), bool)
            ink[6:8, 4:27] = True
            ink[6:8, 15 : 15 + gap] = False
            original = ink.copy()
            rgb = np.where(ink, 0.15, 0.85)
            linked = link_thin_paint(ink)
            self.assertTrue(linked[6:8, 4:27].all())
            self.assertEqual(linked.sum(), 4 * 25)
            self.assertAlmostEqual(rgb[linked & ink].mean(), 0.15)
            self.assertGreater(rgb[linked].mean(), 0.15)
            np.testing.assert_array_equal(ink, original)
            np.testing.assert_array_equal(link_thin_paint(ink.T), linked.T)

    def test_expand_stepped_single_pixel_smile(self):
        for gap in (1, 2):
            ink = np.zeros((9, 12), bool)
            ink[4, 1:5] = True
            ink[5, 5 + gap : 11] = True
            linked = link_thin_paint(ink)
            self.assertTrue(linked[4:6, 1:11].all())
            self.assertEqual((linked & ink).sum(), 10 - gap)
            np.testing.assert_array_equal(link_thin_paint(ink.T), linked.T)
            np.testing.assert_array_equal(link_thin_paint(ink[::-1]), linked[::-1])

    def test_wide_gaps_edges_and_blank(self):
        for shape in ((1, 9), (3, 11), (0, 0), (12, 12)):
            ink = np.zeros(shape, bool)
            if ink.size:
                ink[0, :3] = True
                ink[0, -3:] = True
            linked = link_thin_paint(ink)
            self.assertFalse(linked[:, 4:-4].any())
            np.testing.assert_array_equal(linked & ink, ink)
        with self.assertRaises(ValueError):
            link_thin_paint([0, 1])
        with self.assertRaises(ValueError):
            link_thin_paint([[0, 1]])

    def test_no_wraparound_at_a_corner(self):
        ink = np.zeros((4, 7), bool)
        ink[0, 0] = ink[-1, -1] = True
        linked = link_thin_paint(ink)
        self.assertFalse(linked[-1, 0] or linked[0, -1])
        self.assertEqual(linked.sum(), 8)
