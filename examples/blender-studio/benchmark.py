"""Run the kitchen comparison from a compiled blend. Local CPU only."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

from PIL import Image, ImageChops, ImageStat

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from blender_experiment import experiment
from blender_session import call, read, session_dir, status_of, write


def difference(first, second):
    with Image.open(first["path"]) as a, Image.open(second["path"]) as b:
        return ImageChops.difference(a.convert("RGB"), b.convert("RGB"))


def benchmark(scene, repeats):
    name = "benchmark-" + uuid.uuid4().hex
    folder = session_dir(name)
    start = time.monotonic()
    with (folder / "controller.log").open("w") as log:
        proc = subprocess.Popen(
            [
                sys.executable,
                str(TOOLS / "blender_session.py"),
                "--session",
                name,
                "start",
                str(scene),
                "--max-seconds",
                "900",
            ],
            stdout=log,
            stderr=log,
        )
        try:
            while not (folder / "status.json").exists() or status_of(folder)["status"] != "ready":
                if proc.poll() is not None or time.monotonic() - start > 90:
                    raise RuntimeError(f"Could not start. See {log.name}")
                time.sleep(0.05)
            ready = time.monotonic() - start
            runs = {}
            for key, count in (("looks", repeats), ("refine", 1)):
                path, report = experiment(folder, read(HERE / (key + ".json")), "inspect", count)
                runs[key] = report
                if any("error" in row for row in report["results"]):
                    raise RuntimeError(f"Failed candidate. See {path}/report.json")
            rows = runs["looks"]["results"]
            # Monte Carlo noise can change distant pixels too. Measure the head against a background patch.
            delta = difference(rows[0], rows[1]).convert("L")
            face = ImageStat.Stat(delta.crop((230, 70, 410, 255))).mean[0]
            background = ImageStat.Stat(delta.crop((0, 0, 180, 180))).mean[0]
            if face < background + 5:
                raise RuntimeError("The turn made no visible difference")
            pick = next(r for r in runs["refine"]["results"] if r["name"] == "Later")
            options = dict(mode="inspect", seed=pick["seed"], frames=str(pick["frame"]))
            call(folder, "render", base=True, edits=pick["edits"], **options)
            call(folder, "checkpoint", name="glance-v1")
            call(folder, "reset")
            call(folder, "restore", name="glance-v1")
            options["frames"] = "495-496"
            restored = call(folder, "render", edits={}, **options)["images"]
            if difference(pick, restored[0]).getbbox():
                raise RuntimeError("Restored frame differs from selected candidate")
            if len({r["pid"] for r in rows + runs["refine"]["results"] + restored}) != 1:
                raise RuntimeError("Worker changed during benchmark")
            call(folder, "stop")
            if proc.wait(timeout=10):
                raise RuntimeError(f"Controller failed. See {log.name}")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    summary = dict(
        folder=str(folder),
        ready_s=ready,
        first_s=runs["looks"]["first_s"],
        subsequent=runs["looks"]["subsequent"],
        head_delta=face,
        background_delta=background,
        restored_identical=True,
        elapsed_s=time.monotonic() - start,
    )
    write(folder / "benchmark.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("Use a positive repeat count")
    benchmark(args.scene, args.repeat)
