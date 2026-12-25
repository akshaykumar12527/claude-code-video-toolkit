"""Offline controls for the listening fixture."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from listening import beats
from check_listening import (
    check_source,
    audio_timing,
    compare,
    matched_audio,
    check_eyes,
)


class Listening(unittest.TestCase):
    def test_only_the_response_moves(self):
        for frame in range(90):
            self.assertEqual(beats(frame, False), beats(frame, True))
        for frame in range(89, 132):
            self.assertEqual(beats(frame, False), beats(frame + 18, True))
        for late, d in [(False, 0), (True, 18)]:
            for channel, first in [
                ("eyes", 90),
                ("lift", 93),
                ("smile", 103),
                ("release", 104),
            ]:
                self.assertEqual(
                    next(i for i in range(150) if beats(i, late)[channel] > 0),
                    first + d,
                )
            self.assertEqual(beats(109 + d, late)["blink"], 1)
            self.assertEqual(beats(149, late)["smile"], 1)

    def test_picture_order_and_missing_reaction(self):
        def clip(at):
            v = np.zeros((150, 270, 480), np.uint8)
            v[at : at + 26] = np.arange(1, 27)[:, None, None] * 9
            v[at + 26 :] = 234
            return v

        a, b = clip(90), clip(108)
        self.assertEqual(compare(a, b)["delay"], 18)
        for x, y in [(b, a), (a, a), (a, clip(107)), (a, np.zeros_like(b))]:
            with self.assertRaises(ValueError):
                compare(x, y)
        b[130] = 0
        with self.assertRaisesRegex(ValueError, "movement"):
            compare(a, b)
        b[12] = 200
        with self.assertRaisesRegex(ValueError, "shared"):
            compare(a, b)

    def test_audio_timing(self):
        track = dict(
            start_pts=0,
            channels=2,
            sample_rate="48000",
            duration_ts=240000,
            time_base="1/48000",
        )
        audio_timing([track])
        for bad in (
            [],
            [track, track],
            [dict(track, duration_ts=240001)],
            [dict(track, start_pts=1)],
        ):
            with self.assertRaises(ValueError):
                audio_timing(bad)

    def test_audio_controls(self):
        a = np.zeros((240000, 2), np.float32)
        with self.assertRaises(ValueError):
            matched_audio(a, a)
        a[3000] = 0.5
        matched_audio(a, a.copy())
        with self.assertRaises(ValueError):
            matched_audio(a, np.roll(a, 1, axis=0))
        with self.assertRaises(ValueError):
            matched_audio(a[:-1], a[:-1])

    def test_lost_lens_fixation(self):
        samples = []
        for take in (0, 1):
            for tick in range(1193):
                t = tick / 8
                target = [-168, 111, 89] if t < 53 else [-88, -36, 15]
                if t >= 94 + 18 * take:
                    target = [-158, 16, 77]
                row = dict(tick=1200 * take + tick)
                for side, y in [("L", -8), ("R", 8)]:
                    eye = np.array([0, y, 74])
                    ray = target - eye
                    row["Eye" + side] = eye
                    row["Sight" + side] = eye + 10 * ray / np.linalg.norm(ray)
                samples.append(row)
        data = dict(subdivisions=8, samples=samples)
        self.assertEqual(check_eyes(data)["pause"]["L"]["lens"]["samples"], 297)
        keys = [
            {k: row[k][[1, 0, 2]] for k in ("EyeL", "SightL", "EyeR", "SightR")}
            for row in samples
            if row["tick"] % 8 == 0
        ]
        source = dict(samples=keys + [keys[-1]])
        check_source(source, data)
        keys[3]["SightR"][0] += 1
        with self.assertRaisesRegex(ValueError, "imported SightR"):
            check_source(source, data)
        samples[-2]["SightL"] = samples[0]["SightL"]
        with self.assertRaisesRegex(ValueError, "missed"):
            check_eyes(data)
