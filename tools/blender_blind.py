"""Make unlabelled A/B comparisons for a visual review and count recorded decisions.

    uv run tools/blender_blind.py make pairs.json scratch/round
    uv run tools/blender_blind.py score scratch/round

Show the reviewer only the review directory. Keep the key and final report private.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile
import uuid

from PIL import Image, ImageDraw, ImageFont


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _label(value):
    return isinstance(value, str) and bool(value.strip())


def _picture(path, size, crop):
    with Image.open(path) as source:
        if source.format != "PNG" or source.mode not in ("RGB", "RGBA") or source.is_animated:
            raise ValueError("Use still RGB or RGBA PNGs")
        if source.getexif().get(274, 1) != 1:
            raise ValueError("Apply the orientation before comparing the pictures")
        if size is not None and source.size != size:
            raise ValueError("Match the original picture dimensions within each comparison")
        if "transparency" in source.info or (source.mode == "RGBA" and source.getextrema()[3][0] != 255):
            raise ValueError("Composite both versions against the same background")
        size = source.size
        if crop is not None:
            if not (
                isinstance(crop, list)
                and len(crop) == 4
                and all(type(n) is int for n in crop)
                and 0 <= crop[0] < crop[2] <= size[0]
                and 0 <= crop[1] < crop[3] <= size[1]
            ):
                raise ValueError("Keep the crop inside the original picture")
            source = source.crop(crop)
        return source.convert("RGB"), size


def _plate(pair, root, order):
    """Use one independent draw per subject. Keep every view on its assigned side."""
    views = [pair.get(k) for k in order]
    if not all(isinstance(v, list) and 1 <= len(v) <= 3 and all(map(_label, v)) for v in views) or len(
        views[0]
    ) != len(views[1]):
        raise ValueError("Supply the same one to three views on both sides")
    size = None
    sheet = None
    for side, paths in enumerate(views):
        for row, name in enumerate(paths):
            image, size = _picture(root / name, size, pair.get("crop"))
            w, h = image.size
            if sheet is None:
                col_width = max(28, w)
                text_size = min(48, max(18, w // 22))
                top = text_size + 18
                try:
                    font = ImageFont.load_default(size=text_size)
                except TypeError:  # Pillow 10.0
                    font = ImageFont.load_default()
                sheet = Image.new("RGB", (2 * col_width + 12, len(paths) * (h + 4) + top), (30, 31, 34))
                pen = ImageDraw.Draw(sheet)
                for col, label in enumerate("AB"):
                    pen.text(
                        (4 + col_width // 2 + col * (col_width + 4), top // 2),
                        label,
                        anchor="mm",
                        fill="white",
                        font=font,
                    )
            sheet.paste(image, (4 + side * (col_width + 4) + (col_width - w) // 2, top + row * (h + 4)))
    return sheet


def make(manifest, directory):
    """Stage the plates before creating the destination. Never reuse an earlier key."""
    pairs = json.loads(manifest.read_text(encoding="utf-8"))
    fields = {"id", "first", "second", "crop"}
    if (
        not isinstance(pairs, list)
        or not pairs
        or not all(isinstance(p, dict) and set(p) <= fields and _label(p.get("id")) for p in pairs)
    ):
        raise ValueError("Supply an array of comparisons with id, first, second and optional crop")
    if len(set(p["id"] for p in pairs)) != len(pairs):
        raise ValueError("Give each comparison a different id")
    if directory.exists():
        raise FileExistsError("Choose a new directory for the review")
    directory.parent.mkdir(parents=True, exist_ok=True)
    rng = random.SystemRandom()
    rng.shuffle(pairs)
    key = []
    votes = []
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        staging = Path(temp)
        plates = staging / "review"
        plates.mkdir()
        for i, pair in enumerate(pairs, 1):
            order = rng.sample(["first", "second"], 2)
            pic = plates / f"{i:04d}.png"
            _plate(pair, manifest.parent, order).save(pic)
            stamp = {"picture": pic.name, "ticket": uuid.uuid4().hex}
            key.append(dict(stamp, id=pair["id"], order=order, sha256=_digest(pic)))
            votes.append(dict(stamp, worse="", confidence="", cue=""))
        (plates / "votes.json").write_text(json.dumps(votes, indent=2) + "\n", encoding="utf-8")
        (staging / "key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
        directory.mkdir()
        (staging / "key.json").replace(directory / "key.json")
        plates.replace(directory / "review")
    return directory / "review"


def score(directory, votes=None):
    """Report the other candidate when the reviewer names the worse side."""
    plates = directory / "review"
    key = json.loads((directory / "key.json").read_text(encoding="utf-8"))
    path = votes or plates / "votes.json"
    decisions = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(key, list)
        or not key
        or not isinstance(decisions, list)
        or len(decisions) != len(key)
    ):
        raise ValueError("Record one decision per sheet")
    if not all(isinstance(v, dict) and _label(v.get("picture")) for v in decisions):
        raise ValueError("Use the original vote template")
    by_name = {v["picture"]: v for v in decisions}
    rows = []
    for i, k in enumerate(key, 1):
        name = f"{i:04d}.png"
        v = by_name.get(name)
        if not (
            isinstance(k, dict)
            and k.get("picture") == name
            and _label(k.get("ticket"))
            and v
            and v.get("ticket") == k["ticket"]
            and _label(k.get("id"))
            and k.get("order") in (["first", "second"], ["second", "first"])
            and _digest(plates / name) == k.get("sha256")
        ):
            raise ValueError(f"{name} does not match this review")
        worse = v.get("worse")
        if (
            worse not in ("A", "B", "tie")
            or v.get("confidence") not in ("high", "medium", "low")
            or not _label(v.get("cue"))
        ):
            raise ValueError(f"Record the worse side or a tie, confidence and a visible cue for {name}")
        preferred = "tie" if worse == "tie" else k["order"][1 if worse == "A" else 0]
        rows.append(
            dict(id=k["id"], picture=name, preferred=preferred, confidence=v["confidence"], cue=v["cue"])
        )
    counts = Counter(r["preferred"] for r in rows)
    return dict(preferences={k: counts[k] for k in ("first", "second", "tie")}, rows=rows)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    actions = parser.add_subparsers(dest="action", required=True)
    make_cmd = actions.add_parser("make", help="make a new review from a JSON list of pairs")
    make_cmd.add_argument("manifest", type=Path)
    make_cmd.add_argument("directory", type=Path)
    tally = actions.add_parser("score", help="recover the preferences from a completed review")
    tally.add_argument("directory", type=Path)
    tally.add_argument("--votes", type=Path, help="read a separate copy of the filled template")
    args = parser.parse_args()
    try:
        if args.action == "make":
            print(make(args.manifest, args.directory))
        else:
            print(json.dumps(score(args.directory, args.votes), indent=2))
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        print(f"Cannot complete the comparison. {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
