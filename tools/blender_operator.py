"""Offline marketplace control rehearsal. Synthetic results never enter a controller store."""

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp
import time

from blender_budget import Approval, Budget, exposure, units
from blender_job import _utc
from blender_state import Journal


def _local_reader(folder, _digest):
    reply = subprocess.run(
        [sys.executable, "-I", "-S", "-B", Path(__file__).with_name("blender_intent_reader.py").resolve()],
        cwd=folder, env={k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ},
        stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=10,
    )
    return reply.stdout


def _record(db, worker, phase):
    """Project one simulated worker into the private receiver's allowlisted format."""
    from blender_intent_reader import encode, validate

    row = db.db.execute(
        """SELECT w.id, w.job, w.provider, w.deadline, w.reserved, w.state, w.handle, s.worker AS marker
           FROM workers w LEFT JOIN market_submissions s ON s.worker=w.id WHERE w.id=?""",
        (worker,),
    ).fetchone()
    if not row or db.db.execute("SELECT COUNT(*) FROM workers WHERE state!='CLOSED'").fetchone()[0] != 1:
        raise ValueError("Expected one outstanding reservation")
    record = dict(format="simulation-v1", worker=worker, provider=row["provider"],
                  binding=sha256(json.dumps([worker, row["job"]]).encode()).hexdigest(),
                  deadline_us=int(row["deadline"] * 1_000_000), held_micro_usd=row["reserved"])
    if phase == "intent":
        if row["state"] != "INTENT" or row["handle"] is not None or row["marker"] is not None:
            raise ValueError("Expected an unsubmitted reservation")
    elif (phase == "receipt" and row["state"] == "PROVISIONING" and row["marker"] == worker
          and row["handle"] == "simulation-" + worker):
        record["receipt"] = row["handle"]
    else:
        raise ValueError("Expected a submitted synthetic worker")
    data = encode(record)
    validate(data, phase)
    return data


def _confirm(db, folder, worker, phase, reader):
    data = _record(db, worker, phase)
    with (folder / (phase + ".json")).open("xb") as stream:
        stream.write(data)
    digest = sha256(data).hexdigest()
    try:
        reply = reader(folder, digest)
    except (OSError, subprocess.SubprocessError):
        raise ValueError(f"Simulation blocked during {phase}. Recovery reader unavailable") from None
    expected = sha256((worker + digest).encode("ascii")).hexdigest()
    if not isinstance(reply, bytes) or reply.strip() != expected.encode("ascii"):
        raise ValueError(f"Simulation blocked during {phase}. Recovery digest mismatch")
    if phase == "receipt" and _record(db, worker, phase) != data:
        raise ValueError("Simulation blocked during receipt. Reservation changed")


def _handoff(db, path, worker, *, reader=_local_reader):
    """Gate one simulated launch on an independent read of the reserved intent."""
    sql = "SELECT * FROM workers WHERE id=?"
    intent = db.db.execute(sql, (worker,)).fetchone()
    folder = Path(mkdtemp(dir=path.parent))
    _confirm(db, folder, worker, "intent", reader)
    with db.transaction() as con:
        current = con.execute(sql, (worker,)).fetchone()
        if (current != intent or current["state"] != "INTENT" or Budget(db).due(current, db.clock())
                or con.execute("SELECT 1 FROM market_submissions WHERE worker=?", (worker,)).fetchone()):
            raise ValueError("Simulation blocked before submission. Reservation changed")
        con.execute("INSERT INTO market_submissions(worker) VALUES(?)", (worker,))
    return folder


