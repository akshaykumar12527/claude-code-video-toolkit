"""Optional OpenColorIO CPU checks. No editor or GPU required."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_linear import CHART, measure
from check_ocio import check, transform


try:
    import PyOpenColorIO as ocio
except ImportError:
    ocio = None


@unittest.skipUnless(
    ocio is not None and ocio.__version__ == "2.6.0",
    "Optional OpenColorIO 2.6.0",
)
class Display(unittest.TestCase):
    def test_control_and_display(self):
        patches = np.array(
            [[x] * 3 for x in (0, 0.003, 0.18, 1, 2, 4, 8)], dtype=np.float32
        )
        original = patches.copy()
        control = transform(patches, "Un-tone-mapped")
        self.assertAlmostEqual(control[1, 0], 0.003 * 12.92, delta=0.00005)
        self.assertAlmostEqual(control[2, 0], 0.461356, delta=0.00005)
        view = transform(patches)
        np.testing.assert_array_equal(original, patches)
        self.assertTrue(np.all(np.diff(view, axis=0) > 0))
        self.assertTrue(np.all(view[-1] < 1))
        np.testing.assert_allclose(view[2], 0.349188, atol=0.0001)
        np.testing.assert_allclose(view[6], 0.947917, atol=0.0001)
        with self.assertRaises(ValueError):
            transform(np.array([[np.nan, 0, 0]]))

    def test_chart_and_green_shift(self):
        rgb = np.zeros((1080, 1920, 3), dtype=np.float32)
        for i, (label, color) in enumerate(CHART.items()):
            x, y = 960 + (i % 5 - 2) * 410, 320 + 440 * (i // 5)
            patch = rgb[y - 15 : y + 16, x - 15 : x + 16]
            patch[:] = color
            if label == "ChipGreen":
                green = patch
            if label == "ChipToe":
                toe = patch
        for ev in (-1, 0, 1):
            self.assertTrue(check(rgb * 2.0**ev, ev)["passed"])
        toe[:] = 0.02195
        self.assertTrue(measure(rgb, 0)["ChipToe"]["passed"])
        report = check(rgb, 0)
        self.assertGreater(report["patches"]["ChipToe"]["display_error"], 1 / 255)
        self.assertFalse(report["passed"])
        toe[:] = CHART["ChipToe"]
        green[:] = (-0.246, 1.066, -0.066)
        report = check(rgb, 0)
        self.assertFalse(report["passed"])
        self.assertFalse(report["patches"]["ChipGreen"]["passed"])
