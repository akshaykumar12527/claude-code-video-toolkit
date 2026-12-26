"""Camera projection and performance timing without an Unreal editor."""

from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_step_face import project, landmarks, measure, validate_source


class StepFace(unittest.TestCase):
    def setUp(self):
        self.pose = dict(Head=[42, 0, 58], Eyes=[42, -14, 74], Smile=[42, -14, 67])

    def test_speech_export(self):
        validate_source([self.pose] * 301)
        with self.assertRaisesRegex(ValueError, "without speech"):
            validate_source(
                [self.pose] * 300 + [dict(self.pose, DisplayScale=[1, 1, 1])]
            )

    def test_projection_and_direction(self):
        np.testing.assert_allclose(project([42, 0, 51]), [480, 270])
        centres, mouth, front = landmarks(self.pose)
        self.assertAlmostEqual(centres[0][0] + centres[1][0], 960)
        self.assertLess(centres[0][1], mouth[1])
        turn = dict(
            self.pose, Eyes=[49, -7 * np.sqrt(3), 74], Smile=[49, -7 * np.sqrt(3), 67]
        )
        _, _, angle = landmarks(turn)
        self.assertLess(angle, front)
        self.assertAlmostEqual(angle, 74.096, places=2)
        with self.assertRaises(ValueError):
            landmarks(dict(self.pose, Eyes=[42, 0, 74]))
        with self.assertRaises(ValueError):
            project([0, -300, 70])

    def pictures(self, blink=66, delay=0, shift=0):
        centres, mouth, _ = landmarks(self.pose)
        for i in range(150):
            image = np.zeros((270, 960, 3), dtype=np.uint8)
            for centre in centres:
                x, y = np.rint(centre).astype(int)
                h = 2 if i == blink else 18
                image[y - h : y + h, x - 6 + shift : x + 6 + shift] = 230
            x, y = np.rint(mouth).astype(int)
            h = 8 if 92 + delay <= i < 112 + delay else 4
            image[y - h : y + h, x - 10 : x + 10] = [220, 130, 35]
            yield image

    def test_mismatch(self):
        for delay in (0, 12):
            result = measure(self.pictures(delay=delay), [self.pose] * 150, delay)
            self.assertTrue(result["passed"])
        for kw in (dict(blink=65), dict(delay=12), dict(shift=5), dict(shift=22)):
            self.assertFalse(
                measure(self.pictures(**kw), [self.pose] * 150, 0)["passed"]
            )
