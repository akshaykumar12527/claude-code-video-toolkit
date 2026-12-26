#!/usr/bin/env python3
"""
AI text-to-image generation using Ideogram 4 (hosted v4 API).

Ideogram 4's strength is best-in-class *in-image text rendering* plus exact color and
layout control — ideal for title cards, thumbnails, and CTAs with baked-in text. That
advantage lives in the model's structured JSON caption format. See the `ideogram4` skill
(.claude/skills/ideogram4/) for how to author captions; Claude is the recommended
"magic prompt" expander.

Backend: Ideogram's hosted v4 API (POST /v1/ideogram-v4/generate). Paid plans include a
commercial license. Needs IDEOGRAM_API_KEY in .env (get a key at developer.ideogram.ai).

Ideogram 4.5 is an opt-in (--model 4.5). The same flags go to its v2 endpoint
(POST /v2/image/generate/ideogram-4-5), also as multipart/form-data. Run live, it renders
JSON captions near-perfectly but adds garbled filler text to plain prompts. Ideogram 4 stays
the default because 4.5 sizes must be multiples of 32 (no exact 1280x720). What differs on 4.5:
  - Both prompt modes fill its single `prompt` field (a --json caption as compact JSON).
  - --speed sets `quality`: FLASH and TURBO -> low, DEFAULT -> medium, QUALITY -> high.
  - --resolution is sent as `size`: 'auto', or WIDTHxHEIGHT with both sides multiples of
    32 and at least 256px, at most 2048x2048 pixels in total, aspect ratio at most 6:1.

Ideogram 4.6 is an opt-in too (--model 4.6), on POST /v2/image/generate/ideogram-4-6 with
the same fields as 4.5. Run live on 2026-12-11 with one caption: it kept a slash, an
underscore and a double dash in a line of small monospace text in four renders of four,
where Ideogram 4 kept the slash in one of three. What differs from 4.5:
  - --resolution takes 'auto' (2K), 'auto_2k', 'auto_4k', or any WIDTHxHEIGHT with both
    sides multiples of 32, at least 256px and at most 8192px, at most 4096x4096 pixels in
    total, aspect ratio at most 6:1. No list of presets. Over 2048x2048 pixels bills as 4K.
  - --speed FLASH is its own tier, very_low at $0.008 an image, up to 2K. A draft for
    layout: its one render got the small text wrong.
Ideogram 4 stays the default for the same reason as with 4.5: no exact 1280x720.

Editing (--edit IMAGE --prompt "instruction") sends an image and an instruction to 4.6's
Precise Edit (POST /v2/image/precise-edit/ideogram-4-6) and saves the same picture with
that one thing changed, at the image's own size. --reference adds images to look at
("the mug from image 2"), --mask limits the change to a region (black = edit, white =
keep). $0.03, $0.06 or $0.22 an edit by --speed for an image up to 2048x2048 pixels.

Two prompt modes (mutually exclusive, mirroring the API's text_prompt vs json_prompt):
  --json    Post a structured JSON caption as json_prompt (recommended for text/layout);
            with --model 4.5 it goes in `prompt`. Claude authors the caption via the
            ideogram4 skill. Pass a file or '-' for stdin.
  --prompt  Post plain text as text_prompt, or `prompt` with --model 4.5 (Ideogram's
            server-side magic prompt expands it).

Examples:
  # Structured caption (recommended) — Claude writes caption.json via the skill
  uv run tools/ideogram4.py --json caption.json --output title.png

  # Caption from stdin
  cat caption.json | uv run tools/ideogram4.py --json - --output title.png

  # Plain prompt (server-side magic prompt)
  uv run tools/ideogram4.py --prompt "Title card: 'AI ENGINEERING REVIEW' bold white on dark" --output title.png

  # Inject brand palette into a JSON caption's style_description.color_palette
  uv run tools/ideogram4.py --json caption.json --brand digital-samba --output cta.png

  # Quality tier + resolution
  uv run tools/ideogram4.py --json caption.json --speed QUALITY --resolution 2048x2048 --output slide.png

  # Ideogram 4.5 (opt-in)
  uv run tools/ideogram4.py --model 4.5 --json caption.json --resolution 1440x2560 --output card.png

  # Ideogram 4.6 (opt-in): small or fiddly text, any size up to 4K, drafts at under a cent
  uv run tools/ideogram4.py --model 4.6 --json caption.json --resolution 2560x1440 --output thumb.png
  uv run tools/ideogram4.py --model 4.6 --json caption.json --resolution auto_4k --output plate.png
  uv run tools/ideogram4.py --model 4.6 --speed FLASH --json caption.json --output draft.png

  # Edit an image by an instruction (Ideogram 4.6 Precise Edit)
  uv run tools/ideogram4.py --edit thumb.png --prompt "Change the tag to read v1.0. Keep everything else." --output thumb-v1.png
  uv run tools/ideogram4.py --edit desk.png --reference mug.png --prompt "Replace the mug with the mug from image 2." --output desk-2.png
  uv run tools/ideogram4.py --edit room.png --mask mask.png --prompt "Change the sofa to deep green velvet." --output room-2.png
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional

from media_spend import record_spend

try:
    import requests
    from dotenv import load_dotenv
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install with: uv sync")
    sys.exit(1)

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))

API_URL = "https://api.ideogram.ai/v1/ideogram-v4/generate"
RENDERING_SPEEDS = ["FLASH", "TURBO", "DEFAULT", "QUALITY"]
# Per-image list price by tier (USD) for cost-awareness logging, from ideogram.ai/pricing
# (API tab, checked 2026-10-12). FLASH has no published price: Ideogram's docs say it is
# "coming soon" for Ideogram 4 and currently returns HTTP 400. It stays selectable.
SPEED_COST = {"TURBO": 0.03, "DEFAULT": 0.06, "QUALITY": 0.10}

# Ideogram 4.5, opt-in via --model 4.5. Sent as multipart/form-data like the v1 call.
MODELS = ["4", "4.5", "4.6"]
DEFAULT_MODEL = "4"
API_URL_45 = "https://api.ideogram.ai/v2/image/generate/ideogram-4-5"
# --speed -> 4.5 `quality`. TURBO, DEFAULT and QUALITY map to low, medium and high at
# the same price as on Ideogram 4. FLASH has no Ideogram 4 price; it maps to low too,
# the cheapest tier text-to-image accepts (4.5's very_low needs source images).
SPEED_TO_QUALITY_45 = {"FLASH": "low", "TURBO": "low", "DEFAULT": "medium", "QUALITY": "high"}
# 4.5 per-image list price by quality (USD, same source); 1K and 2K sizes cost the same.
QUALITY_COST_45 = {"low": 0.03, "medium": 0.06, "high": 0.10}
# Ideogram 4.6, opt-in via --model 4.6. The same fields as 4.5 on its own v2 endpoint.
API_URL_46 = "https://api.ideogram.ai/v2/image/generate/ideogram-4-6"
# 4.6 takes very_low without source images, so FLASH has a tier of its own (up to 2K).
SPEED_TO_QUALITY_46 = {"FLASH": "very_low", "TURBO": "low", "DEFAULT": "medium", "QUALITY": "high"}
# 4.6 per-image list price by quality (USD) at 1K or 2K, and above 2048x2048 pixels (4K),
# for text-to-image, from ideogram.ai/api-pricing (dated 2026-12-10 there, read 2026-12-11).
# very_low renders up to 2K only.
QUALITY_COST_46 = {"very_low": (0.008, None), "low": (0.03, 0.06), "medium": (0.06, 0.12),
                   "high": (0.10, 0.20)}
SIZE_WORDS_46 = ("auto", "auto_2k", "auto_4k")
# Precise Edit on 4.6 (--edit): one image and an instruction, the output the size of the image.
API_URL_EDIT_46 = "https://api.ideogram.ai/v2/image/precise-edit/ideogram-4-6"
# Per edit by quality (USD), for an image up to 2048x2048 pixels and a larger one (same
# source and date). very_low costs the same at any size and returns at most 2K.
EDIT_COST_46 = {"very_low": (0.008, 0.008), "low": (0.03, 0.06), "medium": (0.06, 0.20),
                "high": (0.22, 0.60)}
EDIT_MAX_BYTES = 50 * 1024 * 1024
EDIT_MAX_REFERENCES = 4
EDIT_MAX_REFERENCES_MASKED = 3
EDIT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
PIXELS_2K = 2048 * 2048
PIXELS_4K = 4096 * 4096

# v1 resolution presets that break 4.5's size rules, each with a size that passes. The
# first four keep the exact aspect ratio at twice the size.
SIZE_SUGGESTIONS_45 = {
    "720x1280": "1440x2560", "1280x720": "2560x1440",
    "720x1440": "1440x2880", "1440x720": "2880x1440",
    "1296x3168": "1280x3072", "3168x1296": "3072x1280",
}


def log(msg: str, level: str = "info"):
    """Print formatted log message."""
    colors = {
        "info": "\033[94m",
        "success": "\033[92m",
        "error": "\033[91m",
        "warn": "\033[93m",
        "dim": "\033[90m",
    }
    reset = "\033[0m"
    prefix = {"info": "->", "success": "OK", "error": "!!", "warn": "??", "dim": "  "}
    color = colors.get(level, "")
    print(f"{color}{prefix.get(level, '->')} {msg}{reset}", file=sys.stderr)


def load_brand_palette(brand_name: str) -> list[str]:
    """Load brand.json and return its colors as uppercase #RRGGBB hex strings."""
    workspace = Path(__file__).parent.parent
    brand_path = workspace / "brands" / brand_name / "brand.json"
    if not brand_path.exists():
        log(f"Brand not found: {brand_path}", "warn")
        return []
    try:
        brand = json.loads(brand_path.read_text())
    except (json.JSONDecodeError, OSError) as e:
        log(f"Error reading brand: {e}", "warn")
        return []

    palette: list[str] = []
    for value in (brand.get("colors") or {}).values():
        if isinstance(value, str) and value.startswith("#") and len(value) in (4, 7):
            hx = value.upper()
            if hx not in palette:
                palette.append(hx)
    return palette[:16]  # API caps style palette at 16


