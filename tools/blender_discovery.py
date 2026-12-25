"""Read-only offer discovery and conservative timing profiles for batch planning."""

import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from blender_market import CatalogError, connect
from blender_preflight import check
from blender_provider import PROVIDERS, _positive, inventory, plan

RESULTS = Path(__file__).resolve().parents[1] / "docs/projects/cloud-rendering/benchmarks/results"
PODS = ("runpod", "runpod-community")


def configured(provider):
    if provider in ("salad", "vast"):
        return check(provider)["ok"]
    if provider in PODS:
        from config import get_runpod_api_key

        return bool(get_runpod_api_key())
    return False


def _pods(provider, now, opts):
    import blender_pod

    cloud = "SECURE" if provider == "runpod" else "COMMUNITY"
    cpu, ram = math.ceil(opts["cpu_cores"]), math.ceil(opts["ram_gib"] * 2**30 / 10**9)
    result = blender_pod.api(
        "GET",
        "catalog/gpus/NVIDIA%20GeForce%20RTX%204090?include=AVAILABILITY&product=POD"
        f"&cloud={cloud}&minRamPerGpu={ram}&minVcpuCountPerGpu={cpu}",
    )
    if result["id"] != "NVIDIA GeForce RTX 4090" or not _positive(result["price"][cloud.lower()]):
        raise ValueError("Unexpected Pod quote")
    available = {"LOW", "MEDIUM", "HIGH"}
    locations = [
        dc["id"]
        for dc in result.get("dataCenters", [])
        if dc["availability"] in available and re.fullmatch("[A-Z0-9-]{1,48}", dc["id"])
    ]
    if not locations and result["availability"] in available and opts["sensitivity"] == "public":
        locations = ["ANY"]
    return [
        {
            "provider": provider,
            "gpu": "4090",
            "backend": "OPTIX",
            "region": region,
            "capacity": 1,
            "vram_gib": result["memory"],
            "ram_gib": opts["ram_gib"],
            "cpu_cores": cpu,
            "gpu_usd_h": result["price"][cloud.lower()],
            "extra_usd_h": blender_pod.STORAGE,
            "source": "RunPod v2 " + cloud,
            "currency": "USD",
            "retrieved": now.isoformat().replace("+00:00", "Z"),
            "expires": (now + timedelta(seconds=120)).isoformat().replace("+00:00", "Z"),
        }
        for region in locations
    ]


def discover(opts):
    """Only contact configured providers in the job allowlist. No scene data leaves the controller."""
    offers, skipped = [], {}
    for provider in opts["providers"]:
        if provider not in PROVIDERS or provider == "modal":
            skipped[provider] = "Supply a priced offline snapshot"
            continue
        if opts["sensitivity"] != "public" and provider != "runpod":
            skipped[provider] = "Private assets excluded"
            continue
        if opts.get("gpu", "4090") != "4090":
            skipped[provider] = "Live discovery supports 4090 only"
            continue
        try:
            if not configured(provider):
                skipped[provider] = "Not configured"
                continue
            now = datetime.now(timezone.utc)
            if provider in PODS:
                rows = _pods(provider, now, opts)
            else:
                with connect(provider) as api:
                    rows = [q.offer for q in api.quotes(now)]
            if not rows:
                skipped[provider] = "No matching inventory"
            offers.extend(rows)
        except (
            CatalogError,
            OSError,
            RuntimeError,
            ValueError,
            KeyError,
            TypeError,
            OverflowError,
        ):
            skipped[provider] = "Catalogue unavailable or invalid"
    return {"offers": inventory(offers), "skipped": skipped}


def timing(report, offer, *, scenario=False):
    """Use medians of complete runs. Amortise incomplete work over all good deliveries."""
    if (
        report["gpu"] not in (offer["gpu"], "RTX " + offer["gpu"] + " (24 GB)")
        or report["backend"] != offer["backend"]
    ):
        return {}
    runs = [r for r in report["runs"] if r["provider"] == offer["provider"]]
    startup, service, unbilled = [], [], []
    lost = delivered = 0
    expected = report["frames"]
    if (
        not isinstance(expected, list)
        or not expected
        or any(type(n) is not int or n < 1 for n in expected)
        or len(set(expected)) != len(expected)
    ):
        raise ValueError("Invalid benchmark frame set")
    for run in runs:
        frames = run.get("frames", run.get("attempts", []))
        good = [f for f in frames if f.get("passes_numeric_gate") is True]
        elapsed = run.get("elapsed_s", 0)
        if not _positive(elapsed, zero=True):
            raise ValueError("Invalid benchmark duration")
        delivered += len(good)
        if not good or [f["frame"] for f in good] != expected or len(good) != len(frames):
            lost += elapsed
            continue
        if not all(_positive(f.get("render_s")) and _positive(f.get("upload_s", 0), zero=True) for f in good):
            raise ValueError("Invalid frame times")
        times = [f["render_s"] + f.get("upload_s", 0) for f in good]
        if not all(_positive(t) for t in times) or sum(times) > elapsed:
            raise ValueError("Invalid frame times")
        overhead = elapsed - sum(times)
        service.append(median(times))
        startup.append(overhead)
        unbilled.append(min(overhead, run.get("first_running_s") or 0) if offer["provider"] == "salad" else 0)
    if not service:
        return {}
    frame = median(service)
    return {
        "startup_s": median(startup),
        "load_s": 0,
        "transfer_s": 0,
        "idle_s": 0,
        "seconds_per_frame": frame,
        "retry_fraction": lost / (delivered * frame),
        "nonbillable_start_s": median(unbilled),
        "samples": len(service),
        "failed_runs": len(runs) - len(service),
        "timing_source": "fireside scenario" if scenario else "matched history",
    }


def live_plan(job, *, history=None, scenario=False):
    doc = job.to_dict()
    if history is not None and (
        not isinstance(history, dict)
        or history.get("eligible_for_prediction") is not True
        or history.get("picture_hash") != job.picture_hash
        or scenario
    ):
        raise ValueError("History must be prediction eligible and match this picture")
    catalog = discover(doc["execution"])
    for row in catalog["offers"]:
        profile = history
        if scenario:
            if row["provider"] in PODS:
                profile = json.loads((RESULTS / "fireside-1080.json").read_text())
                profile.update(gpu="4090", backend="OPTIX")
            else:
                profile = json.loads((RESULTS / "finalists-1080.json").read_text())
        if profile:
            stats = timing(profile, row, scenario=scenario)
            if not stats:
                continue
            row.update(stats)
        # Never turn estimated extras into an authorisation. Explicit bounds remain mandatory.
        if scenario:
            row.update(
                fixed_usd=0,
                worker_usd=(0 if row["provider"] in PODS else 0.000632) + row.get("down_usd_gb", 0) * 0.003,
                output_usd=row.get("up_usd_gb", 0) * 0.2 / 30,
            )
        elif profile:
            costs = profile.get("ancillary", {}).get(row["provider"], {})
            for k in ("fixed_usd", "worker_usd", "output_usd"):
                if not _positive(costs.get(k), zero=True):
                    raise ValueError("Supply all ancillary estimates for matched history")
                row[k] = costs[k]
    result = plan(job, catalog["offers"])
    result.update(catalog)
    result["note"] = (
        "Public fireside what-if only. Different scenes and hosts can vary."
        if scenario
        else "Read-only catalogue. Ranking requires matching performance and cost data."
    )
    if not doc["execution"]["providers"]:
        result["note"] = "Local only. Cloud disabled."
    return result
