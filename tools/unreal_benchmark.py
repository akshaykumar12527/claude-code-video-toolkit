"""Offline cost bounds, host graphics evidence and incremental project manifests."""

import argparse
import base64
import hashlib
import io
import json
from fractions import Fraction
import re
import platform
from pathlib import Path
import shutil
import subprocess
import sys


from unreal_controller import DEFAULT, digest, read, number
from stage import ARC_FPS, ARC_FRAMES


SLIM_DIGEST = "24aec43b98e8adce5608901e80f7ae69c1374ff897cc9be93110b8117f49211d"


def image_cache(folder):
    """Verify a pinned, single-platform Skopeo dir without running its code."""
    index = folder / "manifest.json"
    if index.is_symlink() or index.stat().st_size > 1024 * 1024:
        raise ValueError("Invalid image manifest")
    raw = index.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SLIM_DIGEST:
        raise ValueError("Expected the pinned Epic dev-slim-5.9.0 image")
    data = json.loads(raw)
    blobs = [data["config"], *data["layers"]]
    missing = 0
    verified = 0
    for blob in blobs:
        sha = blob["digest"].removeprefix("sha256:")
        if not re.fullmatch("[0-9a-f]{64}", sha):
            raise ValueError("Invalid blob digest")
        path = folder / sha
        if path.is_symlink():
            raise ValueError("Linked image blob")
        if not path.exists():
            missing += blob["size"]
            continue
        if (
            not path.is_file()
            or path.stat().st_size != blob["size"]
            or digest(path) != sha
        ):
            raise ValueError("Corrupt image blob")
        verified += 1
    return dict(
        image_verified=verified == len(blobs),
        blobs=len(blobs),
        verified=verified,
        missing_bytes=missing,
        largest_blob=max(b["size"] for b in blobs),
        unreal_verified=False,
    )


def manifest(root, previous):
    if not (root / "Stage.uproject").is_file() or not isinstance(previous, dict):
        raise ValueError(
            "Choose a prepared Stage project and a valid previous manifest"
        )
    files = {}
    for part in [
        "Content",
        "Config",
        "Plugins",
        "Source",
        "Stage.uproject",
        "Product.fbx",
        "stage-state.json",
        "checkpoints",
    ]:
        base = root / part
        if base.is_symlink():
            raise ValueError("No linked asset roots")
        for path in [base] if base.is_file() else base.rglob("*"):
            if path.is_symlink():
                raise ValueError("No symlinks inside project inputs")
            if path.is_file() and not set(path.relative_to(root).parts).intersection(
                {"__pycache__", "Intermediate", "Binaries"}
            ):
                files[path.relative_to(root).as_posix()] = dict(
                    sha256=digest(path), bytes=path.stat().st_size
                )
    changed = [k for k in files if files[k] != previous.get(k)]
    return dict(
        files=files,
        changed=changed,
        removed=sorted(previous.keys() - files.keys()),
        upload_bytes=sum(files[k]["bytes"] for k in changed),
    )


def estimate(rate, seconds, budget, storage, transfer):
    number(rate, 0.000001, 10000)
    number(seconds, 1, 14400)
    number(budget, 0.000001, 100000)
    total = (
        rate * seconds / 3600 + number(storage, 0, 100000) + number(transfer, 0, 100000)
    )
    if total > budget:
        raise ValueError("Estimate exceeds budget")
    return dict(
        estimate_usd=total, remaining_usd=budget - total, provisioning_enabled=False
    )


def triangle_pixels(record):
    """Validate the readback without making any hardware claim."""
    from PIL import Image

    payload = record.get("png")
    if not isinstance(payload, str) or len(payload) > 131072:
        raise ValueError("Expected a small base64 PNG")
    raw = base64.b64decode(payload, validate=True)
    if hashlib.sha256(raw).hexdigest() != record.get("sha256"):
        raise ValueError("Vulkan frame digest mismatch")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != "PNG" or im.mode != "RGBA" or im.size != (128, 128):
            raise ValueError("Expected a 128 by 128 RGBA PNG")
        # Rasterise the triangle analytically at pixel centres on the receiving side.
        for y in range(128):
            for x in range(128):
                inside = y < 112 and 2 * abs(x + 0.5 - 64) < y + 0.5 - 16
                expected = (255, 128, 0, 255) if inside else (0, 0, 64, 255)
                if any(abs(a - b) > 1 for a, b in zip(im.getpixel((x, y)), expected)):
                    raise ValueError("Unexpected triangle pixels")
    return raw


