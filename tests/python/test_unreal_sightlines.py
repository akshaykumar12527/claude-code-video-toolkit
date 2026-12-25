"""Offline geometry controls for staging a reveal."""

from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_sightlines import clearance, check_beat


class Sightlines(unittest.TestCase):
    def setUp(self):
        self.eyes = np.zeros((4, 3))
        self.target = np.tile([0, 10, 0], (4, 1))
        self.centres = np.tile([1.0, 6, 0], (4, 1))

    def test_occlusion_and_reverse_angle(self):
        result = check_beat(
            self.eyes, self.centres, self.target, 2, hidden=True, margin=0.5
        )
        self.assertAlmostEqual(result["minimum_margin"], 1)
        check_beat(
            self.eyes + [12, 0, 0],
            self.centres,
            self.target,
            2,
            hidden=False,
            margin=0.4,
        )
        self.centres[2, 0] = 2
        for expected, worst in [(True, 2), (False, 0)]:
            with self.assertRaisesRegex(ValueError, f"relative frame {worst}"):
                check_beat(
                    self.eyes,
                    self.centres,
                    self.target,
                    2,
                    hidden=expected,
                    margin=0.01,
                )

    def test_not_infinite_ray(self):
        self.centres[:, 1] = [-5, 15, 20, -7]
        gaps = clearance(self.eyes, self.centres, self.target, 2)
        np.testing.assert_allclose(gaps, np.sqrt([26, 26, 101, 50]) - 2)

    def test_invalid_geometry(self):
        for centre in (
            self.eyes,
            self.target,
            self.centres[:2],
            self.centres * np.nan,
            [],
            [1, 2, 3],
        ):
            with self.assertRaises(ValueError):
                clearance(self.eyes, centre, self.target, 2)
        for radius in (0, -1, float("nan"), True):
            with self.assertRaises(ValueError):
                clearance(self.eyes, self.centres, self.target, radius)
        with self.assertRaises(ValueError):
            clearance(self.eyes, self.centres, self.eyes, 2)
        for margin in (0, float("inf"), True):
            with self.assertRaises(ValueError):
                check_beat(
                    self.eyes, self.centres, self.target, 2, hidden=True, margin=margin
                )
