"""Supervised public marketplace trials. One provider, one journal, no replacement starts."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from blender_budget import Budget
from blender_channel import Channel
from blender_market import (
    Marketplace,
    _render_batches,
    _WavePreflight,
    allocation,
    connect,
)
from blender_session import lock
from blender_state import Journal
from blender_storage import PrivateStore


def _check_holds(db, approval, offers, terms):
    """Replay all holds on a snapshot before risking a partial launch."""
    with closing(Journal(":memory:", db.clock)) as trial:
        db.db.backup(trial.db)
        budget = Budget(trial)
        for i, quote in enumerate(offers):
            name = budget.reserve(
                approval.job_id, {**terms, **quote.offer}, approval, address=quote.address
            )
            budget.record(name, "PROVISIONING", handle=str(i))


def run_pair(approval, job, offers, terms, channel, *, sleep=time.sleep):
    return _dispatch(approval, job, tuple(offers), terms, channel, sleep, 2)


def run_four(approval, job, offers, terms, channel, *, sleep=time.sleep, alternates=()):
    """Supervised intermediate benchmark. No automatic expansion or replacement."""
    return _dispatch(approval, job, tuple(offers), terms, channel, sleep, 4, tuple(alternates))


def run_salad_wave(approval, job, offers, terms, channel, *, sleep=time.sleep, staggered=False):
    """Supervised Salad scaling trial. Start long timelines as each worker arrives."""
    if approval.provider != "salad" or type(staggered) is not bool:
        raise ValueError("Ten live workers require Salad")
    offers = tuple(offers)
    if len(offers) != 10 and not (staggered and len(offers) in (2, 4)):
        raise ValueError("Expected ten workers or a staggered pair or four")
    return _dispatch(approval, job, offers, terms, channel, sleep, len(offers),
                     salad_wave=True, staggered=staggered)


def _dispatch(approval, job, offers, terms, channel, sleep, count, alternates=(), *, salad_wave=False, staggered=False):
    if len(offers) != count:
        size = {2: "two", 4: "four", 10: "ten"}[count]
        raise ValueError(f"Live dispatch requires exactly {size} offers")
    if alternates and (approval.provider != "vast" or any(
        q.offer["provider"] != "vast" for q in alternates
    )):
        raise ValueError("Only Vast accepts alternate listings")
    db = channel.db
    path = db.db.execute("PRAGMA database_list").fetchone()[2]
    if not path:
        raise ValueError("A durable worker journal is required")

    with lock(Path(path + ".market.lock")):
        return _run(
            approval, job, offers, terms, channel, sleep, path, connector=connect,
            alternates=alternates, salad_wave=salad_wave, staggered=staggered,
        )


def _run(approval, job, offers, terms, channel, sleep, path, *, connector, alternates=(),
         salad_wave=False, staggered=False):
    """Require explicit admission for a ten-worker live trial."""
    count = len(offers)
    wave_size = count == 10 or (staggered and count in (2, 4))
    supervised = salad_wave and wave_size and approval.provider == "salad" and not alternates
    db = channel.db
    doc = job.to_dict()
    key = doc["id"]
    opts = doc["execution"]
    if (
        db.load(key) != job
        or channel.job != job
        or approval.job_id != key
        or approval.provider not in ("vast", "salad")
        or not 2 <= count <= 10
        or (count not in (2, 4) and not supervised and connector is connect)
        or ((salad_wave or staggered) and not supervised)
        or opts["max_workers"] != (10 if supervised else count)
        or opts["sensitivity"] != "public"
    ):
        raise ValueError("Expected matching supervised public workers on one journal")
    if db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
        raise ValueError("Reconcile open workers before starting a group")
    channel.recover(dispatch=True)
    channel.queue.outputs.inspect(db)
    db.refresh(key)
    if db.row(key)["state"] == "FINALISING":
        db.complete(key)
    if db.row(key)["state"] not in ("QUEUED", "RENDERING"):
        return db.status(key)
    counts = db.status(key)["counts"]
    pending = counts.get("PENDING", 0) + counts.get("RETRY_PENDING", 0)
    if counts.get("LEASED") or pending <= (count - 1) * opts["batch_size"]:
        raise ValueError("Need an available batch for every worker")
    with TemporaryDirectory(dir=channel.folder) as temp:
        wave = _WavePreflight(job, channel.root, Path(temp)) if supervised else None
    _check_holds(db, approval, offers, terms)
    if alternates:
        pool = (*offers, *alternates)
        if len({q.address for q in pool}) != len(pool) or any(
            q.offer["extra_usd_h"] != 0 for q in pool
        ):
            raise ValueError("Require distinct Vast listings with one common hold")
        # Each hold uses the job hourly ceiling and identical fixed allowance.
        # Rehearse each spare in the final slot before risking a partial launch.
        for spare in alternates:
            _check_holds(db, approval, (*offers[:-1], spare), terms)
    stop = threading.Event()
    drained = threading.Event()
    # Each receipt permits exactly one successor. Keep the reservation/create
    # window serial while allowing readiness polling and rendering to overlap.
    receipts = [threading.Event() for _ in offers]
    ready = threading.Barrier(count)
    claimed = threading.Barrier(count)

    def abort():
        stop.set()
        ready.abort()
        claimed.abort()
        for receipt in receipts:
            receipt.set()

    def serve(index):
        try:
            receipt_wait = opts["provision_seconds"] if supervised else 120
            if index and (not receipts[index - 1].wait(receipt_wait) or stop.is_set()):
                raise InterruptedError("Earlier submission failed")
            if drained.is_set():
                return
            with (
                closing(Journal(path, db.clock)) as local,
                connector(approval.provider) as api,
                TemporaryDirectory(dir=channel.folder) as temp,
            ):
                if count not in (2, 4) and not supervised and isinstance(api, Marketplace):
                    raise ValueError("Larger rehearsals require simulated providers")
                budget = Budget(local)
                store = PrivateStore(channel.client, channel.store.bucket, job, clock=local.clock, journal=local)
                launch = Channel(job, channel.root, Path(temp), store)
                with allocation(
                    api, budget, approval, job, offers[index], terms, launch,
                    sleep=sleep, stop=stop, provisioned=receipts[index], alternates=alternates, wave=wave,
                    require_work=staggered,
                ) as worker:
                    if worker is None:
                        # Release waiting successors without aborting active renders.
                        drained.set()
                        for receipt in receipts[index:]:
                            receipt.set()
                        return
                    if not staggered:
                        ready.wait(timeout=max(0, min(opts["idle_seconds"], worker.end - local.clock())))
                    budget.record(worker.name, "BUSY")
                    batch = local.claim(key, worker.name, finalise=False)
                    if staggered and not batch:
                        return
                    try:
                        if not batch:
                            raise RuntimeError("No work available")
                        if not staggered:
                            claimed.wait(timeout=min(15, opts["lease_seconds"] / 2))
                    except BaseException:
                        local.release(batch)
                        raise
                    drain = terms["seconds_per_frame"] + terms["transfer_s"] if staggered else 0
                    _render_batches(worker, budget, key, sleep, first=batch, drain_seconds=drain)
        except BaseException:
            abort()
            raise

    with ThreadPoolExecutor(max_workers=count) as pool:
        try:
            futures = [pool.submit(serve, i) for i in range(count)]
            wait(futures)
        except BaseException:
            abort()
            db.cancel(key)
            raise
    errors = [future.exception() for future in futures if future.exception()]
    if db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
        raise RuntimeError("Reconcile group rentals before retrying")
    db.refresh(key)
    if db.row(key)["state"] == "FINALISING" and not channel.queue.outputs.inspect(db):
        db.complete(key)
    if errors:
        # Keep a completed job even when one worker failed. Surface the failed call separately.
        secondary = (threading.BrokenBarrierError, InterruptedError)
        raise next((e for e in errors if not isinstance(e, secondary)), errors[0])
    return db.status(key)