def verify_vulkan(record, destination):
    """Check returned evidence independently. Never infer an Unreal render."""
    if (
        not isinstance(record, dict)
        or record.get("backend") != "Vulkan"
        or record.get("hardware") is not True
        or record.get("translated", False) is not False
    ):
        raise ValueError("Require a hardware Vulkan result")
    device = record.get("device")
    if not isinstance(device, str) or not device.startswith("NVIDIA "):
        raise ValueError("Require the NVIDIA device name")
    raw = triangle_pixels(record)
    with destination.open("xb") as f:
        f.write(raw)
    return dict(
        device=device,
        graphics_verified=True,
        unreal_verified=False,
        sha256=record["sha256"],
        png=str(destination),
    )


def probe():
    result = {
        "system": platform.system(),
        "arch": platform.machine(),
        "graphics_verified": False,
    }
    for cmd in [
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total,memory.used,utilization.gpu",
            "--format=csv",
        ],
        ["vulkaninfo", "--summary"],
    ]:
        lines = []
        if shutil.which(cmd[0]):
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if proc.returncode == 0:
                lines = [
                    line.strip()
                    for line in proc.stdout.splitlines()
                    if cmd[0] == "nvidia-smi"
                    or line.strip().startswith(
                        (
                            "deviceName",
                            "driverName",
                            "driverInfo",
                            "apiVersion",
                            "deviceType",
                        )
                    )
                ]
        result[cmd[0]] = lines
    return result


def metrics(root, report, bill, seconds, useful, finished):
    """Combine measured inputs without projecting a short run to ten minutes."""
    data = read(report)
    managed = data.get("format") == "managed-review-v1"
    if managed:
        takes = [dict(t, png=t["file"]) for t in data["images"].values()]
    else:
        takes = data["takes"]
    if not isinstance(takes, list) or not takes:
        raise ValueError("Need a report containing takes")
    complete = [
        t for t in takes if "png" in t and "elapsed_s" in t and not t.get("error")
    ]
    number(useful, 0, len(complete))
    number(seconds, 0.001, 1e8)
    number(finished, 0, 1e8)
    if seconds < data["wall_s"]:
        raise ValueError("Measurement window cannot be shorter than the experiment")
    if bill is not None:
        number(bill, 0, 1e8)
    run = data["run"]
    if not isinstance(run, str) or not re.fullmatch("[0-9a-f]{32}", run):
        raise ValueError("Invalid run id")
    from blender_experiment import summary

    extra = {}
    if managed:
        engine = data["engine"]
        extra["round_trips"] = summary(
            [number(t["round_trip_s"], 0, 1e8) for t in complete]
        )
    else:
        box = root / "Saved/Studio" / run
        engine = read(box / "ready.json")["version"]

    return dict(
        **extra,
        engine=engine,
        run=run,
        mode=data["mode"],
        attempts=len(takes),
        completed=len(complete),
        useful=useful,
        window_s=seconds,
        captures=summary([number(t["elapsed_s"], 0, 1e8) for t in complete])
        if complete
        else None,
        experiment_s=data["wall_s"],
        posted_usd=bill,
        usd_per_useful=bill / useful if useful and bill is not None else None,
        usd_per_finished_min=bill * 60 / finished
        if finished and bill is not None
        else None,
        ten_minute_count=useful if seconds == 600 else None,
    )


def arc_timing(path):
    """Reject truncated or retimed stage movies before FFmpeg can repeat frames."""
    if not path.is_file():
        raise ValueError("Expected a local movie file")
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,time_base,pix_fmt:frame=best_effort_timestamp",
            "-of",
            "json",
            str(path.resolve()),
        ],
        capture_output=True,
        timeout=60,
    )
    if probe.returncode or probe.stderr:
        raise ValueError("Cannot decode the stage movie")
    data = json.loads(probe.stdout)
    if len(data.get("streams", [])) != 1 or len(data.get("frames", [])) != ARC_FRAMES:
        raise ValueError("Expected exactly 150 video frames")
    stream = data["streams"][0]
    tick = Fraction(stream["time_base"])
    for i, frame in enumerate(data["frames"]):
        if tick * int(frame["best_effort_timestamp"]) != Fraction(i, ARC_FPS):
            raise ValueError("Expected 30 fps starting at zero")
    return {k: stream[k] for k in ("width", "height", "pix_fmt")}