def rehearse(job, offer, ceiling, expires, scenario, approval_digest, *, clock=time.time):
    doc = job.to_dict()
    if doc["execution"]["sensitivity"] != "public":
        raise ValueError("Rehearsal requires public inputs")
    if not isinstance(offer, dict) or offer.get("provider") not in ("salad", "vast"):
        raise ValueError("Expected one Salad or Vast offer")
    if offer.get("gpu") != "4090" or offer.get("backend") != "CUDA":
        raise ValueError("Expected a 4090 CUDA offer")
    if offer.get("region") != "ANY":
        raise ValueError("Marketplace placement requires ANY")
    if scenario not in ("complete", "cancel", "recover") or not units(ceiling):
        raise ValueError("Invalid scenario or ceiling")
    now = clock()
    if _utc(expires).timestamp() <= now:
        raise ValueError("Expired simulation approval")
    request = ["simulation-v1", doc, offer, ceiling, expires, scenario]
    digest = sha256(json.dumps(request, sort_keys=True, allow_nan=False).encode()).hexdigest()
    if approval_digest is not None and digest != approval_digest:
        raise ValueError("Simulation approval does not match preview")
    key = doc["id"]
    approval = Approval(key, job.picture_hash, offer["provider"], offer["region"], ceiling, expires)
    result = dict(simulation=True, scenario=scenario, job_id=key, picture_hash=job.picture_hash,
                  provider=approval.provider, region=approval.region, ceiling_usd=ceiling,
                  expires=expires, request_sha256=digest, frames=len(doc["frames"]))
    # Freeze time for this control exercise. There is no render or timing prediction.
    with TemporaryDirectory() as folder:
        path = Path(folder) / "simulation.sqlite"
        progress = []
        attempts = 2 if scenario == "recover" else 1
        for attempt in range(attempts):
            with closing(Journal(path, clock=lambda: now)) as db:
                db.submit(job)
                budget = Budget(db)
                try:
                    worker = budget.reserve(key, offer, approval)
                except ValueError as exc:
                    if not attempt:
                        raise
                    raise ValueError(f"Replacement refused after simulated cleanup: {exc}") from exc
                if approval_digest is None:
                    hold = db.db.execute("SELECT reserved FROM workers").fetchone()[0]
                    return dict(result, preview=True, first_hold_usd=hold / 1e6)
                checkpoint = _handoff(db, path, worker)
                progress.append(dict(action="resume" if attempt else "submit", intent_acknowledged=True,
                                     **db.status(key)))
                budget.record(worker, "PROVISIONING", handle="simulation-" + worker)
                try:
                    _confirm(db, checkpoint, worker, "receipt", _local_reader)
                    progress[-1]["receipt_acknowledged"] = True
                    budget.record(worker, "READY")
                    _simulate(db, budget, key, worker, scenario if not attempt else "complete", progress)
                finally:
                    budget.record(worker, "CLOSED")
                workers = list(db.db.execute("SELECT * FROM workers"))
                progress.append(dict(action="cleanup", **db.status(key)))
                if db.row(key)["state"] != "RENDERING":
                    break
        return dict(result, preview=False, progress=progress, state=progress[-1]["state"],
                    active_workers=sum(w["state"] != "CLOSED" for w in workers),
                    simulated_holds_usd=sum(map(exposure, workers)) / 1e6)


def _simulate(db, budget, key, worker, scenario, progress):
    budget.record(worker, "BUSY")
    # Leave the last frame for interruption even with a one-frame request.
    interrupt_at = min(1, db.status(key)["frames"] - 1)
    completed = 0
    while leases := db.claim(key, worker):
        for index, lease in enumerate(leases):
            if scenario != "complete" and completed == interrupt_at:
                if scenario == "cancel":
                    db.cancel(key)
                else:
                    db.finish(lease, error="WORKER_LOST")
                    db.release(leases[index + 1:])
                    db.refresh(key)
                action = "cancel" if scenario == "cancel" else "lost"
                progress.append(dict(action=action, **db.status(key)))
                return
            db.finish(lease, digest=sha256(f"simulation-{lease.frame}".encode()).hexdigest())
            completed += 1
        if completed == len(leases):
            progress.append(dict(action="first_batch", **db.status(key)))
    if db.row(key)["state"] == "FINALISING":
        db.complete(key)
