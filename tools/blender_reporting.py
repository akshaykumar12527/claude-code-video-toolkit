"""Read-only cost and recovery views of a controller journal."""

from blender_budget import Budget, exposure


def _lease_times(db, key, windows, now):
    # Batches share one GPU. Count the union of each type of interval per worker.
    previous = {}
    durations = {}
    failed_count = 0
    unknown_owner = expired = False
    for attempt in db.db.execute(
        "SELECT owner,started,ended,expires,outcome FROM attempts WHERE job=? ORDER BY started", (key,)
    ):
        owner = attempt["owner"]
        failed = attempt["outcome"] not in (None, "COMPLETED")
        failed_count += int(failed)
        if owner not in windows:
            unknown_owner = True
            continue
        start, end = windows[owner]
        end = min(end, attempt["expires"])
        if attempt["ended"] is None and attempt["expires"] <= now:
            expired = True
        if attempt["ended"] is not None:
            end = min(end, attempt["ended"])
        for kind in ("leased", "failed" if failed else "live_or_completed"):
            slot = (owner, kind)
            left = max(previous.get(slot, start), attempt["started"])
            durations[slot] = durations.get(slot, 0) + max(0, end - left)
            previous[slot] = max(left, end)
    return durations, failed_count, unknown_owner, expired


def enrich(db, key, status, rows):
    now = db.clock()
    budget = Budget(db)
    prices = {}
    if db.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='worker_prices'").fetchone():
        prices = {p["worker"]: dict(p) for p in db.db.execute(
            "SELECT p.* FROM worker_prices p JOIN workers w ON p.worker=w.id WHERE w.job=?", (key,)
        )}
    windows = {w["id"]: (w["started"], w["ended"] if w["ended"] is not None else now) for w in rows}
    durations, failed_count, unknown_owner, expired = _lease_times(db, key, windows, now)
    estimates, settled, wasted = [], [], []
    hours, gaps, failed_only = [], [], []
    active_rate = 0
    can_project = (status["state"] == "RENDERING" and status["valid"] > 0 and status["elapsed_s"] > 0
                   and status["outstanding"] > 0 and status["eta_s"] is not None
                   and not status["counts"].get("FAILED") and not expired)
    for row, view in zip(rows, status["workers"], strict=True):
        price = prices.get(row["id"], {})
        rate = price.get("hourly")
        seconds = max(0, windows[row["id"]][1] - row["started"])
        closed = row["state"] == "CLOSED"
        cleanup = not closed and (row["state"] == "CLEANUP_REQUIRED" or budget.due(row, now))
        released = closed and row["reserved"] == 0 and row["billed"] == 0
        if released:
            rate = 0
        if closed and not released and not row["handle"]:
            # Operator review time is not a rental duration.
            rate = None
        # Whole-job throughput cannot predict a smaller replacement wave.
        if closed and (row["id"], "leased") in durations:
            can_project = False
        if not closed:
            if (cleanup or not row["handle"] or row["state"] not in ("READY", "BUSY") or rate is None
                    or now + (status["eta_s"] or 0) > row["deadline"]):
                can_project = False
            else:
                active_rate += rate
        gpu_hours = gap = loss = None
        if released or row["handle"]:
            duration = 0 if released else seconds
            gpu_hours = duration / 3600
            hours.append(gpu_hours)
            if not unknown_owner:
                leased = min(duration, durations.get((row["id"], "leased"), 0))
                gap = duration - leased
                loss = max(0, leased - durations.get((row["id"], "live_or_completed"), 0))
                gaps.append(gap)
                failed_only.append(loss)
        if rate is not None:
            estimates.append(seconds * rate / 3600)
            lost = durations.get((row["id"], "failed"), 0)
            # Concurrent leases in one batch can overlap.
            wasted.append(min(seconds, lost) * rate / 3600)
        if released or (price.get("settled") is not None and price["settled"] == row["billed"]):
            settled.append(row["billed"] / 1e6)
        view.update(
            estimated_gpu_hours=gpu_hours, unleased_s=gap, failed_only_s=loss,
            cleanup_required=cleanup, age_s=max(0, now - row["seen"]), hourly_usd=rate,
            quoted_at=price.get("retrieved"), elapsed_s=seconds,
            posted_usd=None if row["billed"] is None else row["billed"] / 1e6,
        )

    def total(values):
        return round(sum(values), 8) if rows and len(values) == len(rows) else None

    actual = total(settled)
    compute = total(estimates)
    projected = None
    if compute is not None and not unknown_owner:
        if status["state"] == "COMPLETED" and all(w["state"] == "CLOSED" for w in rows):
            projected = compute
        elif can_project and active_rate and now + status["eta_s"] <= db.cutoff(key):
            projected = round(sum(estimates) + active_rate * status["eta_s"] / 3600, 8)
    status.update(
        estimated_gpu_hours=total(hours),
        unleased_s=total(gaps),
        failed_only_s=total(failed_only),
        projected_compute_usd=projected,
        estimated_compute_per_frame_usd=(
            sum(estimates) / status["valid"] if compute is not None and status["valid"] and len(hours) == len(rows)
            and not unknown_owner else None
        ),
        active_workers=sum(w["state"] != "CLOSED" for w in rows),
        cleanup_required=sum(w["cleanup_required"] for w in status["workers"]),
        committed_usd=sum(map(exposure, rows)) / 1e6,
        estimated_compute_usd=compute,
        failed_attempts=failed_count,
        estimated_failed_lease_usd=None if unknown_owner else total(wasted),
        settled_usd=actual,
        settled_per_frame_usd=actual / status["valid"] if actual is not None and status["valid"] else None,
    )
    if status["state"] in ("CANCELLED", "FAILED"):
        status["eta_s"] = None


def display(data):
    if isinstance(data, list):
        return "\n".join(f"{e['seq']} {e['at']} {e['kind']} {e['number'] or ''}".rstrip() for e in data)

    def number(field):
        value = data[field]
        return "unknown" if value is None else f"{value:.6f}"

    lines = [
        f"{data['id']}  {data['state']}  {data['valid']}/{data['frames']} frames",
        f"ETA seconds {number('eta_s')}  retries {data['retries']}  failed attempts {data['failed_attempts']}",
        f"Workers open {data['active_workers']}  cleanup required {data['cleanup_required']}",
        f"Estimated GPU hours {number('estimated_gpu_hours')}  unleased seconds {number('unleased_s')}  "
        f"failed-only seconds {number('failed_only_s')}",
        f"USD committed {number('committed_usd')}  job limit {number('budget_usd')}",
        f"USD compute estimate {number('estimated_compute_usd')}  failed leases {number('estimated_failed_lease_usd')}",
        f"USD compute per frame {number('estimated_compute_per_frame_usd')}  projected compute {number('projected_compute_usd')}",
        f"USD posted {number('posted_usd')}  settled {number('settled_usd')}  per frame {number('settled_per_frame_usd')}",
    ]
    for worker in data["workers"]:
        lines.append(f"{worker['provider']} {worker['gpu']} {worker['state']}  last update {worker['age_s']:.0f}s ago")
    return "\n".join(lines)