def read_caption(source: str) -> dict:
    """Read a JSON caption from a file path or '-' for stdin. Returns the parsed object."""
    raw = sys.stdin.read() if source == "-" else Path(source).read_text()
    caption = json.loads(raw)
    if not isinstance(caption, dict):
        raise ValueError("JSON caption must be an object (got a non-object top level)")
    return caption


def inject_brand_palette(caption: dict, palette: list[str]) -> dict:
    """Merge brand hex colors into the caption's style_description.color_palette.

    Brand colors are prepended (they take priority) and de-duplicated; existing palette
    colors are preserved after them. Capped at the API's 16-color limit.
    """
    if not palette:
        return caption
    style = caption.setdefault("style_description", {})
    existing = style.get("color_palette") or []
    merged = palette + [c for c in existing if c.upper() not in {p.upper() for p in palette}]
    style["color_palette"] = merged[:16]
    return caption


def build_fields_4(
    text_prompt: Optional[str],
    json_prompt: Optional[dict],
    *,
    rendering_speed: str,
    resolution: Optional[str],
    copyright_detection: bool,
) -> dict[str, tuple]:
    """Multipart fields for Ideogram 4 on POST /v1/ideogram-v4/generate (the default)."""
    # Multipart/form-data: send each field as (None, value). json_prompt is serialized
    # compactly with non-ASCII preserved, per the model's caption format.
    fields: dict[str, tuple] = {"rendering_speed": (None, rendering_speed)}
    if text_prompt is not None:
        fields["text_prompt"] = (None, text_prompt)
        log(f"text_prompt: {text_prompt}", "info")
    else:
        caption_str = json.dumps(json_prompt, separators=(",", ":"), ensure_ascii=False)
        fields["json_prompt"] = (None, caption_str)
        hld = json_prompt.get("high_level_description", "")
        log(f"json_prompt: {hld or '(structured caption)'}", "info")
    if resolution:
        fields["resolution"] = (None, resolution)
    if copyright_detection:
        fields["enable_copyright_detection"] = (None, "true")

    if rendering_speed == "FLASH":
        log("Ideogram's docs say FLASH currently returns HTTP 400 for Ideogram 4 ('coming soon'); "
            "TURBO is the cheapest tier that works. Sending FLASH as asked.", "warn")
    cost = SPEED_COST.get(rendering_speed)
    price = f"~${cost:.2f}/image" if cost is not None else "no published price"
    log(f"Speed: {rendering_speed} ({price})  Resolution: {resolution or 'API default'}", "dim")
    return fields


