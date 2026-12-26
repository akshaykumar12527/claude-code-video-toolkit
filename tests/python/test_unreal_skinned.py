import importlib.util
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[2] / "lib/unreal_studio/skinned.py"
spec = importlib.util.spec_from_file_location("unreal_skinned", SOURCE)
skinned = importlib.util.module_from_spec(spec)
spec.loader.exec_module(skinned)


class HoldRateTest(unittest.TestCase):
    def test_the_last_frame_stays_inside_the_clip(self):
        for frames in (2, 48, 300, 5000):
            length = frames - 1
            at = (frames - 1) * skinned.hold_rate(frames)
            self.assertLess(at, length)
            self.assertAlmostEqual(at, length - 0.3)
            self.assertEqual((frames - 1) % length, 0)  # what the plain rate does: back to the start

    def test_bad_lengths_are_refused(self):
        for frames, margin in ((1, 0.3), (300, 0), (300, 1)):
            with self.assertRaises(ValueError):
                skinned.hold_rate(frames, margin)


if __name__ == "__main__":
    unittest.main()
