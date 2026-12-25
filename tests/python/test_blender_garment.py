"""Small synthetic meshes, no Blender installation needed."""
import unittest

import numpy as np

from lib.blender.garment import panel_triangles, wrap_sections


class SectionTests(unittest.TestCase):
    def setUp(self):
        # The middle row protrudes between the two requested cuts.
        self.points = np.array([(x * width, y, z) for z, width in [(1, 1), (.5, 2), (0, 1)]
                                for x, y in [(1, -1), (1, 1), (-1, 1), (-1, -1)]], float)
        self.faces = panel_triangles(3, 4)

    def test_mid_band_fold_and_translation(self):
        def fit(p):
            return wrap_sections(p, self.faces, [.9, .1], gap=.01)
        rings = fit(self.points)
        self.assertEqual(rings.shape, (2, 96, 3))
        np.testing.assert_allclose(rings[:, 24, 0], 2.01)
        np.testing.assert_allclose(rings[:, 0, 1], -1.01)
        delta = [3., -2., 0.]
        np.testing.assert_allclose(fit(self.points + delta), rings + delta, atol=1e-10)

    def test_two_legs_share_one_outline(self):
        p = np.vstack((self.points, self.points + [6, 0, 0]))
        f = np.vstack((self.faces, self.faces + len(self.points)))
        rings = wrap_sections(p, f[:, ::-1], [1, .5, 0])
        self.assertTrue((rings[:, 24, 0] > 8).all())
        self.assertTrue((rings[:, 72, 0] < -2).all())

    def test_open_panel_crosses_front_with_outward_normals(self):
        rings = wrap_sections(self.points, self.faces, [.9, .1], sides=24)
        f = panel_triangles(2, 24, start=-2, count=4)
        self.assertEqual(f.shape, (8, 3))
        self.assertEqual(set(f.ravel() % 24), {22, 23, 0, 1, 2})
        a, b, c = rings.reshape(-1, 3)[f].transpose(1, 0, 2)
        self.assertTrue((np.cross(b - a, c - a)[:, 1] < 0).all())

    def test_reject_bad_inputs(self):
        for levels in ([1, 1], [0, 1], [2, .5], [1], [1, np.nan]):
            with self.assertRaises(ValueError):
                wrap_sections(self.points, self.faces, levels)
        with self.assertRaises(ValueError):
            wrap_sections(self.points, -self.faces, [.9, .1])
        with self.assertRaises(ValueError):
            panel_triangles(2, 12, count=13)
