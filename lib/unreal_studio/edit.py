"""Portable PNG story frames. Keep the approved manifest digest separately."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from PIL import Image

from .stage import ARC_FPS, RENDER_SIZES, plan_ranges, render_range


def _selection(cuts, starts, stop):
    plan_ranges(cuts, starts, stop)
    for i, (start, label) in enumerate(cuts):
        end = cuts[i + 1][0] if i + 1 < len(cuts) else stop
        for frame in range(start, end):
            yield frame, label, frame - starts[label]


def _digest(path, profile):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular frame {path.name}")
    with Image.open(path) as image:
        if (
            image.format != "PNG"
            or image.size != RENDER_SIZES[profile]
            or image.is_animated
        ):
            raise ValueError(f"Unexpected PNG dimensions or format at {path.name}")
        image.load()
    return sha256(path.read_bytes()).hexdigest()


def pack(folder, profile, cuts, starts, stop, renders):
    """Copy selected frames from local render receipts. Return the manifest SHA-256."""
    folder = Path(folder)
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(folder)
    if profile not in ("draft", "hd"):
        raise ValueError("Choose a PNG profile")
    jobs = plan_ranges(cuts, starts, stop)
    for label, (first, last) in jobs.items():
        render = renders[label]
        bounds = None
        if "first" in render or "stop" in render:
            bounds = (render.get("first"), render.get("stop"))
        low, high = render_range(profile, bounds)
        if (
            render["profile"] != profile
            or type(render["fps"]) is not int
            or render["fps"] != ARC_FPS
            or type(render["frames"]) is not int
            or render["frames"] != high - low
            or not low <= first < last <= high
        ):
            raise ValueError(f"Render receipt does not cover {label}")
    frames = []
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "story"
        stage.mkdir()
        for i, label, local in _selection(cuts, starts, stop):
            source = Path(renders[label]["directory"]) / f"shot_{local:04}.png"
            target = stage / f"{i:06}.png"
            shutil.copyfile(source, target, follow_symlinks=False)
            frames.append([label, local, _digest(target, profile)])
        manifest = dict(
            profile=profile,
            fps=ARC_FPS,
            cuts=cuts,
            starts={k: starts[k] for k in jobs},
            stop=stop,
            frames=frames,
        )
        data = json.dumps(manifest, sort_keys=True, indent=2).encode()
        (stage / "edit.json").write_bytes(data)
        stage.rename(folder)
    return sha256(data).hexdigest()


def verify(folder, expected):
    """Validate the entire story before returning ordered paths for the encoder."""
    folder = Path(folder)
    data = (folder / "edit.json").read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("Edit manifest differs from the approved digest")
    edit = json.loads(data)
    profile = edit["profile"]
    if (
        profile not in ("draft", "hd")
        or type(edit["fps"]) is not int
        or edit["fps"] != ARC_FPS
    ):
        raise ValueError("Unexpected edit profile or frame rate")
    if len(edit["frames"]) != edit["stop"]:
        raise ValueError("Incomplete edit")
    paths = []
    for i, label, local in _selection(edit["cuts"], edit["starts"], edit["stop"]):
        path = folder / f"{i:06}.png"
        if edit["frames"][i] != [label, local, _digest(path, profile)]:
            raise ValueError(f"Incorrect source or frame at {i}")
        paths.append(path)
    return paths
