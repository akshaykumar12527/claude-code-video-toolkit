"""Conservative local spend reservations. Values in SQLite are integer micro-USD."""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
from uuid import uuid4

from blender_job import _utc
from blender_provider import assess


@dataclass(frozen=True)
class Approval:
    job_id: str
    picture_hash: str
    provider: str
    region: str
    ceiling_usd: float
    expires: str
    allow_private: bool = False


def units(value, *, reserve=False):
    if type(value) not in (int, float, Decimal) or not 0 <= value <= 10**12:
        raise ValueError("Invalid USD value")
    scaled = Decimal(str(value)) * 1_000_000
    return int(scaled.to_integral_value(rounding=ROUND_CEILING)) if reserve else int(scaled)


def exposure(row):
    # Partial and delayed receipts cannot release a reservation.
    return max(row["reserved"], row["billed"] or 0)


def worker_hold(hourly, extra_hourly, seconds, fixed):
    rate = Decimal(str(hourly)) + Decimal(str(extra_hourly))
    return units(rate * Decimal(str(seconds)) / 3600 + Decimal(str(fixed)), reserve=True)


def headroom(journal, *, provider, ceiling, workers, hourly, seconds, fixed):
    """Project full-duration holds for a new job. No price lookup or reservation."""
    if type(workers) is not int or not 1 <= workers <= 100000:
        raise ValueError("Invalid worker count")
    if type(seconds) is not int or not 1 <= seconds <= 31536000:
        raise ValueError("Invalid duration")
    for value in (ceiling, hourly, fixed):
        units(value)
    if not hourly or not ceiling:
        raise ValueError("Specify a positive hourly maximum and ceiling")
    rows = journal.db.execute("SELECT provider,state,reserved,billed FROM workers").fetchall()
    if any(w["provider"] != provider for w in rows):
        raise ValueError("Use the matching single-provider journal")
    cap = units(ceiling)
    committed = sum(map(exposure, rows))
    per_worker = worker_hold(hourly, 0, seconds, fixed)
    total = committed + workers * per_worker
    unresolved = sum(w["state"] != "CLOSED" for w in rows)
    return {
        "dry_run": True,
        "provider": provider,
        "workers": workers,
        "open_workers": unresolved,
        "ceiling_usd": cap / 1e6,
        "committed_usd": committed / 1e6,
        "uncommitted_usd": max(0, cap - committed) / 1e6,
        "worker_hold_usd": per_worker / 1e6,
        "new_holds_usd": workers * per_worker / 1e6,
        "required_ceiling_usd": total / 1e6,
        "shortfall_usd": max(0, total - cap) / 1e6,
        "fits_budget": total <= cap,
        "requires_reconciliation": bool(unresolved),
        "note": "Reservation model only. No rental, capacity check or spending approval.",
    }


