"""Subtitles burned into a cut-down as plates: one rounded plate behind each line.

Used by cutdown.py --subtitles. The subtitle file belongs to the source video, so its
times are on the source timeline; `map_cues` carries them through the segments onto
the timeline of the finished cut-down. `write_plates` draws every cue once with Pillow
and writes an ffconcat list, which ffmpeg reads as a single input and lays over the
frame. That needs neither the subtitles nor the ass filter, which many ffmpeg builds
leave out.
"""
from __future__ import annotations

import html
import platform
import re
from dataclasses import dataclass
from pathlib import Path

TIME = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})\s*-->\s*(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")
# A tag is a name straight after the bracket, or a WebVTT time inside a cue (<00:00:01.200>, as YouTube's
# automatic captions have); "a < b and c > d" is prose and is kept
TAG = re.compile(r"</?[A-Za-z][^<>]*>|<\d[\d:.]*>|\{\\[^}]*\}")
# A cue starts at a line that is a time range (WebVTT may put settings after it), not at one that mentions one
CUE_LINE = re.compile(r"^\s*" + TIME.pattern + r"(?:\s+[\w:%,.-]+)*\s*$")

# A piece of a cue left by a cut is dropped below this length, unless it is the whole cue
SHORTEST_PIECE = 0.3
# Drawn at this multiple and scaled down, so the plate corners are smooth
OVERSAMPLE = 3
SMALLEST_SIZE = 20
MAX_LINES = 4

FONTS = {
    "Darwin": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"],
    "Linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "Windows": ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"],
}


@dataclass
class Cue:
    start: float
    end: float
    text: str
    # the share of the source cue this one shows: a cue a cut runs through is in pieces
    part: tuple = (0.0, 1.0)


def _seconds(hours, minutes, seconds, fraction) -> float:
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(fraction.ljust(3, "0")) / 1000


def read_text(path: Path) -> str:
    """The file as text. UTF-8 is what subtitle tools write; a UTF-16 file is known by its
    mark, and anything else is refused with what to do about it."""
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{path} is not UTF-8: save it as UTF-8 and run again "
                         f"(the export or save-as setting of the tool that wrote it)") from None


def read_cues(path: Path) -> list[Cue]:
    """Cues from an SRT or WebVTT file, in order of their start. Numbers, the header,
    cue settings and markup are dropped, and the lines of a cue are joined: the frame
    of a cut-down is narrower than the one the file was wrapped for.

    A cue starts at each line with a time range and runs to the next blank line or the
    next time range, so a file whose blank lines hold a space, or that has none between
    its cues, reads the same as a tidy one."""
    lines = read_text(path).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    starts = [i for i, line in enumerate(lines) if CUE_LINE.match(line)]
    # only a file whose cues are numbered has a number to take off the end of a cue that no blank line closes
    numbered = bool(starts) and starts[0] > 0 and lines[starts[0] - 1].strip().isdigit()
    cues: list[Cue] = []
    for at, following in zip(starts, [*starts[1:], len(lines)]):
        body_lines = []
        for line in lines[at + 1:following]:
            if not line.strip():
                break
            body_lines.append(line)
        # with no blank line before the next cue, its number is the last line here
        if numbered and following < len(lines) and len(body_lines) == following - at - 1 and body_lines and body_lines[-1].strip().isdigit():
            body_lines.pop()
        parts = TIME.search(lines[at]).groups()
        start, end = _seconds(*parts[:4]), _seconds(*parts[4:])
        body = " ".join(html.unescape(TAG.sub("", line)).strip() for line in body_lines)
        body = " ".join(body.split())
        if body and end > start:
            cues.append(Cue(start, end, body))
    if not cues:
        raise ValueError(f"no subtitle cues found in {path}")
    return sorted(cues, key=lambda cue: cue.start)


def map_cues(cues: list[Cue], ranges: list[tuple[float, float]]) -> tuple[list[Cue], int]:
    """Cues on the timeline of the cut-down, and how many fell outside it.

    `ranges` are the kept source ranges in the order they are joined. A cue that a cut
    runs through is shown for the part that is kept; a part too short to read is dropped.
    """
    mapped: list[Cue] = []
    shown: set[int] = set()
    offset = 0.0
    for start, end in ranges:
        for number, cue in enumerate(cues):
            a, b = max(cue.start, start), min(cue.end, end)
            whole = a == cue.start and b == cue.end
            if b - a <= 0 or (b - a < SHORTEST_PIECE and not whole):
                continue
            length = cue.end - cue.start
            mapped.append(Cue(a - start + offset, b - start + offset, cue.text,
                              ((a - cue.start) / length, (b - cue.start) / length)))
            shown.add(number)
        offset += end - start
    mapped.sort(key=lambda cue: cue.start)
    # Ranges that overlap in the source can put two cues on screen at once: the later one wins
    for cue, following in zip(mapped, mapped[1:]):
        cue.end = min(cue.end, following.start)
    return [cue for cue in mapped if cue.end > cue.start], len(cues) - len(shown)