def size_error_45(size: str) -> Optional[str]:
    """Check --resolution against Ideogram 4.5's documented size rules.

    Returns an error message, or None when the size passes. Passing is necessary but not
    sufficient: a text-to-image size must also be one of Ideogram's supported 1K/2K
    presets, which aren't published as a list, so the API can still answer HTTP 400.
    """
    if size == "auto":
        return None
    if size == "source":
        return ("--resolution source needs source images, which this tool doesn't send. "
                "Use 'auto' or WIDTHxHEIGHT.")
    m = re.fullmatch(r"(\d+)x(\d+)", size)
    if not m:
        return f"--resolution must be 'auto' or WIDTHxHEIGHT, e.g. 1440x2560 (got {size!r})."
    w, h = int(m.group(1)), int(m.group(2))
    problems = []
    if w % 32 or h % 32:
        problems.append("both sides must be multiples of 32")
    if min(w, h) < 256:
        problems.append("both sides must be at least 256px")
    if w * h > 2048 * 2048:
        problems.append("at most 2048x2048 pixels in total")
    if max(w, h) > 6 * min(w, h):
        problems.append("aspect ratio at most 6:1")
    if not problems:
        return None
    hint = SIZE_SUGGESTIONS_45.get(size)
    try_size = f"--resolution {hint}" if hint else "a preset such as 1024x1024, 2048x2048 or 1440x2560"
    return f"Ideogram 4.5 can't use --resolution {size} ({'; '.join(problems)}). Try {try_size}, or 'auto'."