def compare_arc(first, replay):
    """Compare corresponding decoded frames. Similarity is evidence for review."""
    info = arc_timing(first)
    if arc_timing(replay) != info:
        raise ValueError("Frame dimensions or pixel formats differ")
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(first.resolve()),
            "-i",
            str(replay.resolve()),
            "-filter_complex",
            "[0:v:0][1:v:0]ssim=stats_file=-[scores]",
            "-map",
            "[scores]",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        timeout=90,
        text=True,
    )
    scores = [float(v) for v in re.findall(r"\bAll:([-0-9.]+)", result.stdout)]
    if (
        result.returncode
        or len(scores) != ARC_FRAMES
        or not all(-1 <= v <= 1 for v in scores)
    ):
        raise ValueError("Could not compare every frame")
    return dict(
        **info,
        frames=len(scores),
        fps=ARC_FPS,
        mean_ssim=round(sum(scores) / len(scores), 6),
        lowest_ssim=min(scores),
        worst_frame_zero_based=scores.index(min(scores)),
        reference_sha256=digest(first),
        replay_sha256=digest(replay),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    sub.add_parser("probe")
    comparison = sub.add_parser(
        "compare-arc", help="Compare two 150-frame, 30 fps stage movies using FFmpeg"
    )
    comparison.add_argument("reference", type=Path)
    comparison.add_argument("replay", type=Path)
    cache = sub.add_parser(
        "image-cache", help="Check all pinned slim image blobs in a Skopeo directory"
    )
    cache.add_argument("folder", type=Path)
    verify = sub.add_parser(
        "verify-vulkan",
        help="Validate one returned hardware probe result and save its PNG",
    )
    verify.add_argument("file", type=Path)
    verify.add_argument("--out", type=Path, required=True)
    files = sub.add_parser("manifest")
    files.add_argument("--project", type=Path, default=DEFAULT)
    files.add_argument("--previous", type=Path)
    measure = sub.add_parser(
        "report", help="Summarise one measured experiment with optional posted costs"
    )
    measure.add_argument("file", type=Path)
    measure.add_argument("--project", type=Path, default=DEFAULT)
    measure.add_argument(
        "--useful", type=int, required=True, help="Count accepted after visual review"
    )
    measure.add_argument(
        "--window", type=float, required=True, help="Observed seconds including review"
    )
    measure.add_argument("--posted-usd", type=float)
    measure.add_argument("--finished-seconds", type=float, default=0)
    shots = sub.add_parser("plan", help="Compare offline one and two worker HD plans")
    shots.add_argument("recipe", type=Path)
    shots.add_argument("--project", type=Path, required=True)
    shots.add_argument("--provider", default="unspecified")
    for option in ("hourly", "staging", "seconds-per-frame", "ancillary"):
        shots.add_argument("--" + option, type=float, required=True)
    shots.add_argument("--summary", action="store_true")
    plan = sub.add_parser("estimate")
    for field in ("hourly", "seconds", "budget", "storage", "transfer"):
        plan.add_argument(
            "--" + field, type=int if field == "seconds" else float, required=True
        )
    a = parser.parse_args()
    if a.op == "plan":
        import shot_plan

        recipe = read(a.recipe)
        layout = shot_plan.layout(recipe, manifest(a.project, {})["files"])
        report = shot_plan.compare(
            layout, a.provider, a.hourly, a.staging, a.seconds_per_frame, a.ancillary
        )
        return shot_plan.summary(report) if a.summary else report
    if a.op == "compare-arc":
        return compare_arc(a.reference, a.replay)
    if a.op == "image-cache":
        return image_cache(a.folder)
    if a.op == "verify-vulkan":
        return verify_vulkan(read(a.file), a.out)
    if a.op == "report":
        return metrics(
            a.project, a.file, a.posted_usd, a.window, a.useful, a.finished_seconds
        )
    if a.op == "estimate":
        return estimate(a.hourly, a.seconds, a.budget, a.storage, a.transfer)
    if a.op == "manifest":
        return manifest(a.project, read(a.previous)["files"] if a.previous else {})
    return probe()


if __name__ == "__main__":
    try:
        report = main()
        if isinstance(report, str):
            print(report)
            sys.exit(0)
        print(json.dumps(report))
        if report.get("image_verified") is False:
            sys.exit(1)
    except (ValueError, TypeError, KeyError, OSError, subprocess.TimeoutExpired) as e:
        print(
            json.dumps({"error": str(e) if type(e) == ValueError else type(e).__name__})
        )
        sys.exit(1)
