"""Render independent candidates in a running session and measure time to a local PNG."""

import argparse
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time
import uuid

import blender_review
from blender_render import contact_sheet
from blender_session import call, read, write, session_dir, MODES, ROOT, status_of


def summary(values):
    return {
        "count": len(values),
        "median_s": statistics.median(values),
        "p95_s": sorted(values)[math.ceil(0.95 * len(values)) - 1],
    }


def experiment(folder, config, mode, repeats, *, review=None, change=None):
    state = status_of(folder)
    if state["status"] != "ready":
        raise RuntimeError("Start a session and wait for ready")
    if (
        not isinstance(config, dict)
        or not isinstance(config.get("variants"), list)
        or not config["variants"]
        or not isinstance(config.get("frame"), int)
    ):
        raise ValueError("Provide frame and a nonempty variants array")
    if config.get("revision", state["revision"]) != state["revision"]:
        raise ValueError("Selection was saved for a different scene revision")
    mode = mode or config.get("mode", "inspect")
    if (
        mode not in MODES
        or type(config.get("seed", 1)) is not int
        or not 0 <= config.get("seed", 1) <= 2147483647
    ):
        raise ValueError("Invalid quality mode or seed")
    names = set()
    for variant in config["variants"]:
        if (
            not isinstance(variant, dict)
            or not isinstance(variant.get("name"), str)
            or not variant["name"]
            or variant["name"] in names
        ):
            raise ValueError("Each candidate needs a distinct name")
        names.add(variant["name"])
        if type(variant.get("frame", config["frame"])) is not int:
            raise ValueError("Use one integer frame per candidate")
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True
    ).stdout.strip()
    if (review is None) != (change is None):
        raise ValueError("Use --review and --change together")
    take = None
    if review is not None:
        if state["cloud"] != "local":
            raise ValueError("Automatic review entry is local only. Reserve the full lease separately")
        take = blender_review.update(review, "begin", change=change, reserve_cents=0)["pending"]
    start = time.monotonic()
    out = folder / uuid.uuid4().hex
    out.mkdir()
    report = dict(
        session=state,
        toolkit_head=revision,
        config=config,
        mode=mode,
        repeats=repeats,
        results=[],
        warnings=[],
        estimated_usd=0,
    )
    print(out, file=sys.stderr, flush=True)
    if take is not None:
        report["take"] = take
        write(out / "report.json", report)
    stills, times = [], []
    for i in range(repeats):
        for variant in config["variants"]:
            if take is not None:
                status = blender_review.update(review, "status")
                if status["pending"] != take or status["stop_before_next"] == "deadline":
                    report["warnings"].append("Review ended. Remaining frames skipped")
                    report["interrupted"] = True
                    break
            row = dict(name=variant["name"], repetition=i)
            report["results"].append(row)
            t = time.monotonic()
            try:
                result = call(
                    folder,
                    "render",
                    expected_run=state["run"],
                    base=True,
                    edits=variant["edits"],
                    mode=mode,
                    seed=config.get("seed", 1),
                    frames=str(variant.get("frame", config["frame"])),
                )
                row.update(result["images"][0])
                row["request_s"] = time.monotonic() - t
                times.append(row["request_s"])
                if state["cloud"] != "local" and not row["gpu_contexts"]:
                    report["warnings"].append("No Blender GPU context observed. Acceleration unverified")
                if row["retries"] or row["pid"] != report["session"]["worker"]["pid"]:
                    report["warnings"].append("Worker changed. Repeat before comparing warm times")
                if i == 0:
                    stills.append((row["name"] + "   f" + str(row["frame"]), Path(row["path"]), []))
            except (RuntimeError, ValueError, KeyError) as exc:
                row["error"] = str(exc)
            write(out / "report.json", report)
        if report.get("interrupted"):
            break
    if stills:
        contact_sheet(stills, out / "sheet.png")
    if times:
        report["first_s"] = times[0]
    if len(times) > 1:
        report["subsequent"] = summary(times[1:])
    report["elapsed_s"] = time.monotonic() - start
    report["estimated_usd"] = report["elapsed_s"] * state["hourly_usd"] / 3600
    write(out / "report.json", report)
    return out, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variants", type=Path)
    parser.add_argument("--session", default="default")
    parser.add_argument("--review", type=Path, help="Reserve one local take in this review folder")
    parser.add_argument("--change", help="What this comparison should test. Use with --review")
    parser.add_argument("--mode", choices=MODES, help="Override the saved mode (default inspect)")
    parser.add_argument(
        "--repeat", type=int, default=1, help="Use a fresh worker and repeat for cold and warm timings"
    )
    parser.add_argument(
        "--select", help="Pass report.json instead of variants and save this candidate beside it"
    )
    parser.add_argument("--critique", help="Why this reading works or what to try next")
    args = parser.parse_args()
    if args.select:
        if args.review is not None or args.change is not None:
            parser.error("Use --review only when rendering candidates")
        report = read(args.variants)
        row = next((r for r in report["results"] if r["name"] == args.select and "path" in r), None)
        if row is None:
            parser.error("Choose a successfully rendered name from report.json")
        choice = dict(
            revision=report["session"]["revision"],
            critique=args.critique,
            frame=row["frame"],
            seed=row["seed"],
            mode=row["mode"],
            variants=[dict(name=row["name"], edits=row["edits"])],
        )
        write(args.variants.with_name("selection.json"), choice)
        print(json.dumps(choice))
        return 0
    if args.repeat < 1:
        parser.error("Use a positive repeat count")
    out, report = experiment(
        session_dir(args.session), read(args.variants), args.mode, args.repeat,
        review=args.review, change=args.change,
    )
    print(
        json.dumps(
            {
                "directory": str(out),
                **{k: v for k, v in report.items() if k not in ("results", "config", "session")},
            }
        )
    )
    return int(report.get("interrupted", False) or any("error" in row for row in report["results"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}))
        sys.exit(1)
