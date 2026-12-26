"""Offline controls for the isolated smile comparison."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_smile import FIXED, source_lock, curvature, check_picture, check_crossings
from listening import beats


class Smile(unittest.TestCase):
    def test_measured_separation(self):
        check_crossings([107.5, 125.5])
        for pair in ([106, 126], [108, 124], [107, 125.5], [109, 127]):
            with self.assertRaisesRegex(ValueError, "crossings"):
                check_crossings(pair)

    def test_only_smile_delayed(self):
        for frame in range(150):
            original = beats(frame, False)
            self.assertEqual(original, beats(frame, False, smile_only=True))
            delayed = beats(frame, True, smile_only=True)
            original["smile"] = beats(max(0, frame - 18), False)["smile"]
            self.assertEqual(original, delayed)
        self.assertEqual(beats(116, False)["smile"], 1)
        self.assertEqual(beats(116, True, smile_only=True)["smile"], 0)

    def test_changed_channel(self):
        samples = []
        for i in range(300):
            value = beats(i % 150, i >= 150, smile_only=True)["smile"]
            samples.append(
                dict.fromkeys(FIXED, [0, 0, 0])
                | dict(
                    fixed_basis=dict.fromkeys(FIXED, np.eye(4).tolist()),
                    mouth_z=[value] * 7,
                )
            )
        samples.append(samples[-1])
        source_lock(samples)
        samples[257]["fixed_basis"]["Head"] = np.zeros((4, 4)).tolist()
        with self.assertRaisesRegex(ValueError, "Non-mouth"):
            source_lock(samples)
        samples[257]["fixed_basis"]["Head"] = np.eye(4).tolist()
        samples[271]["mouth_z"] = [0] * 7
        with self.assertRaisesRegex(ValueError, "Smile timing"):
            source_lock(samples)

    def test_tilted_display(self):
        rgb = np.zeros((204, 420, 3), np.uint8)
        with self.assertRaises(ValueError):
            curvature(rgb)
        for bend in (-10, 24):
            rgb.fill(0)
            for x in range(-78, 79):
                y = 100 + round(0.15 * x - bend * (x / 78) ** 2)
                rgb[y - 10 : y + 10, x + 210] = [250, 160, 40]
            self.assertAlmostEqual(curvature(rgb), bend, delta=2)

    def test_mask_and_blink(self):
        first = np.zeros((150, 270, 480), np.uint8)
        other = first.copy()
        other[116, 160:190, 160:240] = 200
        check_picture(first, other)
        other[110, 90:125, 120:310] = 200
        with self.assertRaisesRegex(ValueError, "blink"):
            check_picture(first, other)
