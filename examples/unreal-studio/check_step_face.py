"""Measure Beacon's projected eyes, blink and mouth on the locked step stage."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from unreal_benchmark import arc_timing


def project(point):
    """Project a Blender marker through the fixed step camera after axis exchange."""
    x, y, z = point
    depth, height = y + 270, z - 63
    pitch = np.arctan2(-12, 270)
    distance = depth * np.cos(pitch) + height * np.sin(pitch)
    if not np.isfinite(point).all() or distance <= 0:
        raise ValueError("Invalid source position")
    scale = 960 * 28 / 23.76 / distance
    return np.array(
        [
            480 + scale * (x - 42),
            270 - scale * (-np.sin(pitch) * depth + np.cos(pitch) * height),
        ]
    )


def landmarks(frame):
    eyes = np.array(frame["Eyes"], dtype=float)
    heading = (eyes - np.array(frame["Head"])) * [1, 1, 0]
    if not np.isclose(np.linalg.norm(heading), 14, atol=0.01):
        raise ValueError("Expected the step rig with a horizontal head turn")
    heading /= np.linalg.norm(heading)
    right = np.array([-heading[1], heading[0], 0])
    centres = [project(eyes + heading + sign * 9 * right) for sign in (-1, 1)]
    mouth = project(np.array(frame["Smile"]) + heading)
    toward = np.array([103.55054, 0, 49]) - eyes
    cosine = heading @ toward / np.linalg.norm(toward)
    return centres, mouth, float(np.degrees(np.arccos(np.clip(cosine, -1, 1))))


def window(image, point, w, h):
    x, y = np.rint(point).astype(int)
    if not w <= x <= image.shape[1] - w or not h <= y <= image.shape[0] - h:
        raise ValueError("Marker outside the camera")
    return image[y - h : y + h, x - w : x + w], (x - w, y - h)


def observe(image, frame):
    centres, mouth, angle = landmarks(frame)
    counts, errors = [], []
    for centre in centres:
        box, origin = window(image, centre, 15, 24)
        y, x = np.where(box.min(axis=-1) > 165)
        if not len(x):
            raise ValueError("Missing eye")
        errors.append(
            float(
                np.linalg.norm(np.array([x.mean(), y.mean()]) + origin + 0.5 - centre)
            )
        )
        counts.append(len(x))
    box, _ = window(image, mouth, 22, 15)
    red, _, blue = box.astype(int).transpose(2, 0, 1)
    y, x = np.where((red > 180) & (red - blue > 80))
    if not len(x):
        raise ValueError("Missing mouth")
    return counts, max(errors), int(np.ptp(y) + 1), angle


def measure(frames, source, delay):
    if len(source) != 150 or delay not in (0, 12):
        raise ValueError("Expected one 150-frame reading")
    rows = []
    for i, (image, frame) in enumerate(zip(frames, source, strict=True)):
        try:
            rows.append(observe(image, frame))
        except ValueError as exc:
            return dict(passed=False, frame=i, error=str(exc))
    counts, error, height, angle = zip(*rows)
    eyes = np.asarray(counts)
    blink = eyes.argmin(axis=0).tolist()
    closed = np.flatnonzero(np.any(eyes < np.median(eyes, axis=0) * 0.3, axis=1))
    fraction = eyes.min(axis=0) / np.median(eyes, axis=0)
    open_frames = np.flatnonzero(np.asarray(height) >= 15)
    expected = set(range(92 + delay, 112 + delay))
    passed = bool(
        max(error) < 3
        and blink == [66, 66]
        and max(fraction) < 0.3
        and set(closed) <= {65, 66, 67}
        and expected.issubset(open_frames)
        and set(open_frames).issubset(range(87 + delay, 117 + delay))
    )
    return dict(
        passed=passed,
        blink=blink,
        min_fraction=fraction.tolist(),
        max_eye_error_px=max(error),
        mouth_frames=open_frames.tolist(),
        source_heading_error_at_touch_deg=angle[92 + delay],
    )


def inspect(path, source, delay):
    info = arc_timing(path)
    if (info["width"], info["height"]) != (960, 540):
        raise ValueError("Expected the original step framing")
    # Crop after decoding. The fixed camera keeps all face windows in this strip.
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
            "crop=960:270:0:0",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=60,
    )
    return measure(
        np.frombuffer(raw, np.uint8).reshape((150, 270, 960, 3)), source, delay
    )


def validate_source(source):
    if len(source) != 301 or any("DisplayScale" in sample for sample in source):
        raise ValueError("Use source.json from the step export without speech")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("movies", type=Path)
    args = parser.parse_args()
    source = json.loads(args.source.read_text())["samples"]
    validate_source(source)
    report = {
        label: inspect(
            args.movies / (label + ".mp4"), source[start : start + 150], delay
        )
        for label, start, delay in [("prompt", 0, 0), ("pause", 150, 12)]
    }
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if all(r["passed"] for r in report.values()) else 1)