def load_font(path: str | None, size: int):
    """The font at a size, and whether it is one that was found rather than Pillow's own."""
    from PIL import ImageFont
    if path:
        return ImageFont.truetype(path, size), True
    for candidate in FONTS.get(platform.system(), []):
        try:
            return ImageFont.truetype(candidate, size), True
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size), False   # Pillow 10.1 and later: scalable
    except TypeError:
        return ImageFont.load_default(), False


def wrap(words: list[str], measure, room: float) -> list[str] | None:
    """The fewest lines of at most `room` that hold the words, the longest of them as
    short as it can be. None when they do not fit in MAX_LINES."""
    widths = {}

    def width(start: int, end: int) -> float:
        if (start, end) not in widths:
            widths[start, end] = measure(" ".join(words[start:end]))
        return widths[start, end]

    def best(start: int, lines: int) -> tuple[float, list[int]] | None:
        """Longest line and the cuts for words[start:] on exactly `lines` lines."""
        if lines == 1:
            return (width(start, len(words)), []) if width(start, len(words)) <= room else None
        found = None
        for cut in range(start + 1, len(words) - lines + 2):
            if width(start, cut) > room:
                break
            rest = best(cut, lines - 1)
            if rest is None:
                continue
            longest = max(width(start, cut), rest[0])
            if found is None or longest < found[0]:
                found = (longest, [cut, *rest[1]])
        return found

    for lines in range(1, min(MAX_LINES, len(words)) + 1):
        result = best(0, lines)
        if result is not None:
            edges = [0, *result[1], len(words)]
            return [" ".join(words[a:b]) for a, b in zip(edges, edges[1:])]
    return None


def pages(words: list[str], measure, room: float) -> list[list[str]]:
    """A cue too long for MAX_LINES as several, each the most words that still wrap: the
    lines of each. Every word fits the room (the caller has set the size so)."""
    out, start = [], 0
    while start < len(words):
        end, lines = start + 1, [words[start]]
        # the longest run from here that wraps; a run one word longer never wraps where a shorter one fails
        lo, hi = start + 1, len(words)
        while lo <= hi:
            mid = (lo + hi) // 2
            got = wrap(words[start:mid], measure, room)
            if got:
                end, lines, lo = mid, got, mid + 1
            else:
                hi = mid - 1
        out.append(lines)
        start = end
    return out


def layout(cues: list[Cue], font_path: str | None, size: int, width: int, margin: int):
    """One size for the whole cut-down: the largest, from `size` down, at which the longest
    word fits between the margins of a frame `width` wide. A cue with more words than
    MAX_LINES hold at that size is shown as several, one after another, so one long cue
    does not set every subtitle small. Returns the font, the size, whether the font was
    found, and for each text its pages (each a list of lines)."""
    from PIL import Image, ImageDraw
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    texts = list(dict.fromkeys(cue.text for cue in cues))
    words = {word for text in texts for word in text.split()}
    while True:
        font, found = load_font(font_path, size * OVERSAMPLE)
        room = width - 2 * margin - 2 * round(size * .5)

        def measure(text: str) -> float:
            return probe.textlength(text, font=font) / OVERSAMPLE

        if size <= SMALLEST_SIZE or all(measure(word) <= room for word in words):
            break
        size -= 2
    laid = {}
    for text in texts:
        fitted = wrap(text.split(), measure, room)
        # a word wider than the frame at the smallest size gets a line of its own and is cropped
        laid[text] = [fitted] if fitted else pages(text.split(), measure, max(room, max(measure(w) for w in text.split())))
    return font, size, found, laid


def missing(font, cues: list[Cue]) -> str:
    """The characters of the cues that the font has no glyph for (it draws its empty box in their place)."""
    try:
        box = bytes(font.getmask("\U0010FFFF"))
    except Exception:
        return ""
    if not box:
        return ""
    seen = sorted({ch for cue in cues for ch in cue.text if not ch.isspace()})
    return "".join(ch for ch in seen if ord(ch) > 0x7E and bytes(font.getmask(ch)) == box)


