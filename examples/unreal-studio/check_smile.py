"""Measure Beacon's smile timing while keeping the rest of the response fixed."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from check_listening import (
    arc_timing,
    audio,
    matched_audio,
    check_eyes,
    check_source,
    decode,
)


FIXED = set(
    "Anchor Chest Head EyeL EyeR SightL SightR Shoulder Elbow Wrist LeftArm Pad PalmX PalmY PalmZ FootL FootR LegL LegR".split()
)


def source_lock(samples):
    if len(samples) != 301:
        raise ValueError("Expected two readings and a closing key")
    for t in range(150):
        a, b = samples[t], samples[t + 150]
        if set(a["fixed_basis"]) != FIXED or a["fixed_basis"] != b["fixed_basis"]:
            raise ValueError(f"Non-mouth animation changed at {t}")
        if any(a[k] != b[k] for k in FIXED):
            raise ValueError(f"Joint moved at {t}")
        for reading in (a, b):
            z = np.asarray(reading["mouth_z"], dtype=float)
            if z.shape != (7,) or not np.isfinite(z).all():
                raise ValueError("Check all seven mouth segments")
        if b["mouth_z"] != samples[max(0, t - 18)]["mouth_z"]:
            raise ValueError(f"Smile timing changed at {t}")
    if samples[0]["mouth_z"] == samples[149]["mouth_z"]:
        raise ValueError("Missing smile")


def paired_eyes(samples):
    # Both halves contain 149 intervals at eight ticks each and the last key.
    worst = 0.0
    for name in ("EyeL", "EyeR", "SightL", "SightR"):
        a, b = np.split(np.array([row[name] for row in samples]), 2)
        worst = max(worst, float(np.linalg.norm(a - b, axis=1).max()))
    if worst > 0.02:
        raise ValueError("Check the two eye tracks")
    return worst


def curvature(rgb):
    """Fit the seven amber blocks, allowing a linear slope for head tilt."""
    r, g, b = rgb.astype(float).transpose(2, 0, 1)
    y, x = np.nonzero(
        (r > 195) & (g > 95) & (g < 225) & (b < 140) & (r - b > 95) & (g - b > 50)
    )
    if len(x) < 1000:
        raise ValueError("Missing mouth")
    # Reject warm highlights on the case outside the display.
    keep = abs(y - np.median(y)) < 45
    x, y = x[keep], y[keep]
    keep = abs(x - np.median(x)) < 98
    x, y = x[keep], y[keep]
    if len(x) < 1000:
        raise ValueError("Incomplete mouth")
    lo, hi = np.quantile(x, [0.01, 0.99])
    if not 130 < hi - lo < 185:
        raise ValueError("Unexpected mouth width")
    u = (x - (lo + hi) / 2) * 2 / (hi - lo)
    coef = np.polyfit(u, y, 2)
    if np.std(y - np.polyval(coef, u)) > 10:
        raise ValueError("Unreliable mouth fit")
    return float(-coef[0])


def crossing(path):
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-i",
            str(path.resolve()),
            "-map",
            "0:v:0",
            "-vf",
            "trim=start_frame=80,setpts=PTS-STARTPTS,crop=840:408:540:502,scale=420:204",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=60,
    )
    values = np.array(
        [
            curvature(frame)
            for frame in np.frombuffer(raw, np.uint8).reshape((70, 204, 420, 3))
        ]
    )
    # Ignore near-flat fits. Interpolate between clear downward and upward bends.
    down = np.flatnonzero(values < -2)
    up = np.flatnonzero(values > 2)
    if not len(down) or not len(up) or not 1 <= up[0] - down[-1] <= 3:
        raise ValueError("Expected a single frown to smile transition")
    return 80 + (int(down[-1]) + int(up[0])) / 2


def check_picture(first, second):
    # Check upper face and background separately from the moving mouth.
    delta = abs(first.astype(float) - second.astype(float))
    outside = delta.copy()
    outside[100:139, 145:228, 140:334] = 0
    outside_peak = float(outside.mean(axis=(1, 2)).max())
    eyes_peak = float(delta[:, 65:144, 90:342].mean(axis=(1, 2)).max())
    if outside_peak > 2 or eyes_peak > 3:
        raise ValueError("Check head, eyes, blink or framing")
    return dict(outside_peak=outside_peak, eyes_peak=eyes_peak)


def check_crossings(frames):
    if (
        not np.allclose(frames, [107, 125], atol=1, rtol=0)
        or frames[1] - frames[0] != 18
    ):
        raise ValueError(f"Check smile crossings {frames}")


def check(root):
    def read(name):
        return json.loads((root / name).read_text())

    camera = read("stage.json")["scene"]["Camera"]
    if (
        camera["position"] != [-158, 16, 77]
        or camera["target"] != [0, 2, 73]
        or camera["lens"] != 46
    ):
        raise ValueError("Use the listening camera")
    source = read("source.json")
    imported = read("imported.json")
    source_lock(source["samples"])
    eyes = check_eyes(imported, smile_only=True)
    check_source(source, imported)
    one, two = root / "C.mp4", root / "D.mp4"
    info = arc_timing(one)
    if arc_timing(two) != info or (info["width"], info["height"]) != (1920, 1080):
        raise ValueError("Expected matching HD movies")
    matched_audio(audio(one), audio(two))
    picture = check_picture(decode(one), decode(two))
    frames = [crossing(one), crossing(two)]
    check_crossings(frames)
    return dict(
        eyes=eyes,
        max_eye_difference_cm=paired_eyes(imported["samples"]),
        picture=picture,
        crossings=frames,
    )


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
