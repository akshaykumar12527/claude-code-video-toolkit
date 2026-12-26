"""Measure Beacon in the fixed 960 by 540 Unreal test shot only."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from unreal_benchmark import arc_timing


def measure(frames):
    """Regions use a 480 by 270 decode. Report zero-based frame numbers."""
    closed, raised, feet = [], [], []
    for i, im in enumerate(frames):
        eyes = im[79:102, 210:269]
        bright = ((eyes[:, :, 1] > 160) & (eyes[:, :, 2] > 163)).sum()
        if bright < 75:
            closed.append(i)
        # Exclude the orange ear at the right edge of the face.
        hand = im[100:177, 296:370].astype(int)
        orange = (hand[:, :, 0] > 180) & (hand[:, :, 0] - hand[:, :, 2] > 80)
        if orange.sum() > 45:
            raised.append(i)
        mask = im[225:249, 205:268].max(axis=2) < 90
        row = []
        for x in (4, 43):
            ys = np.where(mask[:, x : x + 14])[0]
            if not len(ys):
                raise ValueError(f"No sole at frame {i}")
            row.append(225 + int(ys.max()))
        feet.append(row)
    if not raised:
        raise ValueError("No hand detected")
    return dict(
        closed=closed,
        wave_first=raised[0],
        wave_last=raised[-1],
        feet_min=np.min(feet, axis=0).tolist(),
        feet_max=np.max(feet, axis=0).tolist(),
    )


def inspect(path):
    info = arc_timing(path)
    if (info["width"], info["height"]) != (960, 540):
        raise ValueError("Expected the Beacon reference framing")
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(path.resolve()),
            "-vf",
            "scale=480:270",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=60,
    )
    return measure(np.frombuffer(raw, dtype=np.uint8).reshape((150, 270, 480, 3)))


def matches(row, delay):
    return (
        23 in row["closed"]
        and set(row["closed"]) <= {22, 23, 24}
        and abs(row["wave_first"] - 41 - delay) <= 1
        and abs(row["wave_last"] - 105 - delay) <= 1
        and all(
            240 <= lo <= hi <= 242 and hi - lo <= 1
            for lo, hi in zip(row["feet_min"], row["feet_max"], strict=True)
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", type=Path)
    parser.add_argument("pause", type=Path)
    args = parser.parse_args()
    prompt, pause = inspect(args.prompt), inspect(args.pause)
    ok = matches(prompt, 0) and matches(pause, 20)
    print(json.dumps(dict(prompt=prompt, pause=pause, passed=ok)))
    sys.exit(0 if ok else 1)
