"""Make a local split view of two matched, numbered sRGB PNG sequences.

    uv run tools/blender_compare.py first/ second/ --fps 24 --out review/

The output contains index.html and a silent stacked MP4. Keep them together.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from PIL import Image


def numbered(folder, first, last):
    frames = {}
    for path in folder.iterdir():
        if path.suffix.lower() != ".png" or not re.fullmatch(r"[0-9]+", path.stem):
            continue
        n = int(path.stem)
        if first is not None and (n < first or n > last):
            continue
        if n in frames:
            raise ValueError(f"Two PNGs for frame {n} in {folder}")
        frames[n] = path
    if not frames:
        raise ValueError(f"No numbered PNGs in {folder}")
    low, high = min(frames), max(frames)
    if high - low + 1 != len(frames) or (first is not None and (low, high) != (first, last)):
        raise ValueError(f"Missing frames in {folder}")
    return frames


def pixels(path, size):
    with Image.open(path, formats=["PNG"]) as image:
        if image.size != size:
            raise ValueError(f"Expected {size[0]} by {size[1]} pixels in {path}")
        if image.mode not in ("RGB", "RGBA") or "transparency" in image.info:
            raise ValueError(f"Use opaque RGB PNGs for review, got {path}")
        if image.mode == "RGBA" and image.getextrema()[3] != (255, 255):
            raise ValueError(f"Composite transparency before comparison in {path}")
        return image.convert("RGB").tobytes()


def encode(a, b, movie, fps):
    with Image.open(a[min(a)], formats=["PNG"]) as image:
        w, h = image.size
    if w % 2 or h % 2:
        raise ValueError("Use even image dimensions for H.264 with 4:2:0 sampling")
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{w}x{2 * h}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setparams=color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709:range=limited",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "iec61966-2-1",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-g",
        "6",
        "-bf",
        "0",
        "-crf",
        "15",
        "-movflags",
        "+faststart",
        "-n",
        str(movie),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        try:
            for n in sorted(a):
                for sequence in (a, b):
                    proc.stdin.write(pixels(sequence[n], (w, h)))
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("FFmpeg could not encode the comparison")
        finally:
            if proc.poll() is None:
                proc.kill()
    # Read actual frames. Do not rely on an MP4 duration or container count.
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-show_entries",
            "stream=width,height,nb_read_frames,avg_frame_rate,color_transfer,color_primaries,color_space,color_range",
            "-of",
            "json",
            str(movie),
        ],
        capture_output=True,
        check=True,
        text=True,
    )
    streams = json.loads(probe.stdout).get("streams", [])
    if len(streams) != 1 or probe.stderr.strip():
        raise RuntimeError(f"Cannot verify the comparison. {probe.stderr.strip()}")
    info = streams[0]
    if (
        info.get("width") != w
        or info.get("height") != 2 * h
        or info.get("nb_read_frames") != str(len(a))
        or Fraction(info.get("avg_frame_rate", "0")) != fps
    ):
        raise RuntimeError("Decoded dimensions, rate or frame count changed")
    if [info.get(k) for k in ("color_space", "color_primaries", "color_transfer", "color_range")] != [
        "bt709",
        "bt709",
        "iec61966-2-1",
        "tv",
    ]:
        raise RuntimeError("The MP4 lost its colour tags")
    return w, h


def compare(left, right, out, *, fps, labels=("A", "B"), first=None, last=None):
    """Build inside a new directory. Return the path of its local HTML page."""
    if type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError("Use an integer rate from 1 to 120 frames per second")
    if (first is not None or last is not None) and not (
        type(first) is int and type(last) is int and 0 <= first <= last <= 2**31 - 1
    ):
        raise ValueError("Set both ends of a nonnegative, ordered frame range")
    if (
        not isinstance(labels, (list, tuple))
        or len(labels) != 2
        or any(not isinstance(label, str) or not label.strip() for label in labels)
    ):
        raise ValueError("Supply two nonempty labels")
    out = Path(out).absolute()
    if out.exists() or out.is_symlink():
        raise FileExistsError(f"Choose a new output directory. {out} already exists")
    a, b = [numbered(Path(folder), first, last) for folder in (left, right)]
    if a.keys() != b.keys() or max(a) > 2**31 - 1:
        raise ValueError("Use the same frame numbers within the signed 32-bit range")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        staged = Path(temp) / "comparison"
        staged.mkdir()
        w, h = encode(a, b, staged / "pair.mp4", fps)
        page = template.replace("{{SETTINGS}}", json.dumps([min(a), len(a), fps, w, h]))
        # Replace both escaped text nodes in one pass so they cannot modify one another.
        text = dict(zip(("LEFT", "RIGHT"), [html.escape(item.strip()) for item in labels]))
        page = re.sub(r"\{\{(LEFT|RIGHT)\}\}", lambda match: text[match[1]], page)
        (staged / "index.html").write_text(page, encoding="utf-8")
        out.mkdir()
        # Claim the name before moving the two completed files. Publish the page last.
        (staged / "pair.mp4").replace(out / "pair.mp4")
        (staged / "index.html").replace(out / "index.html")
    return out / "index.html"


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("left", type=Path, help="first folder of numbered PNGs")
    parser.add_argument("right", type=Path, help="second folder of numbered PNGs")
    parser.add_argument("--out", type=Path, required=True, help="new directory for the two review files")
    parser.add_argument("--fps", type=int, required=True, help="integer playback rate")
    parser.add_argument(
        "--labels", nargs=2, default=["A", "B"], metavar=("LEFT", "RIGHT"), help="display names"
    )
    parser.add_argument("--first", type=int, help="first source frame, inclusive")
    parser.add_argument("--last", type=int, help="last source frame, inclusive")
    try:
        page = compare(**vars(parser.parse_args()))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, ZeroDivisionError) as err:
        print(f"Cannot make split view. {err}", file=sys.stderr)
        return 2
    print(page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
