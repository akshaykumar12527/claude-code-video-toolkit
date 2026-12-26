import importlib.util
from pathlib import Path
import unittest

import numpy as np

SOURCE = Path(__file__).resolve().parents[2] / "lib/blender/skin_cloth.py"
spec = importlib.util.spec_from_file_location("skin_cloth", SOURCE)
cloth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloth)

COLS, ROWS = 22, 16


def sheet(frames=24, wave=0.03):
    """A hanging sheet that swings, turns and ripples."""
    x, z = np.meshgrid(np.linspace(0, 1, COLS), np.linspace(1, 0, ROWS), indexing="ij")
    out = []
    for t in np.linspace(0, 1, frames):
        y = wave * np.sin(6 * x + 5 * t) * (1 - z) + 0.3 * t * (1 - z)
        a = 0.8 * t
        out.append(np.stack([x * np.cos(a) - y * np.sin(a) + t, x * np.sin(a) + y * np.cos(a), z], -1))
    return np.array(out).reshape(frames, -1, 3)


class SkinClothTest(unittest.TestCase):
    def test_a_stiff_sheet_is_carried_exactly(self):
        x, z = np.meshgrid(np.linspace(0, 1, COLS), np.linspace(1, 0, ROWS), indexing="ij")
        flat = np.stack([x, 0.2 * x * z, z], -1).reshape(-1, 3)
        points = []
        for a in np.linspace(0, 2, 10):
            turn = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
            points.append(flat @ turn.T + [a, 0, a / 2])
        self.assertLess(cloth.fit(points, COLS, ROWS, 5, 4)["error_mm"]["worst"], 0.01)

    def test_more_bones_follow_a_rippling_sheet_more_closely(self):
        points = sheet()
        few = cloth.fit(points, COLS, ROWS, 4, 3)["error_mm"]
        many = cloth.fit(points, COLS, ROWS, 11, 8)["error_mm"]
        self.assertLess(many["mean"], few["mean"] / 2)
        self.assertLess(many["worst"], 5)

    def test_weights_suit_an_engine_and_the_error_is_honest(self):
        points = sheet()
        got = cloth.fit(points, COLS, ROWS, 7, 5)
        w = got["weights"]
        self.assertTrue((w >= 0).all())
        np.testing.assert_allclose(w.sum(1), 1)
        self.assertLessEqual((w > 0).sum(1).max(), cloth.KEEP)
        plain = np.einsum("nb,fbij,nj->fni", w, got["turn"], got["rest"]) + np.einsum("nb,fbi->fni", w, got["move"])
        off = np.linalg.norm(plain - points, axis=2) * 1000
        self.assertAlmostEqual(off.mean(), got["error_mm"]["mean"], places=6)
        np.testing.assert_allclose(np.linalg.det(got["turn"]), 1)

    def test_a_short_clip_is_fitted_on_more_than_its_rest_frame(self):
        self.assertLess(cloth.fit(sheet(3), COLS, ROWS, 7, 5, rest_frame=0)["error_mm"]["mean"], 0.5)

    def test_wrong_shapes_are_refused(self):
        with self.assertRaises(ValueError):
            cloth.fit(sheet(3), COLS, ROWS, 4, 3, passes=0)
        with self.assertRaises(ValueError):
            cloth.fit(np.zeros((3, 10, 3)), COLS, ROWS, 4, 3)
        with self.assertRaises(ValueError):
            cloth.fit(sheet(3), COLS, ROWS, COLS + 1, 3)


if __name__ == "__main__":
    unittest.main()
