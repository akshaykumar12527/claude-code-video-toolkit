"""Look for a dry line in a short 30 fps edit. Use trusted local files."""

from fractions import Fraction
import json
from pathlib import Path
import subprocess
import argparse

import numpy as np


def timing(data, count):
    """Require consecutive video and audio presentation timestamps."""
    if type(count) is not int or count < 1:
        raise ValueError("Expected a positive frame count")
    for kind in ("video", "audio"):
        tracks = [s for s in data["streams"] if s["codec_type"] == kind]
        if len(tracks) != 1:
            raise ValueError(f"Expected one {kind} track")
        track = tracks[0]
        tick = Fraction(track["time_base"])
        if tick <= 0 or track["duration_ts"] * tick != Fraction(count, 30):
            raise ValueError(f"Check {kind} duration")
        rate = 30 if kind == "video" else 48000
        if kind == "audio" and track["sample_rate"] != "48000":
            raise ValueError("Expected 48 kHz audio")
        expected = 0
        limit = count * (rate // 30)
        for f in data["frames"]:
            # A decoded subtitle may have no selected frame fields.
            if f.get("media_type") != kind:
                continue
            if expected >= limit or f["pts"] * tick != Fraction(expected, rate):
                raise ValueError(f"Unexpected {kind} timestamp")
            step = 1 if kind == "video" else f["nb_samples"]
            if step <= 0:
                raise ValueError("Empty audio frame")
            expected += step
        # The last decoded AAC block may include encoder padding.
        if expected < limit:
            raise ValueError(f"Truncated {kind}")


def mono(path):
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
            "-ac",
            "1",
            "-ar",
            "48000",
            "-f",
            "f32le",
            "-",
        ],
        timeout=60,
    )
    return np.frombuffer(raw, np.float32)


def movie_audio(path, count):
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,time_base,duration_ts,sample_rate:frame=media_type,pts,nb_samples",
            "-of",
            "json",
            str(path.resolve()),
        ],
        capture_output=True,
        timeout=60,
        check=True,
    )
    if probe.stderr:
        raise ValueError("Cannot decode the movie cleanly")
    timing(json.loads(probe.stdout), count)
    samples = mono(path)[: count * 1600]
    if len(samples) != count * 1600 or not np.isfinite(samples).all():
        raise ValueError("Check movie samples")
    return samples


def check_line(mix, line, frame):
    """Match mono 48 kHz samples within three frames of the expected start."""
    if type(frame) is not int or frame < 0:
        raise ValueError("Expected a zero-based frame number")
    start = frame * 1600
    size = len(line)
    if size < 1600 or start + size > len(mix):
        raise ValueError("Expected at least one frame of reference inside the cut")
    left = max(0, start - 4800)
    window = np.asarray(mix[left : start + size + 4800], dtype=float)
    ref = np.asarray(line, dtype=float)
    if any(v.ndim != 1 or not np.isfinite(v).all() for v in (ref, window)):
        raise ValueError("Expected finite mono samples")
    ref = ref - ref.mean()
    power = ref @ ref
    if power <= size * 1e-12:
        raise ValueError("Silent reference")
    # Only non-wrapping positions with a complete line are candidates.
    n = 1 << (len(window) - 1).bit_length()
    cross = np.fft.irfft(np.fft.rfft(window, n) * np.fft.rfft(ref, n).conj(), n)
    energy = np.concatenate(([0.0], np.cumsum(window * window)))
    norms = np.sqrt(power * np.maximum(energy[size:] - energy[:-size], size * 1e-12))
    scores = cross[: len(norms)] / norms
    best = int(scores.argmax())
    offset = left + best - start
    quality = float(scores[best])
    if abs(offset) > 80 or not 0.7 <= quality <= 1.000001:
        raise ValueError(
            f"Frame {frame} has offset {offset} samples and correlation {quality:.3f}"
        )
    return dict(frame=frame, offset_samples=offset, correlation=quality)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie", type=Path)
    parser.add_argument("frames", type=int)
    parser.add_argument(
        "--cue", nargs=2, metavar=("FRAME", "LINE"), action="append", required=True
    )
    args = parser.parse_args()
    mix = movie_audio(args.movie, args.frames)
    print(
        json.dumps(
            [check_line(mix, mono(Path(path)), int(frame)) for frame, path in args.cue],
            indent=2,
        )
    )
