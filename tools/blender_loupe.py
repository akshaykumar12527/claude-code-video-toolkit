"""Find a changed region in two matched sRGB PNGs and inspect it offline.

    uv run tools/blender_loupe.py a.png b.png --out scratch/detail.html

The new HTML file includes the complete pictures, stripped of PNG metadata.
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import struct
from pathlib import Path
from string import Template

import numpy as np
from PIL import Image, ImageChops


def _read(path):
    # Pillow can encounter broken metadata after it has decoded the pixels.
    try:
        return _decode(path)
    except (SyntaxError, struct.error, TypeError, IndexError) as error:
        raise ValueError(f"Could not read PNG data or metadata in {path}") from error


def _decode(path):
    with Path(path).open("rb") as f:
        # Pillow can decode 16-bit RGB PNGs as 8-bit RGB. Check IHDR first.
        header = f.read(26)
        if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR" or header[24:25] != b"\x08":
            raise ValueError(f"Expected an eight-bit PNG in {path}")
        f.seek(0)
        with Image.open(f, formats=["PNG"]) as im:
            if im.is_animated or im.mode not in ("RGB", "RGBA"):
                raise ValueError(f"Use a still RGB or RGBA image in {path}")
            im.load()
            # Text notes can shadow the binary fields Pillow uses to find orientation.
            if any(isinstance(im.info.get(key), str) for key in ("xmp", "exif")):
                raise ValueError(f"Rename the xmp or exif text note before comparing {path}")
            if im.getexif().get(274, 1) != 1:
                raise ValueError(f"Apply the orientation before comparing {path}")
            if "transparency" in im.info or (im.mode == "RGBA" and im.getextrema()[3] != (255, 255)):
                raise ValueError(f"Composite transparency before comparing {path}")
            # Fresh pixels keep paths, render notes and profiles out of the review.
            return Image.frombytes("RGB", im.size, im.convert("RGB").tobytes())


def strongest(first, second, size):
    """Top left and mean absolute channel change in the most changed square.

    Inputs are matching RGB images. Break ties in row order from top left.
    """
    if first.size != second.size or first.mode != "RGB" or second.mode != "RGB":
        raise ValueError("Supply matching RGB pictures with identical dimensions")
    if type(size) is not int or not 1 <= size <= min(first.size):
        raise ValueError("The side of the square must fit inside both pictures")
    diff = np.asarray(ImageChops.difference(first, second))
    # Keep one rolling vertical sum per column. Prefix sums give each horizontal span.
    columns = np.zeros(first.width, dtype=np.int64)
    prefix = np.zeros(first.width + 1, dtype=np.int64)
    x = y = 0
    peak = -1
    for row, values in enumerate(diff):
        columns += values.sum(1, dtype=np.int64)
        if row >= size:
            columns -= diff[row - size].sum(1, dtype=np.int64)
        if row + 1 < size:
            continue
        np.cumsum(columns, out=prefix[1:])
        totals = prefix[size:] - prefix[:-size]
        left = int(totals.argmax())
        if totals[left] > peak:
            x, y, peak = left, row + 1 - size, int(totals[left])
    return x, y, peak / (3 * size * size)


def _png(image):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build(first, second, out, *, size=None, labels=("First", "Second")):
    """Write a new standalone inspection page without changing either source."""
    if (
        not isinstance(labels, (list, tuple))
        or len(labels) != 2
        or not all(isinstance(s, str) and s.strip() and s.isprintable() and len(s) <= 48 for s in labels)
    ):
        raise ValueError("Give two short names of up to 48 printable characters each")
    out = Path(out)
    if out.suffix.lower() != ".html":
        raise ValueError("Choose a new .html file")
    a, b = _read(first), _read(second)
    if size is None:
        size = min(128, *a.size)
    x, y, change = strongest(a, b, size)
    template = Template(Path(__file__).with_suffix(".html").read_text(encoding="utf-8"))
    text = template.substitute(
        a=_png(a),
        b=_png(b),
        first=html.escape(labels[0]),
        second=html.escape(labels[1]),
        w=a.width,
        h=a.height,
        size=size,
        x=x,
        y=y,
        peak=format(change, ".4g") if change else "0",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(text)
    return x, y, change


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="New .html file with both pictures")
    parser.add_argument(
        "--size", type=int, help="Square side in pixels, default 128 or the shorter dimension"
    )
    parser.add_argument("--labels", nargs=2, default=("First", "Second"), help="Left and right labels")
    args = parser.parse_args()
    try:
        x, y, change = build(args.first, args.second, args.out, size=args.size, labels=args.labels)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.error(str(error))
    print(f"{args.out}  x={x} y={y}  mean absolute RGB change {change:.4g} / 255")


if __name__ == "__main__":
    main()