def is_4k_46(size: Optional[str]) -> bool:
    """Whether a 4.6 `size` bills and renders at 4K: 'auto_4k', or over 2048x2048 pixels."""
    if size == "auto_4k":
        return True
    m = re.fullmatch(r"(\d+)x(\d+)", size or "")
    return bool(m) and int(m.group(1)) * int(m.group(2)) > PIXELS_2K


def size_error_46(size: str, quality: str) -> Optional[str]:
    """Check --resolution against Ideogram 4.6's documented size rules.

    Returns an error message, or None when the size passes. 4.6 takes any size inside the
    rules, so unlike 4.5 there is no list of presets behind them.
    """
    if size == "source":
        return ("--resolution source needs source images, which this tool doesn't send. "
                "Use 'auto', 'auto_2k', 'auto_4k' or WIDTHxHEIGHT.")
    m = re.fullmatch(r"(\d+)x(\d+)", size)
    if size not in SIZE_WORDS_46 and not m:
        return ("--resolution must be 'auto', 'auto_2k', 'auto_4k' or WIDTHxHEIGHT, "
                f"e.g. 2560x1440 (got {size!r}).")
    if quality == "very_low" and is_4k_46(size):
        return (f"Ideogram 4.6 renders --speed FLASH (very_low) up to 2048x2048 pixels in total, "
                f"so it can't use --resolution {size}. Use --speed TURBO or higher, or a smaller size.")
    if not m:
        return None
    w, h = int(m.group(1)), int(m.group(2))
    problems = []
    if w % 32 or h % 32:
        problems.append("both sides must be multiples of 32")
    if min(w, h) < 256:
        problems.append("both sides must be at least 256px")
    if max(w, h) > 8192:
        problems.append("each side at most 8192px")
    if w * h > PIXELS_4K:
        problems.append("at most 4096x4096 pixels in total")
    if max(w, h) > 6 * min(w, h):
        problems.append("aspect ratio at most 6:1")
    if not problems:
        return None
    hint = SIZE_SUGGESTIONS_45.get(size)
    try_size = f"--resolution {hint}" if hint else "a size such as 1920x1088, 2560x1440 or 1440x2560"
    return f"Ideogram 4.6 can't use --resolution {size} ({'; '.join(problems)}). Try {try_size}, or 'auto'."


def cost_46(quality: str, size: Optional[str]) -> float:
    """List price of one 4.6 text-to-image at this quality and size."""
    base, at_4k = QUALITY_COST_46[quality]
    return at_4k if at_4k is not None and is_4k_46(size) else base


