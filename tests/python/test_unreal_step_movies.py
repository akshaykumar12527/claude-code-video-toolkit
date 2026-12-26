"""Offline checks for motion matching in the locked step shot."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_step_movies import assess, motion
import check_step_movies as movies


class CompareInputs(unittest.TestCase):
    def test_self_comparison_and_wrong_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "prompt.mp4").touch()
            with self.assertRaisesRegex(ValueError, "separate replay"):
                movies.compare(root, root)
            replay = root / "other"
            replay.mkdir()
            (replay / "prompt.mp4").touch()
            with patch.object(
                movies, "compare_arc", return_value=dict(width=1920, height=1080)
            ):
                with self.assertRaisesRegex(ValueError, "960 by 540"):
                    movies.compare(root, replay)

    def test_exit_codes(self):
        with (
            patch.object(sys, "argv", ["check", "ref", "replay"]),
            patch("builtins.print"),
            patch.object(movies, "compare") as compare,
        ):
            compare.return_value = {
                "prompt": {"passed": True},
                "pause": {"passed": True},
            }
            self.assertEqual(movies.main(), 0)
            compare.return_value["pause"]["passed"] = False
            self.assertEqual(movies.main(), 1)
            compare.side_effect = FileNotFoundError("missing")
            self.assertEqual(movies.main(), 2)


class StepMovies(unittest.TestCase):
    def setUp(self):
        self.refs = {}
        for label, delay in [("prompt", 0), ("pause", 12)]:
            frames = np.zeros((150, 270, 480), dtype=np.uint8)
            frames[18:32, 200:220, 140:170] = 220
            frames[92 + delay : 112 + delay, 110:130, 290:320] = 190
            self.refs[label] = motion(frames)

    def test_change_in_contrast(self):
        for label, ref in self.refs.items():
            candidate = {k: v * 0.7 for k, v in ref.items()}
            self.assertTrue(assess(self.refs, candidate, label)["passed"])

    def test_one_frame_shift_in_either_region(self):
        for key in ("hand", "feet"):
            for shift in (-1, 1):
                candidate = self.refs["prompt"].copy()
                candidate[key] = np.roll(candidate[key], shift, axis=0)
                result = assess(self.refs, candidate, "prompt")
                self.assertFalse(result["passed"])
                scores = result[key]["scores"]
                self.assertEqual(max(scores, key=scores.get), -shift)

    def test_swapped_frozen_or_indistinguishable(self):
        a, b = self.refs.values()
        self.assertFalse(assess(self.refs, b, "prompt")["passed"])
        self.assertFalse(assess(dict(prompt=a, pause=a), a, "prompt")["passed"])
        frozen = {k: np.zeros_like(v) for k, v in a.items()}
        self.assertFalse(assess(self.refs, frozen, "prompt")["passed"])
