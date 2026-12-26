"""Offline dialogue alignment controls."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_dialogue import check_line, timing


class Dialogue(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.line = rng.normal(0, 0.1, 5703)
        self.bed = rng.normal(0, 0.005, 16000)

    def test_gain_background_and_cut_edges(self):
        for frame, shift in [(0, 0), (3, -80), (4, 80), (6, 0)]:
            mix = self.bed.copy()
            first = frame * 1600 + shift
            mix[first : first + len(self.line)] += 0.6 * self.line
            self.assertEqual(check_line(mix, self.line, frame)["offset_samples"], shift)

    def test_slip_and_wrong_take(self):
        for shift in (-1600, -81, 81, 1600):
            mix = self.bed.copy()
            mix[4800 + shift : 4800 + shift + len(self.line)] += self.line
            with self.assertRaisesRegex(ValueError, "offset"):
                check_line(mix, self.line, 3)
        for mix in (self.bed, self.bed * 0):
            with self.assertRaisesRegex(ValueError, "correlation"):
                check_line(mix, self.line, 3)

    def test_invalid_inputs(self):
        for line, frame in [
            (self.line, -1),
            (self.line, True),
            (self.line, 8),
            (self.line[:100], 1),
            (self.line * 0, 2),
            (self.line * np.nan, 3),
            (self.line[:, None], 0),
        ]:
            with self.assertRaises(ValueError):
                check_line(self.bed, line, frame)

    def test_track_timing_and_final_aac_padding(self):
        data = dict(
            streams=[
                dict(
                    codec_type="audio",
                    sample_rate="48000",
                    time_base="1/48000",
                    duration_ts=3200,
                ),
                dict(codec_type="video", time_base="1/90000", duration_ts=6000),
            ],
            frames=[
                dict(media_type="audio", pts=i * 1024, nb_samples=1024)
                for i in range(4)
            ]
            + [dict(media_type="video", pts=i * 3000) for i in range(2)],
        )
        data["frames"].insert(1, {})
        timing(data, 2)
        data["frames"].pop(1)
        timing(data, 2)
        for f in data["frames"]:
            f["pts"] += 1
            with self.assertRaisesRegex(ValueError, "timestamp"):
                timing(data, 2)
            f["pts"] -= 1
        for key in ("frames", "streams"):
            with self.assertRaises(ValueError):
                timing({**data, key: data[key][:-1]}, 2)
        with self.assertRaisesRegex(ValueError, "duration"):
            timing(data, 3)