def build_fields_46(
    text_prompt: Optional[str],
    json_prompt: Optional[dict],
    *,
    rendering_speed: str,
    resolution: Optional[str],
    copyright_detection: bool,
) -> dict[str, tuple]:
    """Multipart fields for Ideogram 4.6 on POST /v2/image/generate/ideogram-4-6 (opt-in).

    The same fields as 4.5: one `prompt` for plain text or an Ideogram 4 JSON caption,
    `quality` and `size`. What differs is what they accept (see the module docstring).
    """
    if text_prompt is not None:
        prompt = text_prompt
        log(f"prompt: {text_prompt}", "info")
    else:
        prompt = json.dumps(json_prompt, separators=(",", ":"), ensure_ascii=False)
        hld = json_prompt.get("high_level_description", "")
        log(f"prompt (JSON caption): {hld or '(structured caption)'}", "info")
    quality = SPEED_TO_QUALITY_46[rendering_speed]
    fields: dict[str, tuple] = {"prompt": (None, prompt), "quality": (None, quality)}
    if resolution:
        fields["size"] = (None, resolution)
    if copyright_detection:
        fields["enable_copyright_detection"] = (None, "true")

    log(f"Quality: {quality} (from --speed {rendering_speed}, ~${cost_46(quality, resolution):.3g}/image)"
        f"  Size: {resolution or 'API default (auto, 2K)'}", "dim")
    return fields


def build_fields_45(
    text_prompt: Optional[str],
    json_prompt: Optional[dict],
    *,
    rendering_speed: str,
    resolution: Optional[str],
    copyright_detection: bool,
) -> dict[str, tuple]:
    """Multipart fields for Ideogram 4.5 on POST /v2/image/generate/ideogram-4-5 (opt-in).

    v2 has one `prompt` field for plain text or a JSON caption (4.5 reads the Ideogram 4
    caption format). Values go as (None, str) `files=` entries, as in the v1 call, because
    requests sends `data=` on its own as form-urlencoded rather than multipart.
    """
    if text_prompt is not None:
        prompt = text_prompt
        log(f"prompt: {text_prompt}", "info")
    else:
        prompt = json.dumps(json_prompt, separators=(",", ":"), ensure_ascii=False)
        hld = json_prompt.get("high_level_description", "")
        log(f"prompt (JSON caption): {hld or '(structured caption)'}", "info")
    quality = SPEED_TO_QUALITY_45[rendering_speed]
    fields: dict[str, tuple] = {"prompt": (None, prompt), "quality": (None, quality)}
    if resolution:
        fields["size"] = (None, resolution)
    if copyright_detection:
        fields["enable_copyright_detection"] = (None, "true")

    cost = QUALITY_COST_45[quality]
    log(f"Quality: {quality} (from --speed {rendering_speed}, ~${cost:.2f}/image)"
        f"  Size: {resolution or 'API default (auto)'}", "dim")
    return fields


def image_size(path: str) -> tuple[int, int]:
    """Width and height of an image file."""
    from PIL import Image
    with Image.open(path) as im:
        return im.size


def edit_errors(image: str, references: list[str], mask: Optional[str]) -> list[str]:
    """What is wrong with the files of an edit, by Ideogram's documented rules. Empty when fine."""
    problems = []
    for label, path in [("--edit", image), *(("--reference", r) for r in references),
                        *([("--mask", mask)] if mask else [])]:
        f = Path(path)
        if not f.is_file():
            problems.append(f"{label} {path}: no such file")
        elif f.suffix.lower() not in EDIT_TYPES:
            problems.append(f"{label} {path}: must be a PNG, JPEG or WebP")
        elif f.stat().st_size > EDIT_MAX_BYTES:
            problems.append(f"{label} {path}: over 50 MB")
    most = EDIT_MAX_REFERENCES_MASKED if mask else EDIT_MAX_REFERENCES
    if len(references) > most:
        problems.append(f"at most {most} --reference images{' with a mask' if mask else ''} (got {len(references)})")
    if problems:
        return problems
    width, height = image_size(image)
    if max(width, height) > 8192:
        problems.append(f"--edit {image}: {width}x{height}, a side is over 8192px")
    if mask:
        from PIL import Image
        with Image.open(mask) as im:
            if im.size != (width, height):
                problems.append(f"--mask is {im.size[0]}x{im.size[1]} and the image {width}x{height}: "
                                f"they must be the same size")
            low, high = im.convert("L").getextrema()
            if low > 127 or high < 128:
                problems.append("--mask must have both black (the part to edit) and white (the part to keep)")
    return problems


def edit_cost_46(quality: str, width: int, height: int) -> float:
    """List price of one 4.6 edit of an image this size."""
    base, large = EDIT_COST_46[quality]
    return large if width * height > PIXELS_2K else base


