import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from step_speech import scale, track, DISPLAY


class Speech(unittest.TestCase):
    def test_fractional_closure(self):
        speech = track(
            [[0.04, "E"], [0.23, "M"], [0.32, "A"], [0.62, "O"], [0.745, "W"]], 101
        )
        self.assertEqual(scale(speech, 85), (1, 1, 1))
        self.assertEqual(scale(speech, 108), DISPLAY["M"] + (1,))
        self.assertGreater(scale(speech, 111)[1], 3)
        self.assertGreater(scale(speech, 120)[0], scale(speech, 123)[0])
        self.assertEqual(scale(speech, 149), (1, 1, 1))

    def test_reject_bad_cues(self):
        for cues in (
            [],
            [[0, "R"]],
            [[0, "X"]],
            [[0.4, "E"], [0.2, "A"]],
            [[5, "E"]],
            [[-1, "A"]],
        ):
            with self.assertRaises(ValueError):
                track(cues, 101)
