"""Measure independent camera or lighting changes on a running product stage."""

import argparse
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from blender_experiment import summary
from blender_render import contact_sheet
from unreal_controller import (
    DEFAULT,
    read,
    request,
    write,
    validate,
    name,
    number,
    session,
    lock,
)
from stage import ARC_FPS, ARC_FRAMES, camera


def variants(count, motion=False):
    number(count, 2, ARC_FRAMES if motion else 24)
    for i in range(count):
        t = i / (count - 1)
        if motion:
            # Ease in and out along a short arc.
            angle = 28 + 46 * t * t * (3 - 2 * t)
            label, view = f"frame{i:03}", camera(angle, 29, 100 - 20 * t)
        else:
            label, view = f"view{i + 1}", camera(15 + 65 * t, 29, 75 + 35 * (i % 2))
        # The camera factory returns a full actor. Experiments only patch properties.
        del view["type"]
        yield label, {"Camera": view}


def run(root, changes, mode, motion=False):
    box = session(root)
    out = root / "experiments" / uuid.uuid4().hex
    out.mkdir(parents=True)
    records, images = [], []
    start = time.monotonic()
    with lock(box / "experiment.lock"):
        base = validate(request(root, "inspect")["scene"])
        report = {
            "baseline": base,
            "run": box.name,
            "mode": mode,
            "takes": records,
            "cloud_usd": None,
        }
        try:
            for i, (label, edits) in enumerate(changes):
                name(label)
                scene = copy.deepcopy(base)
                record = {"label": label}
                records.append(record)
                try:
                    if not isinstance(edits, dict):
                        raise ValueError("Expected an object mapping actors to changes")
                    for key, patch in edits.items():
                        if not isinstance(patch, dict) or "type" in patch:
                            raise ValueError(
                                "Change properties without replacing actor types"
                            )
                        scene[key].update(patch)
                    validate(scene)
                    record["edits"] = edits
                    result = request(
                        root,
                        "capture",
                        scene=validate(scene),
                        camera="Camera",
                        mode=mode,
                    )
                    path = out / (label + ".png")
                    shutil.move(result["png"], path)
                    record.update(result, png=path.name)
                    images.append((label, path, []))
                    print(
                        json.dumps(
                            {"completed": i + 1, "seconds": result["elapsed_s"]}
                        ),
                        file=sys.stderr,
                        flush=True,
                    )
                except Exception as exc:
                    record["error"] = type(exc).__name__
                    raise
                finally:
                    write(out / "report.json", report)
        finally:
            request(root, "apply", scene=base)
        report["capture_s"] = summary([r["elapsed_s"] for r in records])
        report["wall_s"] = time.monotonic() - start
        write(out / "report.json", report)
    if motion:
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-framerate",
                str(ARC_FPS),
                "-i",
                str(out / "frame%03d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out / "preview.mp4"),
            ],
            check=True,
        )
        images = images[::25]
    contact_sheet(images, out / "sheet.png", cols=3)
    return {
        "directory": str(out),
        "capture_s": report["capture_s"],
        "wall_s": report["wall_s"],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["cameras", "variants", "preview", "select"])
    p.add_argument("--project", type=Path, default=DEFAULT)
    p.add_argument("--variations", type=int, default=6)
    p.add_argument("--mode", choices=["inspect", "draft"], default="inspect")
    p.add_argument(
        "--file", type=Path, help="Variant JSON or completed report for select"
    )
    p.add_argument("--label", help="Take to restore and checkpoint")
    a = p.parse_args()
    root = a.project.resolve()
    if a.action in ("variants", "select") and not a.file:
        p.error("--file required")
    if a.action == "select":
        report = read(a.file)
        scene = report["baseline"]
        take = next(
            (x for x in report["takes"] if x["label"] == name(a.label) and "png" in x),
            None,
        )
        if not take:
            raise ValueError("Choose a completed take")
        for key, patch in take["edits"].items():
            scene[key].update(patch)
        with lock(session(root) / "experiment.lock"):
            path = root / "checkpoints" / (a.label + ".json")
            path.parent.mkdir(exist_ok=True)
            if path.exists() or path.is_symlink():
                raise ValueError("Choose a new checkpoint label")
            with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                pending = Path(temp) / "take.json"
                pending.write_text(json.dumps(validate(scene)))
                result = request(root, "apply", scene=scene)
                # Publish only on success, without replacing an existing take.
                path.hardlink_to(pending)
                return result
    motion = a.action == "preview"
    if a.action == "variants":
        data = read(a.file)
        if not isinstance(data, dict) or not 1 <= len(data) <= 24:
            raise ValueError("Supply 1 to 24 named changes")
        changes = data.items()
    else:
        changes = variants(ARC_FRAMES if motion else a.variations, motion)
    return run(root, changes, a.mode, motion)


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
        OSError,
        subprocess.CalledProcessError,
    ) as e:
        print(
            json.dumps(
                {
                    "error": str(e)
                    if type(e) in (RuntimeError, ValueError)
                    else type(e).__name__
                }
            )
        )
        sys.exit(1)
