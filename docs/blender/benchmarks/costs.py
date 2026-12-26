"""Recompute the Blender workload tables from local CSVs without contacting a provider."""

import csv
import math
from pathlib import Path


def rows(folder, name):
    with (folder / name).open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def total(data, key):
    return sum(float(row[key]) for row in data)


def landscape(folder):
    """Match the session clocks to the exact sequence of requests, including the repeated first pose."""
    data = rows(folder, "cycles-1080.csv")
    sequence = [1, 1, 24, 35, 48, 56, 57, 58, 68, 76, 84, 90, 114, 135, 155, 168]
    sessions = rows(folder, "sessions.csv")
    labels = {"M4 CPU", "RTX 4090", "RTX 5090", "RTX 5090 batch"}
    if len(sessions) != len(labels) or {s["run"] for s in sessions} != labels or {r["run"] for r in data} != labels:
        raise ValueError("Expected the CPU and two GPU samples and the full batch")
    result = {}
    for session in sessions:
        worker = session["run"]
        sample = [r for r in data if r["run"] == worker]
        expected = list(range(1, 169)) if worker.endswith("batch") else sequence
        if [int(r["frame"]) for r in sample] != expected or total(sample, "retries"):
            raise ValueError(f"Unexpected sequence or retries for {worker}")
        ready, elapsed = float(session["ready_s"]), float(session["session_s"])
        delivered = total(sample, "returned_s")
        if not (0 <= float(session["provision_s"]) + float(session["sync_s"]) <= ready):
            raise ValueError(f"Setup exceeds readiness for {worker}")
        if worker != "M4 CPU" and not (0 < float(session["billed_s"]) <= float(session["lease_s"]) <= elapsed):
            raise ValueError(f"Check billing and lease clocks for {worker}")
        if ready + delivered > elapsed:
            raise ValueError(f"Requests exceed session clock for {worker}")
        result[worker] = {
            "first_s": ready + float(sample[0]["returned_s"]),
            "requests_s": delivered,
            "render_s": total(sample, "render_s"),
            "other_request_s": delivered - total(sample, "render_s"),
            "outside_requests_after_ready_s": elapsed - ready - delivered,
            "session_s": elapsed,
            "posted_per_request_usd": float(session["posted_usd"]) / len(sample) if worker != "M4 CPU" else None,
        }
    return result


def portrait(folder):
    """Compare two process clocks with three lease clocks, including failed starts."""
    data = rows(folder, "portrait.csv")
    expected = [(s, i) for s, n in [("A", 9), ("B", 5)] for i in range(1, n + 1)]
    if [(r["scene"], int(r["pose"])) for r in data] != expected:
        raise ValueError("Expected both portrait series")
    runs = rows(folder, "portrait-runs.csv")
    metal = [r for r in runs if r["clock"] == "through last file"]
    leases = [r for r in runs if r["clock"] == "lease"]
    if (len(runs) != 5 or [int(r["images"]) for r in metal] != [9, 5]
            or [int(r["images"]) for r in leases] != [0, 0, len(data)]):
        raise ValueError("Expected two local runs, two failed starts and one successful lease")
    local = total(metal, "seconds")
    success = float(leases[-1]["seconds"])
    failures = total(leases[:-1], "seconds")
    posted = total(leases, "posted_usd")
    requests = total(data, "remote_request_seconds")
    calls = total(data, "remote_render_seconds")
    return {
        "local_requests_s": total(data, "local_seconds"),
        "local_through_last_files_s": local,
        "remote_calls_s": calls,
        "remote_other_request_s": requests - calls,
        "success_outside_requests_s": success - requests,
        "success_savings_s": local - success,
        "all_leases_s": success + failures,
        "extra_s_including_failures": success + failures - local,
        "billed_s": total(leases, "billed_s"),
        "posted_usd": posted,
        "posted_per_image_usd": posted / len(data),
    }


def head_views(folder):
    """Compare complete jobs on the same inputs. Count every lease in the spend estimate."""
    samples = rows(folder, "head-views.csv")
    runs = rows(folder, "head-runs.csv")
    expected = {"No transfer": 0, "Cloud A": 8, "Cloud B": 6, "Local A": 8}
    if [r["batch"] for r in runs] != list(expected):
        raise ValueError("Check head runs, including the lease without a transfer")
    if len(samples) != sum(expected.values()):
        raise ValueError("Incomplete head comparison")
    result = {}
    estimate = 0.0
    delivered = 0
    for run in runs:
        label = run["batch"]
        group = [s for s in samples if s["batch"] == label]
        n = expected[label]
        images = int(run["images"])
        if ([int(s["item"]) for s in group] != list(range(1, n + 1))
                or any(int(s["images"]) != 6 for s in group) or images != n * 6):
            raise ValueError(f"Check all six views per model for {label}")
        for sample in group:
            fit, sheet, elapsed = (float(sample[k]) for k in ("fit_s", "sheet_s", "total_s"))
            if not (fit > 0 and sheet > 0 and fit + sheet <= elapsed):
                raise ValueError(f"Stages exceed or contradict model clock for {label}")
        duration = float(run["seconds"])
        work = total(group, "total_s")
        if not math.isfinite(duration) or not (duration > 0 and work <= duration):
            raise ValueError(f"Check run clock for {label}")
        local = label == "Local A"
        if run["clock"] != ("process" if local else "lease"):
            raise ValueError(f"Check clock type for {label}")
        if local:
            errors = [float(s["max_pair_mae"]) for s in group]
            if not all(0 <= error <= 255 for error in errors):
                raise ValueError("Check differences between matched RGB views")
            result["max_pair_mae"] = max(errors)
            if run["hourly_usd"]:
                raise ValueError("Unexpected local rate")
        else:
            if any(s["max_pair_mae"] for s in group):
                raise ValueError("Only the local replay records differences")
            rate = float(run["hourly_usd"])
            if not (math.isfinite(rate) and rate > 0):
                raise ValueError(f"Check lease rate for {label}")
            estimate += rate * duration / 3600
            delivered += images
        if n:
            key = label.lower().replace(" ", "_")
            result.update({
                key + "_fit_s": total(group, "fit_s"),
                key + "_sheet_s": total(group, "sheet_s"),
                key + "_outside_items_s": duration - work,
                key + "_elapsed_s": duration,
            })
    result["cloud_extra_s_matched"] = result["cloud_a_elapsed_s"] - result["local_a_elapsed_s"]
    result["all_leases_estimated_usd"] = estimate
    result["estimated_usd_per_cloud_image"] = estimate / delivered
    return result


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    runs = {**landscape(folder), "Portrait": portrait(folder), "Head views": head_views(folder)}
    for label, metrics in runs.items():
        print(label)
        for key, value in metrics.items():
            if value is not None:
                print(f"  {key} {value:.6f}")