def edit(
    api_key: str,
    *,
    image: str,
    instruction: str,
    output_path: str,
    references: Optional[list[str]] = None,
    mask: Optional[str] = None,
    rendering_speed: str = "DEFAULT",
    copyright_detection: bool = False,
    timeout: int = 300,
) -> Optional[str]:
    """Edit `image` by an instruction with Ideogram 4.6 Precise Edit, and download the result.

    The output is the size of the image. `references` are looked at and never edited
    (name them in the instruction as "image 2", "image 3"). In a `mask`, black is the part
    to edit and white the part to keep. Returns the output path, or None on failure.
    """
    references = references or []
    problems = edit_errors(image, references, mask)
    if problems:
        for problem in problems:
            log(problem, "error")
        return None

    quality = SPEED_TO_QUALITY_46[rendering_speed]
    width, height = image_size(image)
    rate = edit_cost_46(quality, width, height)

    def part(path: str) -> tuple:
        f = Path(path)
        return (f.name, f.read_bytes(), EDIT_TYPES[f.suffix.lower()])

    # A list, not a dict: reference_images repeats.
    fields: list[tuple] = [("prompt", (None, instruction)), ("quality", (None, quality)),
                           ("image", part(image))]
    fields += [("reference_images", part(r)) for r in references]
    if mask:
        fields.append(("mask", part(mask)))
    if copyright_detection:
        fields.append(("enable_copyright_detection", (None, "true")))

    log(f"edit: {instruction}", "info")
    log(f"Image: {image} ({width}x{height})"
        f"{'  References: ' + str(len(references)) if references else ''}{'  Mask: ' + mask if mask else ''}", "dim")
    note = ""
    if quality == "very_low" and width * height > PIXELS_2K:
        note = "; very_low returns at most 2K, so this image comes back smaller"
    log(f"Quality: {quality} (from --speed {rendering_speed}, ~${rate:.3g}/edit{note})", "dim")
    return send(API_URL_EDIT_46, api_key, fields, output_path=output_path, timeout=timeout,
                model="4.6", rate=rate, unit="edits")


def generate(
    api_key: str,
    *,
    text_prompt: Optional[str] = None,
    json_prompt: Optional[dict] = None,
    output_path: str,
    rendering_speed: str = "DEFAULT",
    resolution: Optional[str] = None,
    copyright_detection: bool = False,
    timeout: int = 300,
    model: str = DEFAULT_MODEL,
) -> Optional[str]:
    """Call the Ideogram generate endpoint for `model` and download the result.

    Exactly one of text_prompt / json_prompt must be provided. Returns the output path
    on success, None on failure.
    """
    if (text_prompt is None) == (json_prompt is None):
        log("Provide exactly one of text_prompt / json_prompt.", "error")
        return None

    if model == "4.6":
        api_url, build_fields = API_URL_46, build_fields_46
    elif model == "4.5":
        api_url, build_fields = API_URL_45, build_fields_45
    else:
        api_url, build_fields = API_URL, build_fields_4
    fields = build_fields(
        text_prompt,
        json_prompt,
        rendering_speed=rendering_speed,
        resolution=resolution,
        copyright_detection=copyright_detection,
    )

    if model == "4.6":
        rate = cost_46(SPEED_TO_QUALITY_46[rendering_speed], resolution)
    elif model == "4.5":
        rate = QUALITY_COST_45[SPEED_TO_QUALITY_45[rendering_speed]]
    else:
        rate = SPEED_COST.get(rendering_speed)
    return send(api_url, api_key, fields, output_path=output_path, timeout=timeout, model=model, rate=rate)


