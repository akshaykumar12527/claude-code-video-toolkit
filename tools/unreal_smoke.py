"""Test two light settings in a new disposable editor. No provider calls."""

import argparse
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import unreal_controller as studio

PAYLOAD = (
    "tools/unreal_controller.py",
    "tools/unreal_smoke.py",
    "tools/blender_session.py",
    "tools/blender_render.py",
    "lib/unreal_studio/editor.py",
    "lib/unreal_studio/stage.py",
    "lib/unreal_studio/performer.py",
    "examples/unreal-studio/Stage.uproject",
    "examples/unreal-studio/stage.json",
)


WORKER_PAYLOAD = PAYLOAD + (
    "tools/unreal_experiment.py",
    "tools/unreal_benchmark.py",
    "tools/unreal_snapshot.py",
    "tools/blender_experiment.py",
    "tools/blender_review.py",
    "examples/unreal-studio/restore_engine.py",
    "examples/unreal-studio/stage_image.py",
    "examples/unreal-studio/product.json",
    "examples/unreal-studio/lighting.json",
    "examples/unreal-studio/check_linear.py",
    "examples/unreal-studio/shot-plan.json",
    "examples/unreal-studio/reference.py",
    "lib/unreal_studio/shot_plan.py",
    "lib/unreal_studio/edit.py",
)


def bundle(dest, *, worker=False):
    """Only transport allowlisted toolkit files, never user projects or engines."""
    inputs = WORKER_PAYLOAD if worker else PAYLOAD
    sources = [studio.ROOT / name for name in inputs]
    if any(src.resolve() != src or not src.is_file() for src in sources):
        raise RuntimeError("Missing or linked bundle input")
    with zipfile.ZipFile(dest, "x") as archive:
        for name, source in zip(inputs, sources):
            entry = zipfile.ZipInfo(name)
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, source.read_bytes())
    return {
        "files": len(inputs),
        "bytes": dest.stat().st_size,
        "sha256": studio.digest(dest),
    }


def preflight():
    from PIL import Image

    if sys.platform == "linux" and os.geteuid() == 0:
        raise RuntimeError("Run as the unprivileged editor user")
    engine = studio.discover()
    if engine["version"] != "5.9.0":
        raise RuntimeError("Expected the pinned 5.9.0 editor")
    return {
        "version": engine["version"],
        "build": engine["build"],
        "platform": sys.platform,
        "pillow": Image.__version__,
        "ready_for_test": True,
    }


def green_minus_red(path):
    from PIL import Image, ImageStat

    with Image.open(path) as frame:
        red, green, _ = ImageStat.Stat(frame.convert("RGB")).mean
    return green - red


def exercise(root):
    scene = studio.validate(studio.read(studio.EXAMPLE / "stage.json"))
    before = studio.request(root, "apply", scene=scene)
    if len(before["actors"]) != len(scene):
        raise RuntimeError("Unexpected stage actor count")
    frames = []
    for label in ("reference", "green"):
        if label == "green":
            scene["Key"]["color"] = [0.1, 1, 0.2]
        frame = studio.request(
            root, "capture", scene=scene, camera="Camera", mode="inspect"
        )
        path = Path(frame["png"])
        dest = root.parent / (label + ".png")
        with path.open("rb") as src, dest.open("xb") as out:
            out.write(src.read())
        if studio.digest(dest) != frame["sha256"]:
            raise RuntimeError("Capture copy failed")
        frames.append(
            {
                "file": dest.name,
                "sha256": frame["sha256"],
                "elapsed_s": frame["elapsed_s"],
                "green_minus_red": green_minus_red(dest),
            }
        )
    after = studio.request(root, "inspect")
    if before["pid"] != after["pid"] or after["scene"] != scene:
        raise RuntimeError("Editor or scene changed unexpectedly")
    shift = frames[1]["green_minus_red"] - frames[0]["green_minus_red"]
    if shift <= 10:
        raise RuntimeError("Expected a visible change from the green key light")
    return {
        "frames": frames,
        "green_shift": shift,
        "actors": len(after["actors"]),
        "editor_pid": after["pid"],
        "engine": after["version"],
    }


def run(root, maximum):
    info = preflight()
    root = root.resolve()
    root.mkdir(mode=0o700, exist_ok=False)
    stage = root / "stage"
    start = time.monotonic()
    with (root / "supervisor.log").open("x") as log:
        proc = subprocess.Popen(
            [
                sys.executable,
                str(Path(studio.__file__).resolve()),
                "--project",
                str(stage),
                "start",
                "--idle-timeout",
                "120",
                "--startup",
                str(maximum - 30),
                "--max-seconds",
                str(maximum),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            while not (stage / "session.json").exists():
                if proc.poll() is not None or time.monotonic() - start > maximum:
                    raise RuntimeError("Editor did not become ready")
                time.sleep(0.2)
            state = studio.read(stage / "session.json")
            result = exercise(root=stage)
            if result["editor_pid"] != state["pid"]:
                raise RuntimeError("Unexpected editor process")
        finally:
            if proc.poll() is None:
                try:
                    (studio.session(stage) / "stop").touch()
                except (RuntimeError, ValueError, KeyError, OSError):
                    proc.terminate()
            proc.wait(timeout=30)
    if proc.returncode or (stage / "session.json").exists():
        raise RuntimeError("Check editor shutdown")
    report = dict(
        **info,
        **result,
        startup_s=state["startup_s"],
        run=state["run"],
        total_s=time.monotonic() - start,
        editor_stopped=True,
    )
    studio.write(root / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "--check",
        action="store_true",
        help="Check user and installed dependencies without launching",
    )
    action.add_argument(
        "--bundle", type=Path, help="Build a public test ZIP without launching"
    )
    action.add_argument("--out", type=Path, help="New private result directory")
    action.add_argument(
        "--worker-bundle",
        type=Path,
        help="Build a ZIP with Linux restore, camera and snapshot tools. Excludes FBX and engine",
    )
    parser.add_argument(
        "--max-seconds",
        type=int,
        default=600,
        help="Editor runtime limit, 90 to 1800 seconds",
    )
    args = parser.parse_args()
    try:
        studio.number(args.max_seconds, 90, 1800)
        if args.worker_bundle:
            result = bundle(args.worker_bundle, worker=True)
        elif args.bundle:
            result = bundle(args.bundle)
        else:
            result = preflight() if args.check else run(args.out, args.max_seconds)
        print(json.dumps(dict(ok=True, **result)))
    except (
        RuntimeError,
        ValueError,
        ImportError,
        OSError,
        KeyError,
        subprocess.TimeoutExpired,
    ) as exc:
        hint = "Use a fresh output path and check private supervisor and editor logs"
        if isinstance(exc, RuntimeError):
            hint = str(exc)
        elif isinstance(exc, ImportError):
            hint = "Install Pillow in the controller environment"
        print(json.dumps({"ok": False, "error": type(exc).__name__, "hint": hint}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
