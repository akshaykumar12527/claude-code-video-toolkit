"""Recheck local U9 evidence and emit aggregate numbers without private paths or IDs."""

import json
import math
from statistics import median

from warm_client import ROOT, c, p, w
from warm_delivery import receipts, inspect_movie


def projection(minutes, fixed, seconds, rate):
    # Keep one full request timeout and the controller shutdown margin free.
    capacity = math.floor((3600 - 360 - 150 - fixed) / seconds)
    if capacity < 1:
        raise ValueError("No safe projected capacity")
    leases = math.ceil(minutes * 60 / capacity)
    elapsed = leases * fixed + minutes * 60 * seconds
    return dict(minutes=minutes, capacity=capacity, leases=leases,
                estimated_seconds=elapsed, estimated_usd=elapsed * rate / 3600,
                reserved_usd=leases * rate)


def report():
    job = c.read(ROOT / "job.json")
    e, = [e for e in c.read(p.LEDGER) if e["name"] == job["name"] and e.get("warm_series")]
    if e["status"] != "terminated":
        raise RuntimeError("Confirm termination first")
    rows = receipts(60)
    start = e["started"]
    rate = e["rate"] + c.STORAGE
    first = rows[0]["started"]
    last = rows[-1]["accepted"]
    stop = start + e["elapsed_s"]
    if not start <= first < last <= stop:
        raise ValueError("Invalid lease times")
    parts = []
    for count in (10, 30, 60):
        movie = ROOT / f"series-{count}.mp4"
        delivery = c.read(movie.with_suffix(".json"))
        qc = inspect_movie(movie, count)
        if c.digest(movie) != delivery["sha256"]:
            raise ValueError("Movie changed")
        subset = rows[:count]
        elapsed = subset[-1]["accepted"] - first
        memory = [r[k] for r in subset for k in ("before", "after")]
        parts.append(dict(
            shots=count, selected=count * 30,
            rendered=sum(b-a for a, b in (r["bounds"] for r in subset)),
            warm_s=elapsed, warm_frames_per_min=count * 1800 / elapsed,
            lease_to_frames_s=subset[-1]["accepted"] - start,
            lease_to_movie_s=delivery["finished"] - start,
            delivery_s=delivery["finished"] - delivery["started"],
            packet_bytes=sum(r["packet_bytes"] for r in subset),
            changed_tiles=sum(r["changed"] for r in subset),
            max_rgb_mae=max(r["worst"] for r in subset),
            max_rgb_error=max(r["peak"] for r in subset),
            final_memory=memory[-1], high_sample={k:max(m[k] for m in memory) for k in memory[0]},
            **qc))
    gaps = [b["started"]-a["accepted"] for a,b in zip(rows, rows[1:])]
    rejected = ROOT / "rejected.json"
    failure = {}
    if rejected.exists():
        attempt = c.read(rejected)
        if attempt["index"] != 2 or attempt["pid"] != rows[0]["pid"]:
            raise ValueError("Unexpected rejected shot")
        failure = dict(shot=3, bounds=attempt["bounds"], packet_bytes=attempt["packet_bytes"],
                       mae=attempt["mae"], peak=attempt["peak"],
                       retry_delay_s=rows[2]["started"] - attempt["started"])
    duration = [r["accepted"] - r["started"] for r in rows]
    if min(gaps) < 0 or min(duration) <= 0 or any(
        r["bounds"] != w.bounds(i) or r["worst"] > .001 or r["peak"] > 128
        for i, r in enumerate(rows)
    ):
        raise ValueError("Unverified shot")
    retry = failure.get("retry_delay_s", 0)
    fixed = e["elapsed_s"] - (last - first)
    steady = (last - first - retry) / 60
    info = {k:e[k] for k in ("region", "model", "build", "upload_bytes", "ready_s",
            "engine_s", "project_s", "editor_s", "elapsed_s", "estimated_usd", "reserved_usd")}
    return dict(provider="RunPod Secure", lease=info, hourly_usd=rate,
                ready_to_first_s=first-start-e["ready_s"], termination_s=stop-last,
                before=rows[0]["before"], milestones=parts, rejected=failure,
                steady_shot_s=steady, fixed_s=fixed,
                restart_gaps_s=[gaps[9], gaps[29]], all_gaps_s=sum(gaps),
                median_shot_s=median(duration), slowest_shot_s=max(duration),
                worker_request_s=sum(r["end"]-r["begin"] for r in rows),
                worker_pack_s=sum(r["packed"]-r["end"] for r in rows),
                local_reconstruction_s=sum(r["accepted"]-r["received"] for r in rows),
                projected=[projection(n, fixed, steady, rate) for n in (5, 10)],
                with_repeat_failure=[projection(n, fixed, (last-first)/60, rate)
                                     for n in (5, 10)])


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, allow_nan=False))
