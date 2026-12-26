"""Build local thumbnail comparisons from a JSON brief. See docs/thumbnails.md."""

import argparse
import json
import re
import warnings
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def lines(title, font, width):
    """Fit two lines including an ellipsis, even for an unbroken title."""
    remaining = " ".join(title.split())
    for row in range(2):
        if font.getlength(remaining) <= width:
            yield remaining
            return
        suffix = "..." if row else ""
        end = 0
        for index in range(1, len(remaining) + 1):
            if font.getlength(remaining[:index] + suffix) > width:
                break
            end = index
        if not row:
            end = remaining.rfind(" ", 0, end + 1) if " " in remaining[:end + 1] else end
        yield remaining[:end].rstrip() + suffix
        remaining = remaining[end:].lstrip()


def title_font(title, size, path=None):
    """Check for the missing-glyph box at the size used on the sheet."""
    try:
        default = ImageFont.load_default(size=size)
    except TypeError:  # Pillow 10.0
        default = ImageFont.load_default()
    if not path and title.isascii():
        return default

    candidates = [path] if path else [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/meiryo.ttc",
    ]
    for candidate in candidates:
        if not path and not Path(candidate).is_file():
            continue
        try:
            font = ImageFont.truetype(str(candidate), size)
        except OSError:
            if path:
                raise ValueError(f"Cannot load font: {path}") from None
            continue
        missing = bytes(font.getmask(chr(0x10FFFF)))
        if all(bytes(font.getmask(c)) != missing for c in set(title) if not c.isspace()):
            return font
        if path:
            default = font
    warnings.warn("Title may contain missing glyphs. Choose a font with --font.", stacklevel=2)
    return default


def card(root, item, width, font_path=None):
    title, duration = item["title"], item["duration"]
    if not title.strip() or not re.fullmatch(r"(?:\d{1,2}:)?\d{1,2}:[0-5]\d", duration):
        raise ValueError("Supply a title and a duration like 3:07")
    height = width * 9 // 16
    result = Image.new("RGB", (width, height + 52), "#101010")
    with Image.open(root / item["image"]) as source:
        picture = ImageOps.exif_transpose(source)
        if picture.width * 9 != picture.height * 16:
            raise ValueError(f"Expected 16:9 image: {item['image']}")
        result.paste(picture.convert("RGB").resize((width, height), Image.Resampling.LANCZOS))
    draw = ImageDraw.Draw(result)
    try:
        badge = ImageFont.load_default(size=12)
    except TypeError:  # Pillow 10.0
        badge = ImageFont.load_default()
    font = title_font(title, 13 if width == 160 else 16, font_path)
    right, bottom = width - 4, height - 4
    left = right - int(badge.getlength(duration)) - 10
    draw.rounded_rectangle((left, bottom - 19, right, bottom), 4, fill="#080808")
    draw.text((left + 5, bottom - 16), duration, font=badge, fill="white")
    for row, line in enumerate(lines(title, font, width - 4)):
        draw.text((1, height + 6 + row * 20), line, font=font, fill="white")
    return result


def review(brief, output, font_path=None):
    if output.suffix.lower() != ".png":
        raise ValueError("Output filename must end in .png")
    data = json.loads(brief.read_text(encoding="utf-8"))
    for group in ("variants", "neighbours"):
        if not isinstance(data, dict) or not isinstance(data.get(group), list):
            raise ValueError(f"Expected a list named {group} in {brief}")
        for index, item in enumerate(data[group]):
            for key in ("image", "title", "duration"):
                if not isinstance(item, dict) or not isinstance(item.get(key), str) or not item[key].strip():
                    raise ValueError(f"{group}[{index}] needs a nonempty {key} string")
    variants, neighbours = data["variants"], data["neighbours"]
    if not 2 <= len(variants) <= 3 or len(neighbours) != 2:
        raise ValueError("Use two or three variants and two neighbours")
    rows = []
    for width in (320, 160):
        left, right = [card(brief.parent, item, width, font_path) for item in neighbours]
        for item in variants:
            rows.append((left, card(brief.parent, item, width, font_path), right))
    sheet = Image.new("RGB", (1024, sum(row[0].height + 16 for row in rows)), "#101010")
    y = 8
    for row in rows:
        x = (sheet.width - 3 * row[0].width - 32) // 2
        for tile in row:
            sheet.paste(tile, (x, y))
            x += tile.width + 16
        y += row[0].height + 16
    with output.open("xb") as stream:
        sheet.save(stream, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("output", type=Path, help="New PNG path")
    parser.add_argument("--font", type=Path, help="Local title font (.ttf, .otf or .ttc)")
    args = parser.parse_args()
    try:
        review(args.brief, args.output, args.font)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
