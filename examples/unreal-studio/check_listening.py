"""Check the pose and picture timing of Beacon's two listening takes."""

from fractions import Fraction
import json
from pathlib import Path
import sys
import subprocess

import numpy as np

from check_focus import gaze, vectors
from check_step_movies import decode
from unreal_benchmark import arc_timing


def check_eyes(imported, *, smile_only=False):
    rows = imported["samples"]
    if imported["subdivisions"] != 8 or [r["tick"] for r in rows] != [
        tick for tick in range(2400) if tick % 1200 <= 1192
    ]:
        raise ValueError("Check the two 240 Hz readings")
    results = {}
    for take, delay in enumerate((0, 0 if smile_only else 18)):
        poses = rows[take * 1193 : (take + 1) * 1193]
        t = np.arange(1193) / 8
        report = {}
        for side in "LR":
            eye = vectors([r["Eye" + side] for r in poses], len(t))
            sight = vectors([r["Sight" + side] for r in poses], len(t))
            report[side] = {
                "caller": gaze(eye, sight, [-168, 111, 89], (t >= 14) & (t <= 46)),
                "down": gaze(eye, sight, [-88, -36, 15], (t >= 67) & (t <= 89 + delay)),
                "lens": gaze(eye, sight, [-158, 16, 77], t >= 94 + delay),
            }
        results[("prompt", "pause")[take]] = report
    return results


def check_source(source, imported):
    keys = [r for r in imported["samples"] if r["tick"] % 8 == 0]
    for name in ("EyeL", "SightL", "EyeR", "SightR"):
        expected = vectors([r[name] for r in source["samples"][:-1]], 300)[:, [1, 0, 2]]
        actual = vectors([r[name] for r in keys], 300)
        if not np.all(np.linalg.norm(expected - actual, axis=1) < 0.02):
            raise ValueError(f"Check imported {name}")


def compare(first, second):
    # Mean absolute grey change in the fixed face crop, in 8-bit levels.
    takes = []
    starts = []
    for frames in (first, second):
        if frames.shape != (150, 270, 480):
            raise ValueError("Expected 150 frames at analysis size")
        face = frames[:, 86:187, 90:342].astype(np.float32)
        motion = abs(np.diff(face, axis=0)).mean(axis=(1, 2))
        changes = np.flatnonzero(motion[72:] > 3)
        if not changes.size:
            raise ValueError("Missing reaction")
        starts.append(73 + int(changes[0]))
        takes.append(face)
    if starts != [90, 108]:
        raise ValueError(f"Unexpected reaction onsets {starts}")
    a, b = takes
    shared = abs(a - b).mean(axis=(1, 2))
    if max(shared[:90].max(), shared[140:].max()) > 3:
        raise ValueError("Check shared listening and final pose")
    errors = {
        i: float(abs(a[88:123] - b[88 + i : 123 + i]).mean()) for i in range(-5, 26)
    }
    best, runner = sorted(errors, key=errors.get)[:2]
    if best != 18 or errors[best] > 3 or errors[runner] - errors[best] < 3:
        raise ValueError("Check the delayed movement")
    return dict(
        first_change=starts, delay=best, error=errors[best], runner_up=errors[runner]
    )


def audio_timing(streams):
    if len(streams) != 1:
        raise ValueError("Expected one audio stream")
    track = streams[0]
    if (
        track.get("start_pts") != 0
        or track.get("channels") != 2
        or track.get("sample_rate") != "48000"
        or track.get("duration_ts", 0) * Fraction(track["time_base"]) != 5
    ):
        raise ValueError("Expected five seconds of 48 kHz stereo starting at zero")


def audio(path):
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=channels,sample_rate,start_pts,duration_ts,time_base",
            "-of",
            "json",
            str(path.resolve()),
        ],
        timeout=30,
    )
    audio_timing(json.loads(probe)["streams"])
    # Drop any AAC padding after the verified presentation interval.
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(path.resolve()),
            "-map",
            "0:a:0",
            "-vn",
            "-af",
            "aresample=48000:async=1:first_pts=0",
            "-ac",
            "2",
            "-t",
            "5",
            "-f",
            "f32le",
            "-",
        ],
        timeout=60,
    )
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def matched_audio(first, second):
    if first.shape != (240000, 2) or not np.array_equal(first, second):
        raise ValueError("Check both five second stereo mixes")
    if not np.isfinite(first).all() or np.max(abs(first)) < 0.01:
        raise ValueError("Check for missing sound")


def check_pair(root):
    # Hide the engineering names on the viewing page. A is the later take.
    first, second = root / "B.mp4", root / "A.mp4"
    info = arc_timing(first)
    if arc_timing(second) != info or (info["width"], info["height"]) != (1920, 1080):
        raise ValueError("Use matching native HD renders")
    matched_audio(audio(first), audio(second))
    imported = json.loads((root / "imported.json").read_text())
    eyes = check_eyes(imported)
    check_source(json.loads((root / "source.json").read_text()), imported)
    picture = compare(decode(first), decode(second))
    return dict(eyes=eyes, picture=picture)


if __name__ == "__main__":
    print(json.dumps(check_pair(Path(sys.argv[1])), indent=2))
