"""Small geometric controls for the two focus readings."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_focus import contact, gaze, measure, vectors
from step_motion import stride


def readings():
    """Idealised markers. Only the displayed keys enter the independent source."""
    stage = dict(
        Camera=dict(position=[-264, 100, 64]),
        Sensor=dict(type="cube", position=[0, 109.05054, 49], scale=[0.17, 0.11, 0.18]),
    )
    rows, refs = [], []
    for take in (0, 1):
        for tick in range(1193):
            t = tick / 8
            root, feet = stride(t)
            pressed = 92 <= t - 12 * take <= 111
            y = 100 if pressed else 98
            row = dict(
                Anchor=[0, root, 0],
                Wrist=[0, y, 49],
                Pad=[0, y + 3.55054, 49],
                PalmX=[0, y + 10, 49],
                PalmY=[10, y, 49],
                PalmZ=[0, y, 59],
            )
            lens = t < 10 or t >= 130 + 12 * take or (take and 74 <= t <= 77)
            target = stage["Camera"]["position"] if lens else [-6, 103.55054, 56]
            for side, (x, z) in feet.items():
                row["Foot" + side] = [0, x, z]
                eye = np.array([0, root + (8 if side == "R" else -8), 74])
                row["Eye" + side] = eye.tolist()
                ray = target - eye
                row["Sight" + side] = (eye + 10 * ray / np.linalg.norm(ray)).tolist()
            if tick % 8 == 0:
                ref = {k: [b, a, c] for k, (a, b, c) in row.items()}
                ref["Furthest"] = ref["Pad"]
                refs.append(ref)
            rows.append(dict(row, tick=tick + 1200 * take))
    source = dict(
        samples=refs + [refs[-1]], wrist_vertices=[[3.55054, 0, 0]] + [[0, 0, 0]] * 303
    )
    return source, dict(subdivisions=8, samples=rows), stage


class Focus(unittest.TestCase):
    def test_both_readings(self):
        source, imported, stage = readings()
        report = measure(source, imported, stage)
        self.assertEqual(report["surface"]["hold_samples"], 306)
        for side in "LR":
            self.assertEqual(report[side]["lens"]["samples"], 285)
            self.assertEqual(report[side]["sensor"]["samples"], 1388)
        rows = imported["samples"]
        i = 75 * 8 + 4
        # Lose one subframe of audience contact, then exchange one eye track.
        saved = rows[1193 + i]["SightL"]
        rows[1193 + i]["SightL"] = rows[i]["SightL"]
        with self.assertRaisesRegex(ValueError, "missed"):
            measure(source, imported, stage)
        rows[1193 + i]["SightL"] = saved
        for a, b in zip(rows[:1193], rows[1193:]):
            a["SightR"], b["SightR"] = b["SightR"], a["SightR"]
        with self.assertRaisesRegex(ValueError, "imported SightR"):
            measure(source, imported, stage)

    def test_ray_must_point_forward(self):
        origin = np.zeros((2, 3))
        tips = np.array([[10.0, 0, 0], [-10.0, 0, 0]])
        target = [80, 0, 0]
        self.assertEqual(
            gaze(origin, tips, target, np.array([True, False]))["max_deg"], 0
        )
        with self.assertRaisesRegex(ValueError, "missed"):
            gaze(origin, tips, target, np.array([True, True]))
        tips[1] = [9.999, 0.1, 0]
        with self.assertRaisesRegex(ValueError, "missed"):
            gaze(origin, tips, target, np.array([True, True]))

    def test_subframe_contact(self):
        # The palm is flat. The marker is on the second of two tied vertices.
        time = np.arange(91, 113, 0.125)
        wrist = np.zeros((len(time), 3))
        wrist[:, 2] = 49
        wrist[:, 1] = np.where((time >= 92) & (time <= 111), 100, 99)
        axes = wrist[:, None, :] + np.eye(3)[[1, 0, 2]] * 10
        vertices = np.array([[3.55054, 2, 0], [3.55054, -2, 0]])
        pad = wrist + [-2, 3.55054, 0]

        def run():
            return contact(wrist, axes, vertices, pad, time)

        self.assertEqual(run()["hold_samples"], 153)
        # Keep all frame keys unchanged. Shift only the sample at 94.5.
        i = 28
        for offset in (-0.01, 0.01):
            wrist[i, 1] += offset
            axes[i, :, 1] += offset
            with self.assertRaisesRegex(ValueError, "penetration"):
                run()
            wrist[i, 1] -= offset
            axes[i, :, 1] -= offset
        vertices[0, 1] = 12
        with self.assertRaisesRegex(ValueError, "Outside"):
            run()
        vertices[0, 1] = 2
        pad[i, 0] += 1
        with self.assertRaisesRegex(ValueError, "marker"):
            run()
        axes[i, 0] = axes[i, 1]
        with self.assertRaisesRegex(ValueError, "wrist"):
            run()

    def test_missing_tick_and_invalid_geometry(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            vectors([[0, 0, np.nan]], 1)
        stage = dict(
            Camera=dict(position=[-264, 100, 64]),
            Sensor=dict(
                type="cube", position=[0, 109.05054, 49], scale=[0.17, 0.11, 0.18]
            ),
        )
        imported = dict(
            subdivisions=8,
            samples=[
                dict(tick=i) for i in range(2400) if i % 1200 <= 1192 and i != 777
            ],
        )
        with self.assertRaisesRegex(ValueError, "240 Hz"):
            measure({}, imported, stage)
        stage["Sensor"]["position"][1] += 1
        with self.assertRaisesRegex(ValueError, "focus stage"):
            measure({}, imported, stage)