class Budget:
    def __init__(self, journal):
        self.journal = journal

    def reserve(self, key, offer, approval, *, address=None, require_work=False):
        with self.journal.transaction() as db:
            job = self.journal.load(key)
            doc = job.to_dict()
            opts = doc["execution"]
            now = self.journal.clock()
            dt = datetime.fromtimestamp(now, timezone.utc)
            if (
                not isinstance(approval, Approval)
                or approval.job_id != key
                or approval.picture_hash != job.picture_hash
                or approval.provider != offer.get("provider")
                or approval.region != offer.get("region")
                or (opts["sensitivity"] != "public" and approval.allow_private is not True)
                or assess(doc, offer, dt)
            ):
                raise ValueError("Missing approval, unsafe placement or invalid quote")
            row = self.journal.row(key)
            if row["state"] not in ("QUEUED", "RENDERING"):
                raise ValueError("Job closed")
            # A staggered peer can claim the last batch while we fetch a quote.
            # Test this under the same write lock that would commit the hold.
            if require_work and not db.execute(
                "SELECT 1 FROM frames WHERE job=? AND state IN ('PENDING','RETRY_PENDING') LIMIT 1",
                (key,),
            ).fetchone():
                return None
            end = (row["started"] if row["started"] is not None else now) + opts["max_seconds"]
            if "deadline" in opts:
                end = min(end, _utc(opts["deadline"]).timestamp())
            end = min(end, _utc(approval.expires).timestamp())
            if end <= now + offer["startup_s"] or offer["startup_s"] > opts["provision_seconds"]:
                raise ValueError("Insufficient time to provision")
            # Offer must bound all ancillary costs, including failed transfers and cleanup.
            if offer.get("bounded_extras") is not True:
                raise ValueError("Unbounded ancillary charges")
            amount = worker_hold(
                opts["max_hourly_usd"], offer["extra_usd_h"], end - now, offer["fixed_usd"]
            )
            workers = list(db.execute("SELECT * FROM workers"))
            if any(w["state"] in ("INTENT", "CLEANUP_REQUIRED") for w in workers):
                raise ValueError("Reconcile pending workers first")
            own = [w for w in workers if w["job"] == key]
            active = [w for w in own if w["state"] != "CLOSED"]
            competing = active
            if approval.provider == "vast" and address:
                # A Vast listing is one particular GPU. A different listing has its own capacity.
                taken = dict(db.execute("SELECT worker,address FROM worker_offers"))
                competing = [w for w in active if taken.get(w["id"], address) == address]
            if (
                len(active) >= opts["max_workers"]
                or any(w["provider"] != approval.provider for w in active)
                or sum(w["gpu"] == offer["gpu"] for w in competing) >= offer["capacity"]
            ):
                raise ValueError("Worker limit or provider conflict")
            if sum(map(exposure, own)) + amount > units(opts["budget_usd"]) or sum(
                map(exposure, workers)
            ) + amount > min(units(opts["project_budget_usd"]), units(approval.ceiling_usd)):
                raise ValueError("Budget exhausted")
            worker = "studio-" + uuid4().hex[:16]
            db.execute("UPDATE jobs SET started=coalesce(started,?) WHERE id=?", (now, key))
            db.execute(
                """INSERT INTO workers(id,job,provider,gpu,state,started,deadline,seen,reserved)
                          VALUES(?,?,?,?,'INTENT',?,?,?,?)""",
                (worker, key, approval.provider, offer["gpu"], now, end, now, amount),
            )
            db.execute(
                "INSERT INTO worker_prices(worker,hourly,retrieved) VALUES(?,?,?)",
                (worker, offer["gpu_usd_h"] + offer["extra_usd_h"], offer["retrieved"]),
            )
            if approval.provider == "vast" and address:
                db.execute("INSERT INTO worker_offers VALUES(?,?)", (worker, address))
            self.journal.event(key, "RESERVED")
            return worker

    def reject(self, worker, receipt):
        """Release only a definite pre-allocation denial recorded by the studio lease."""
        from blender_pod import rejected

        if not (
            receipt.get("name") == worker
            and rejected(receipt)
            and receipt.get("http_status") in (400, 401, 402, 403, 404, 405, 409, 413, 415, 422, 429)
        ):
            raise ValueError("No definite rejection")
        self._release_unallocated(worker, "REJECTED")

    def _release_unallocated(self, worker, reason):
        with self.journal.transaction() as db:
            row = db.execute("SELECT * FROM workers WHERE id=?", (worker,)).fetchone()
            if (
                not row
                or not (row["provider"] in ("runpod", "runpod-community") or
                        (row["provider"] in ("salad", "vast") and reason == "NOT_SUBMITTED"
                         and row["state"] == "INTENT"))
                or db.execute("SELECT 1 FROM market_submissions WHERE worker=?", (worker,)).fetchone()
                or row["handle"]
                or row["billed"]
                or row["state"] not in ("INTENT", "CLEANUP_REQUIRED")
            ):
                raise ValueError("Cannot release allocated worker")
            db.execute(
                "UPDATE workers SET state='CLOSED',reserved=0,billed=0,ended=? WHERE id=?",
                (self.journal.clock(), worker),
            )
            self.journal.event(row["job"], reason)

    def record(self, worker, state, *, handle=None, billed=None):
        with self.journal.transaction() as db:
            row = db.execute("SELECT * FROM workers WHERE id=?", (worker,)).fetchone()
            allowed = {
                "INTENT": {"PROVISIONING", "CLEANUP_REQUIRED"},
                "PROVISIONING": {"READY", "CLEANUP_REQUIRED", "CLOSED"},
                "READY": {"BUSY", "CLEANUP_REQUIRED", "CLOSED"},
                "BUSY": {"READY", "BUSY", "CLEANUP_REQUIRED", "CLOSED"},
                "CLEANUP_REQUIRED": {"CLEANUP_REQUIRED", "CLOSED"},
                "CLOSED": {"CLOSED"},
            }
            if not row or state not in allowed[row["state"]]:
                raise ValueError("Invalid worker transition")
            if handle and row["handle"] and handle != row["handle"]:
                raise ValueError("Worker ID changed")
            handle = handle or row["handle"]
            if state != "CLEANUP_REQUIRED" and not handle:
                raise ValueError("Unknown provider ID")
            now = self.journal.clock()
            if state in ("READY", "BUSY") and self.due(row, now):
                raise ValueError("Worker must be retired")
            charge = row["billed"] if billed is None else max(row["billed"] or 0, units(billed, reserve=True))
            db.execute(
                """UPDATE workers SET state=?,handle=?,seen=?,billed=?,ended=coalesce(ended,?)
                          WHERE id=?""",
                (state, handle, now, charge, now if state == "CLOSED" else None, worker),
            )
            self.journal.event(row["job"], state)

    def settle(self, worker, total_usd):
        """Controller only. Pass a verified final attributable total, never an interim bill."""
        total = units(total_usd, reserve=True)
        with self.journal.transaction() as db:
            row = db.execute("SELECT * FROM workers WHERE id=?", (worker,)).fetchone()
            if not row or row["state"] != "CLOSED" or total < (row["billed"] or 0):
                raise ValueError("Check final worker receipt")
            db.execute(
                """INSERT INTO worker_prices(worker,settled) VALUES(?,?)
                   ON CONFLICT(worker) DO UPDATE SET settled=excluded.settled""",
                (worker, total),
            )
            db.execute("UPDATE workers SET billed=? WHERE id=?", (total, worker))
            self.journal.event(row["job"], "SETTLED")

    def due(self, row, now):
        job = self.journal.row(row["job"])
        opts = self.journal.load(row["job"]).to_dict()["execution"]
        return (
            job["state"] not in ("QUEUED", "RENDERING")
            or now >= row["deadline"]
            or (
                row["state"] in ("INTENT", "PROVISIONING")
                and now - row["started"] >= opts["provision_seconds"]
            )
            or (row["state"] == "READY" and now - row["seen"] >= opts["idle_seconds"])
        )

    def audit(self, provider, inventory, terminate=None):
        """Pass a complete inventory function. Only remove matching, owned, overdue rentals."""
        now = self.journal.clock()
        resources = inventory()
        rows = list(self.journal.db.execute("SELECT * FROM workers WHERE provider=?", (provider,)))
        report = []
        for row in rows:
            matches = [p for p in resources if p["name"] == row["id"] or p["id"] == row["handle"]]
            exact = (
                len(matches) == 1
                and matches[0]["name"] == row["id"]
                and matches[0]["id"] == row["handle"]
                and bool(row["handle"])
            )
            if not matches and row["state"] == "CLOSED":
                continue
            if exact and row["state"] in ("READY", "BUSY", "PROVISIONING") and not self.due(row, now):
                continue
            status = "UNRESOLVED"
            if row["state"] != "CLOSED":
                self.record(row["id"], "CLEANUP_REQUIRED")
                if (
                    not matches
                    and row["handle"]
                    and (row["state"] == "CLEANUP_REQUIRED" or self.due(row, now))
                ):
                    # A lost DELETE response can be confirmed by a fresh complete inventory.
                    if not any(p["id"] == row["handle"] or p["name"] == row["id"] for p in inventory()):
                        self.record(row["id"], "CLOSED")
                        status = "CLOSED"
                elif exact and terminate:
                    try:
                        terminate(row["handle"])
                        if not any(p["id"] == row["handle"] or p["name"] == row["id"] for p in inventory()):
                            self.record(row["id"], "CLOSED")
                            status = "CLOSED"
                    except (RuntimeError, OSError):
                        pass
            report.append(dict(worker=row["id"], status=status))
        return report