def send(api_url: str, api_key: str, fields, *, output_path: str, timeout: int, model: str,
         rate: Optional[float], unit: str = "images") -> Optional[str]:
    """Post multipart `fields` to an Ideogram endpoint, record the spend and save the images."""
    try:
        response = requests.post(
            api_url,
            headers={"Api-Key": api_key},
            files=fields,
            timeout=timeout,
        )
    except requests.exceptions.Timeout:
        log(f"Request timed out ({timeout}s)", "error")
        return None
    except requests.exceptions.RequestException as e:
        log(f"Request failed: {e}", "error")
        return None

    if response.status_code != 200:
        log(f"API returned HTTP {response.status_code}: {response.text[:500]}", "error")
        return None

    try:
        result = response.json()
    except json.JSONDecodeError:
        log("Invalid JSON response from API", "error")
        return None

    images = result.get("data") or []
    urls = [img.get("url") for img in images if isinstance(img, dict) and img.get("url")]
    if not urls:
        log(f"No image URL in response: {json.dumps(result)[:500]}", "error")
        return None

    record_spend("ideogram4.py", "ideogram", unit, len(urls), model=model,
                 cost_usd=len(urls) * rate if rate is not None else None)

    # Download. If multiple images came back, suffix _2, _3, ...
    out = Path(output_path)
    saved: list[str] = []
    for i, url in enumerate(urls):
        target = out if i == 0 else out.with_name(f"{out.stem}_{i + 1}{out.suffix}")
        try:
            img_resp = requests.get(url, timeout=timeout)
            img_resp.raise_for_status()
            target.write_bytes(img_resp.content)
        except requests.exceptions.RequestException as e:
            log(f"Download failed for {url}: {e}", "error")
            continue
        saved.append(str(target))
        meta = images[i]
        log(
            f"Saved: {target} ({len(img_resp.content) // 1024} KB)"
            f"{'  seed=' + str(meta.get('seed')) if meta.get('seed') is not None else ''}"
            f"{'  safe=' + str(meta.get('is_image_safe')) if 'is_image_safe' in meta else ''}",
            "success",
        )

    if not saved:
        return None

    if sys.platform == "darwin":
        import subprocess
        subprocess.run(["open", saved[0]], check=False)

    return saved[0]


