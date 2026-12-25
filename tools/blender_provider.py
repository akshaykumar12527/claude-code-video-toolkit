"""Capabilities, offline quotes and attempt interfaces for Blender batches."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
import re
from typing import ContextManager, Protocol

from blender_job import _utc


@dataclass(frozen=True)
class Capabilities:
    model: str
    persistent: bool
    interruptible: bool
    scales_to_zero: bool
    discovery: str
    status: str


PROVIDERS = {
    "runpod": Capabilities("rental", True, False, False, "catalog", "secure-studio"),
    "runpod-community": Capabilities("rental", True, False, False, "catalog", "public-trial"),
    "modal": Capabilities("function", False, True, True, "published", "research"),
    "salad": Capabilities("group", True, True, True, "classes", "public-trial"),
    "vast": Capabilities("rental", True, True, False, "offers", "public-trial"),
}


class FrameWorker(Protocol):
    def render(self, request: dict) -> dict: ...


class Rental(Protocol):
    def open(self, job) -> ContextManager[FrameWorker]: ...


class Function(Protocol):
    def submit(self, request: dict) -> str: ...
    def result(self, handle: str) -> dict: ...
    def cancel(self, handle: str) -> None: ...


def providers():
    return {key: asdict(value) for key, value in PROVIDERS.items()}


def _positive(value, zero=False):
    return type(value) in (float, int) and 0 <= value < 2**63 and math.isfinite(value) and (zero or value > 0)


def inventory(offers):
    """Expose hardware and prices only. Never echo arbitrary provider payloads."""
    if not isinstance(offers, list) or not all(isinstance(item, dict) for item in offers):
        raise ValueError("Expected an array of offers")
    rows = []
    for item in offers:
        row = {}
        for key in (
            "provider",
            "gpu",
            "backend",
            "region",
            "source",
            "currency",
            "retrieved",
            "expires",
        ):
            value = item.get(key)
            if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9._ +:/()-]{1,160}", value):
                row[key] = value
        for key in (
            "capacity",
            "vram_gib",
            "ram_gib",
            "cpu_cores",
            "gpu_usd_h",
            "extra_usd_h",
            "fixed_usd",
            "startup_s",
            "load_s",
            "transfer_s",
            "idle_s",
            "retry_fraction",
            "seconds_per_frame",
            "reliability",
            "power_w",
            "down_usd_gb",
            "up_usd_gb",
            "available_s",
            "reported_stock",
            "samples",
            "failed_runs",
            "nonbillable_start_s",
            "worker_usd",
            "output_usd",
        ):
            if _positive(item.get(key), zero=True):
                row[key] = item[key]
        if item.get("timing_source") in ("fireside scenario", "matched history"):
            row["timing_source"] = item["timing_source"]
        rows.append(row)
    return rows


def assess(doc, offer, now):
    """Report every exclusion. A price snapshot can never authorise a rental."""
    opts = doc["execution"]
    reasons = []
    provider, gpu = offer.get("provider"), offer.get("gpu")
    if provider not in opts["providers"] or provider not in PROVIDERS:
        reasons.append("provider outside allowlist")
    if opts["sensitivity"] != "public" and (
        provider in ("salad", "vast", "runpod-community") or offer.get("region") == "ANY"
    ):
        reasons.append("private assets excluded from marketplace trials")
    if offer.get("region") not in opts["regions"] and not (
        offer.get("region") and opts["sensitivity"] == "public" and "ANY" in opts["regions"]
    ):
        reasons.append("region outside allowlist")
    if not gpu or (opts.get("gpu") and gpu != opts["gpu"]):
        reasons.append("GPU mismatch")
    if offer.get("backend") not in opts["backends"]:
        reasons.append("unsupported backend")
    for key in ("vram_gib", "ram_gib", "cpu_cores"):
        if not _positive(offer.get(key)) or offer[key] < opts[key]:
            reasons.append(f"insufficient or unknown {key}")
    if not _positive(offer.get("gpu_usd_h")) or offer["gpu_usd_h"] > opts["max_hourly_usd"]:
        reasons.append("unknown or excessive GPU rate")
    if offer.get("currency") != "USD" or not offer.get("source"):
        reasons.append("missing USD price source")
    try:
        if not _utc(offer.get("retrieved")) <= now < _utc(offer.get("expires")):
            reasons.append("stale or future quote")
    except ValueError:
        reasons.append("missing quote timestamps")
    capacity = offer.get("capacity")
    if type(capacity) is not int or capacity < 1:
        reasons.append("capacity unknown or unavailable")
    for key in (
        "extra_usd_h",
        "fixed_usd",
        "startup_s",
        "load_s",
        "transfer_s",
        "idle_s",
        "retry_fraction",
        "seconds_per_frame",
    ):
        if not _positive(offer.get(key), zero=key != "seconds_per_frame"):
            reasons.append(f"missing or invalid {key}")
    return reasons


def plan(job, offers, now=None):
    """Compare discrete worker counts. Include idle tails and all failed work in estimates."""
    now = now or datetime.now(timezone.utc)
    doc = job.to_dict()
    opts = doc["execution"]
    count = len(doc["frames"])
    choices, rejected = [], []
    for index, offer in enumerate(inventory(list(offers))):
        reasons = assess(doc, offer, now)
        candidates = []
        if not reasons:
            startup = offer["startup_s"] + offer["load_s"] + offer["transfer_s"]
            rate = offer["gpu_usd_h"] + offer["extra_usd_h"]
            limit = opts["max_seconds"]
            if "deadline" in opts:
                limit = min(limit, (_utc(opts["deadline"]) - now).total_seconds())
            batch = opts["batch_size"]
            for workers in range(
                1,
                min(offer["capacity"], opts["max_workers"], math.ceil(count / batch)) + 1,
            ):
                # Full batches on the busiest worker, followed by any partial last batch.
                full, remainder = divmod(count, batch * workers)
                longest = full * batch + min(batch, remainder)
                seconds = (
                    startup
                    + longest * offer["seconds_per_frame"] * (1 + offer["retry_fraction"])
                    + offer["idle_s"]
                )
                billable = seconds - min(startup, offer.get("nonbillable_start_s", 0))
                extras = (
                    offer["fixed_usd"]
                    + workers * offer.get("worker_usd", 0)
                    + count * offer.get("output_usd", 0)
                )
                cost = workers * billable * rate / 3600 + extras
                if (
                    cost <= 0
                    or seconds <= 0
                    or seconds > min(limit, offer.get("available_s", limit))
                    or cost > opts["budget_usd"]
                    or offer["startup_s"] > opts["provision_seconds"]
                ):
                    continue
                candidates.append(
                    dict(
                        offer=index,
                        provider=offer["provider"],
                        gpu=offer["gpu"],
                        backend=offer["backend"],
                        region=offer["region"],
                        billable_s_per_worker=billable,
                        ancillary_usd=extras,
                        samples=offer.get("samples"),
                        failed_runs=offer.get("failed_runs"),
                        timing_source=offer.get("timing_source", "supplied estimates"),
                        workers=workers,
                        seconds=seconds,
                        usd=cost,
                        usd_per_frame=cost / count,
                        provisional=True,
                        source=offer["source"],
                        retrieved=offer["retrieved"],
                    )
                )
            if not candidates:
                reasons.append("budget, duration, provisioning limit or deadline exceeded")
        if reasons:
            rejected.append(dict(offer=index, reasons=reasons))
        choices.extend(candidates)
    if choices:
        cheap = min(c["usd"] for c in choices)
        fast = min(c["seconds"] for c in choices)
        for c in choices:
            c["score"] = {
                "cheapest": c["usd"],
                "fastest": c["seconds"],
                "manual": c["usd"],
                "balanced": (c["usd"] / cheap + c["seconds"] / fast) / 2,
            }[opts["strategy"]]
        choices = [c for c in choices if math.isfinite(c["score"])]
        choices.sort(key=lambda c: (c["score"], c["usd"], c["seconds"]))
    fallback = next((c for c in choices if c["provider"] != choices[0]["provider"]), None)
    return dict(
        dry_run=True,
        fallback=fallback,
        strategy=opts["strategy"],
        frames=count,
        picture_hash=job.picture_hash,
        best=choices[0] if choices else None,
        choices=choices,
        rejected=rejected,
        note="Local only. Cloud disabled."
        if not opts["providers"]
        else "Offline estimates only"
        if offers
        else "No offers supplied. Prices and capacity unknown.",
    )


@contextmanager
def function_worker(function: Function):
    """Adapt single calls to frame dispatch, cancelling unresolved handles on error."""

    class Calls:
        def render(self, request):
            handle = function.submit(request)
            try:
                return function.result(handle)
            except BaseException:
                function.cancel(handle)
                raise

    yield Calls()
