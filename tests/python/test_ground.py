import importlib.util
from pathlib import Path
import unittest

import numpy as np

SOURCE = Path(__file__).resolve().parents[2] / "lib/blender/ground.py"
spec = importlib.util.spec_from_file_location("ground", SOURCE)
ground = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ground)


def bumpy(x, y):
    return 0.1 * np.sin(2 * x) + 0.05 * y


class GroundTest(unittest.TestCase):
    def walk(self, frames=90):
        """Feet that take turns to stand still while the other moves on."""
        left, right = np.zeros((frames, 2)), np.zeros((frames, 2))
        left[:, 1], right[:, 1] = 0.1, -0.1
        for f in range(frames):
            step, part = divmod(f, 15)
            left[f, 0] = 0.5 * (step // 2 + (part / 15 if step % 2 else 0))
            right[f, 0] = 0.5 * ((step + 1) // 2 + (part / 15 if step % 2 == 0 else 0))
        return left, right

    def test_a_planted_foot_stays_at_one_height_on_the_ground(self):
        left, right = self.walk()
        up, _, _ = ground.lifts(left, right, bumpy)
        np.testing.assert_allclose(up, [bumpy(x, y) for x, y in left])
        self.assertEqual(np.ptp(up[1:15]), 0)

    def test_the_body_moves_smoothly_and_keeps_near_the_feet(self):
        left, right = self.walk()
        self.assertLess(np.abs(np.diff(left[:, 0])).max(), 0.05)  # the test walk itself never jumps
        self.assertLess(np.abs(np.diff(right[:, 0])).max(), 0.05)
        a, b, body = ground.lifts(left, right, bumpy)
        self.assertEqual(len(body), len(left))
        outside = np.maximum(np.minimum(a, b) - body, body - np.maximum(a, b))
        self.assertLess(outside.max(), 0.03)
        self.assertLess(np.abs(np.diff(body)).max(), np.abs(np.diff(b)).max())

    def test_a_sharp_step_cannot_sink_or_lift_the_body(self):
        left, right = self.walk()
        for stray in (0.0, 0.03):
            a, b, body = ground.lifts(left, right, lambda x, y: 0.2 * (x > 0.6), stray=stray)
            outside = np.maximum(np.minimum(a, b) - body, body - np.maximum(a, b))
            self.assertLessEqual(outside.max(), stray + 1e-9)

    def test_flat_ground_changes_nothing_but_the_level(self):
        left, right = self.walk(20)
        for part in ground.lifts(left, right, lambda x, y: 0.4):
            np.testing.assert_allclose(part, 0.4)
        with self.assertRaises(ValueError):
            ground.lifts(left, right, bumpy, smooth=20)


if __name__ == "__main__":
    unittest.main()