def main():
    parser = argparse.ArgumentParser(
        description="Ideogram text-to-image with legible in-image text, and image editing by instruction (--edit).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --json caption.json --output title.png
  cat caption.json | %(prog)s --json - --output title.png
  %(prog)s --prompt "Title card: 'SHIP FASTER' bold" --output thumb.png
  %(prog)s --json caption.json --brand digital-samba --speed QUALITY --output cta.png
  %(prog)s --model 4.5 --json caption.json --resolution 1440x2560 --output card.png

Authoring captions: see the `ideogram4` skill (.claude/skills/ideogram4/). The --json path
posts the caption as the API's json_prompt (no server-side magic prompt — Claude is the expander).
With --model 4.5 it goes in `prompt`: a valid caption skips magic prompt, an invalid one
is rewritten by it.

--model 4.5 is an opt-in (use it with --json; plain prompts gain filler text). It posts multipart to
/v2/image/generate/ideogram-4-5 with the caption or text in `prompt`, --speed as `quality`
(FLASH and TURBO -> low, DEFAULT -> medium, QUALITY -> high) and --resolution as `size`.

--model 4.6 is an opt-in on /v2/image/generate/ideogram-4-6 with the same fields. It takes any
size in multiples of 32 up to 4096x4096 pixels in total ('auto_4k' for a 4K render), and
--speed FLASH is a draft tier of its own (very_low, $0.008 an image, up to 2K).
        """,
    )

    parser.add_argument("--edit", metavar="IMAGE",
                        help="Edit this image by the instruction in --prompt (Ideogram 4.6 Precise Edit). "
                             "The output is the size of the image")
    parser.add_argument("--reference", metavar="IMAGE", action="append", default=[],
                        help="With --edit: an image to look at, never edited; repeat for up to 4 (3 with "
                             "--mask). Name them in the instruction as 'image 2', 'image 3'")
    parser.add_argument("--mask", metavar="IMAGE",
                        help="With --edit: black where the edit may happen, white where the image is kept; "
                             "the same size as the image")
    prompt_group = parser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument(
        "--json", dest="json_src", metavar="FILE",
        help="Structured JSON caption file (or '-' for stdin), posted as json_prompt "
             "(Ideogram 4) or as prompt (--model 4.5)",
    )
    prompt_group.add_argument(
        "--prompt", "-p",
        help="Plain text prompt, posted as text_prompt (Ideogram 4) or prompt "
             "(--model 4.5); server-side magic prompt expands it",
    )

    parser.add_argument("--output", "-o", required=True, help="Output PNG path")
    parser.add_argument("--brand", help="Brand name — inject brands/<name>/brand.json colors into the caption palette (JSON mode)")
    parser.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL,
                        help="Ideogram model: 4 (default), or 4.5 or 4.6 (opt-in, v2 API; use with --json)")
    parser.add_argument("--speed", choices=RENDERING_SPEEDS, default="DEFAULT",
                        help="Rendering speed / quality tier (default: DEFAULT). With --model 4.5 it sets "
                             "quality: FLASH and TURBO -> low, DEFAULT -> medium, QUALITY -> high. "
                             "With --model 4.6, FLASH -> very_low (a draft tier, up to 2K)")
    parser.add_argument("--resolution", help="Resolution e.g. 2048x2048 (omit for API default; see Ideogram docs for valid values). "
                        "With --model 4.5: 'auto' or WIDTHxHEIGHT, both sides multiples of 32 and at least 256, "
                        "at most 2048x2048 pixels in total, aspect ratio at most 6:1. "
                        "With --model 4.6: 'auto', 'auto_2k', 'auto_4k' or WIDTHxHEIGHT, both sides multiples "
                        "of 32, at most 4096x4096 pixels in total")
    parser.add_argument("--copyright-detection", action="store_true",
                        help="Enable Ideogram's copyright detection")
    parser.add_argument("--timeout", type=int, default=300, help="Request timeout seconds (default: 300)")
    parser.add_argument("--json-out", action="store_true", help="Emit a machine-readable result line to stdout")

    args = parser.parse_args()

    if args.edit:
        if args.model not in (DEFAULT_MODEL, "4.6"):
            parser.error("--edit runs on Ideogram 4.6; leave --model out or pass --model 4.6")
        args.model = "4.6"
        if args.prompt is None:
            parser.error("--edit takes its instruction from --prompt, e.g. --prompt \"Remove the mug\"")
        if args.resolution:
            parser.error("--edit returns the size of the image, so it takes no --resolution")
        if args.brand:
            parser.error("--brand fills a JSON caption's palette and has nothing to fill in an edit; "
                         "name the colours in the instruction")
    elif args.reference or args.mask:
        parser.error("--reference and --mask go with --edit")
    if args.model == "4.5" and args.resolution:
        size_err = size_error_45(args.resolution)
        if size_err:
            parser.error(size_err)
    if args.model == "4.6" and args.resolution:
        size_err = size_error_46(args.resolution, SPEED_TO_QUALITY_46[args.speed])
        if size_err:
            parser.error(size_err)

    from config import get_ideogram_api_key
    api_key = get_ideogram_api_key()
    if not api_key:
        log("IDEOGRAM_API_KEY not set.", "error")
        log("Get a key at https://developer.ideogram.ai/ then: echo 'IDEOGRAM_API_KEY=your_key' >> .env", "info")
        sys.exit(1)

    text_prompt = None
    json_prompt = None
    if args.json_src is not None:
        try:
            json_prompt = read_caption(args.json_src)
        except (json.JSONDecodeError, OSError, ValueError) as e:
            log(f"Could not read JSON caption: {e}", "error")
            sys.exit(1)
        if args.brand:
            palette = load_brand_palette(args.brand)
            if palette:
                json_prompt = inject_brand_palette(json_prompt, palette)
                log(f"Brand palette: {', '.join(palette)}", "dim")
    else:
        text_prompt = args.prompt
        if args.brand:
            log("--brand only applies in --json mode (no palette field in plain text). Ignoring.", "warn")

    if args.edit:
        print(file=sys.stderr)
        log("Ideogram 4.6 Precise Edit (hosted v2 API)", "info")
        result = edit(api_key, image=args.edit, instruction=args.prompt, output_path=args.output,
                      references=args.reference, mask=args.mask, rendering_speed=args.speed,
                      copyright_detection=args.copyright_detection, timeout=args.timeout)
        if args.json_out:
            print(json.dumps({"success": result is not None, "output": result}))
        sys.exit(0 if result else 1)

    print(file=sys.stderr)
    if args.model == "4.6":
        log("Ideogram 4.6 (hosted v2 API, opt-in)", "info")
    elif args.model == "4.5":
        log("Ideogram 4.5 (hosted v2 API, opt-in)", "info")
    else:
        log("Ideogram 4 (hosted v4 API)", "info")

    result = generate(
        api_key,
        text_prompt=text_prompt,
        json_prompt=json_prompt,
        output_path=args.output,
        rendering_speed=args.speed,
        resolution=args.resolution,
        copyright_detection=args.copyright_detection,
        timeout=args.timeout,
        model=args.model,
    )

    if args.json_out:
        print(json.dumps({"success": result is not None, "output": result}))

    sys.exit(0 if result else 1)


if __name__ == "__main__":
    main()