def draw_plates(lines: list[str], font, size: int, colour: tuple, plate: tuple, opacity: float):
    """One cue as an RGBA image cropped to its plates, each line on a plate of its own
    so that a short line does not leave a wide bar."""
    from PIL import Image, ImageDraw
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    pad_x, pad_y, gap = round(size * .5), round(size * .22), round(size * .16)
    # Line height from the font's metrics and not from the text, or a line without
    # descenders sits lower than one with them
    ascent, descent = font.getmetrics()
    plate_h = round((ascent + descent) / OVERSAMPLE) + 2 * pad_y
    widths = [round(probe.textlength(line, font=font) / OVERSAMPLE + .5) + 2 * pad_x for line in lines]
    block_w, block_h = max(widths), len(lines) * plate_h + (len(lines) - 1) * gap
    image = Image.new("RGBA", (block_w * OVERSAMPLE, block_h * OVERSAMPLE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for row, (line, width) in enumerate(zip(lines, widths)):
        x, y = (block_w - width) // 2 * OVERSAMPLE, row * (plate_h + gap) * OVERSAMPLE
        draw.rounded_rectangle([x, y, x + width * OVERSAMPLE - 1, y + plate_h * OVERSAMPLE - 1],
                               radius=round(plate_h * .22) * OVERSAMPLE,
                               fill=(*plate, round(255 * opacity)))
        draw.text((x + pad_x * OVERSAMPLE, y + pad_y * OVERSAMPLE), line, font=font, fill=(*colour, 255))
    return image.resize((block_w, block_h), Image.LANCZOS)


def write_plates(folder: Path, cues: list[Cue], total: float, width: int, *, font_path: str | None,
                 size: int, margin: int, colour: tuple, plate: tuple, opacity: float) -> dict:
    """Draw the cues into `folder` and write subtitles.ffconcat beside them.

    Every image is a strip of the same size, the width of the frame and the height of
    the tallest cue, with the plates at its bottom: the concat demuxer wants one size,
    and one overlay at a fixed place then sets every cue on the same baseline.
    """
    from PIL import Image
    font, used, found, laid = layout(cues, font_path, size, width, margin)
    images = {(text, page): draw_plates(lines, font, used, colour, plate, opacity)
              for text, text_pages in laid.items() for page, lines in enumerate(text_pages)}
    height = max(image.height for image in images.values())
    height += height % 2
    Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(folder / "sub-blank.png")
    names = {}
    for number, (key, image) in enumerate(images.items()):
        strip = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        image = image.crop((0, 0, min(image.width, width), image.height))
        strip.alpha_composite(image, ((width - image.width) // 2, height - image.height))
        names[key] = f"sub-{number:04d}.png"
        strip.save(folder / names[key])

    # Whole milliseconds from here on: the list holds durations, and rounding each one
    # on its own would let the cues drift from their times over a long cut-down
    entries, clock = [], 0.0
    for cue in cues:
        start, end = round(min(cue.start, total), 3), round(min(cue.end, total), 3)
        if end - start <= 0:
            continue
        if start > clock:
            entries.append(("sub-blank.png", start - clock))
        # a cue of several pages shares its time between them by their length; a piece of a cue that a cut
        # ran through shows the pages of its own share, so the words stay near where they are said
        text_pages = laid[cue.text]
        weights = [sum(len(line) for line in lines) for lines in text_pages]
        marks = [sum(weights[:i]) / sum(weights) for i in range(len(weights) + 1)]
        f0, f1 = cue.part if cue.part[1] > cue.part[0] else (0.0, 1.0)
        for page, (p0, p1) in enumerate(zip(marks, marks[1:])):
            lo, hi = max(p0, f0), min(p1, f1)
            if hi <= lo:
                continue
            a = round(start + (lo - f0) / (f1 - f0) * (end - start), 3)
            b = round(start + (hi - f0) / (f1 - f0) * (end - start), 3)
            if b - a > 0:
                entries.append((names[cue.text, page], b - a))
        clock = end
    # The frame after the last cue is clear, and stays: the overlay repeats the last image
    entries.append(("sub-blank.png", max(total - clock, 0.04)))
    listing = ["ffconcat version 1.0"]
    for name, duration in entries:
        listing += [f"file {name}", f"duration {duration:.3f}"]
    listing.append("file sub-blank.png")
    (folder / "subtitles.ffconcat").write_text("\n".join(listing) + "\n", encoding="utf-8")
    return {"size": used, "height": height, "font_found": found,
            "lines": max(len(lines) for text_pages in laid.values() for lines in text_pages),
            "paged": sum(1 for text_pages in laid.values() if len(text_pages) > 1),
            "missing": missing(font, cues)}
