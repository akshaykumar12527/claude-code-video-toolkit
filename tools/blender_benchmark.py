"""Measure reference worker reuse without a cloud connection or paid resource."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import tempfile
import time
from uuid import uuid4

from PIL import Image

from blender_batch import request, worker_session
from blender_dispatch import metrics, failure
from blender_session import Local, write
from blender_storage import validate_png, verify_tree


def benchmark(job, root):
    doc = job.to_dict()
    inputs = doc["inputs"]
    frames = doc["frames"]
    deadline = time.monotonic() + doc["execution"]["max_seconds"]
    report = dict(
        version=1,
        run=uuid4().hex,
        provider="local-reference",
        backend="CPU",
        gpu=None,
        gpu_count=0,
        driver=None,
        gpu_power_w=None,
        peak_vram_mib=None,
        scene_sha256=inputs["files"][inputs["blend"]],
        picture_hash=job.picture_hash,
        blender=inputs["blender_version"],
        build=inputs["blender_build"],
        picture=doc["picture"],
        requested=frames,
        approved_for_prediction=False,
        started=datetime.now(timezone.utc).isoformat(),
        currency="USD",
        posted_usd=None,
        pricing_source=None,
        price_retrieved=None,
        cloud_usd=0,
        runs=[],
    )
    output = root / ("benchmark-" + report["run"] + ".json")
    hashes = {}
    verify_tree(root, inputs["files"])
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=root) as folder:
        for mode, order in (("fresh", frames), ("persistent", frames), ("reverse", list(reversed(frames)))):
            run = dict(mode=mode, startup_s=[], results=[], failures=0, retries=0)
            report["runs"].append(run)
            before = time.monotonic()

            @contextmanager
            def session():
                with worker_session(job, root, Path(folder), Local(), deadline, reference=True) as worker:
                    run["startup_s"].append(worker.info["startup_s"])
                    yield worker

            def sample(worker, n):
                data = worker.render(request(job, n, local_reference=True, persistent=mode != "fresh"))
                path = Path(data["path"])
                sha = validate_png(path, doc["picture"])
                with Image.open(path) as img:
                    pixels = hashlib.sha256(img.tobytes()).hexdigest()
                run["results"].append(
                    dict(
                        frame=n,
                        sha256=sha,
                        pixel_sha256=pixels,
                        matches_fresh=hashes.setdefault(n, pixels) == pixels,
                        **metrics(data),
                    )
                )
                path.unlink()

            try:
                if mode == "fresh":
                    for n in order:
                        with session() as worker:
                            sample(worker, n)
                else:
                    with session() as worker:
                        for n in order:
                            sample(worker, n)
            except Exception as exc:
                run.update(failures=1, error=failure(exc))
                raise
            finally:
                run["elapsed_s"] = time.monotonic() - before
                report["elapsed_s"] = time.monotonic() - start
                write(output, report)
    report["exact_parity"] = all(r["matches_fresh"] for run in report["runs"] for r in run["results"])
    write(output, report)
    return dict(
        report=str(output),
        exact_parity=report["exact_parity"],
        elapsed_s={run["mode"]: run["elapsed_s"] for run in report["runs"]},
    )


def compare_png(first, second):
    """Compare two decoded 8-bit RGB frames. Higher-depth comparisons need a separate decoder."""
    import re
    import subprocess
    from PIL import ImageChops, ImageStat

    for path in (first, second):
        with path.open("rb") as f:
            if f.read(26)[24:] != bytes((8, 2)):
                raise ValueError("RGB8 references only")
    with Image.open(first) as a, Image.open(second) as b:
        if a.size != b.size or a.mode != "RGB" or b.mode != "RGB":
            raise ValueError("Different frame shape")
        diff = ImageChops.difference(a, b)
        means = ImageStat.Stat(diff).mean
        peak = max(pair[1] for pair in diff.getextrema())
    scores = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(first),
            "-i",
            str(second),
            "-filter_complex",
            "[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]ssim=stats_file=-",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
        timeout=90,
        text=True,
    )
    values = re.findall(r"\bAll:([-0-9.]+)", scores.stdout)
    if len(values) != 1 or not -1 <= float(values[0]) <= 1:
        raise ValueError("Expected one RGB SSIM result")
    score = float(values[0])
    return dict(ssim=score, mae=means, peak=peak, passes_numeric_gate=score >= 0.999 and max(means) <= 1)


def economics(runs, *, repeated=False):
    """Charge every attempt and count each passing frame once per independent repetition.

    In repeated benchmarks give all retries of the same trial the same positive
    repetition number. The default treats all attempts as a single trial.
    """
    import math

    by_provider = {}
    for run in runs:
        repetition = run.get("repetition") if repeated else 1
        if type(repetition) is not int or repetition < 1:
            raise ValueError("Expected a positive repetition number")
        group = by_provider.setdefault(run["provider"], {"frames": set(), "cost": 0.0, "estimated": False})
        for item in run.get("attempts", run.get("frames", [])):
            if item.get("passes_numeric_gate") is True:
                group["frames"].add((repetition, item["frame"]))
        price = run.get("posted_usd")
        if price is None:
            price = run.get("estimated_usd")
            group["estimated"] = True
        if price is None:
            group["cost"] = None
        elif type(price) not in (int, float) or not math.isfinite(price) or price < 0:
            raise ValueError("Invalid run cost")
        elif group["cost"] is not None:
            group["cost"] += price
    result = {}
    for provider, group in by_provider.items():
        valid = len(group["frames"])
        cost = group["cost"]
        result[provider] = dict(
            valid=valid,
            usd=cost,
            provisional=group["estimated"],
            usd_per_valid=cost / valid if valid and cost is not None else None,
        )
    return result
