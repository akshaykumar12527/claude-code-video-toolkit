"""One private offline rehearsal per directory. Only the controller owns the files."""

from contextlib import contextmanager, closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4


def payload(render_id, label, job):
    """Synthetic sequence fingerprint. No pixels or Unreal runtime involved."""
    return json.dumps(
        [render_id, label, list(range(job["first"], job["stop"]))]
    ).encode()


class Journal:
    """One disposable simulated worker per attempt. All amounts are integer micro-USD."""

    def __init__(self, root, clock=time.time):
        self.root = Path(root)
        self.clock = clock
        path = self.root / "simulation.sqlite"
        if path.is_symlink() or self.root.is_symlink():
            raise ValueError("Use a private local simulation directory")
        self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)
        self.db.row_factory = sqlite3.Row
        self.job = self.db.execute("SELECT * FROM job").fetchone()
        if not self.job:
            self.close()
            raise ValueError("Incomplete simulation journal")
        self.jobs = json.loads(self.job["setups"])

    @classmethod
    def create(
        cls,
        root,
        plan,
        *,
        budget,
        hold,
        retries=2,
        seconds=60,
        workers=2,
        clock=time.time,
    ):
        for value, minimum, maximum in (
            (budget, 0, 10**12),
            (hold, 1, 10**12),
            (retries, 0, 100),
            (seconds, 1, 86400),
            (workers, 1, 2),
        ):
            if type(value) is not int or not minimum <= value <= maximum:
                raise ValueError("Invalid simulation limits")
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
        with closing(sqlite3.connect(root / "simulation.sqlite")) as db:
            db.executescript("""
                CREATE TABLE job(render_id TEXT, setups TEXT, budget INTEGER,
                    hold INTEGER, retries INTEGER, seconds INTEGER, workers INTEGER,
                    cancelled INTEGER DEFAULT 0);
                CREATE TABLE attempts(token TEXT PRIMARY KEY, label TEXT, generation INTEGER,
                    worker TEXT, expires REAL, outcome TEXT, digest TEXT,
                    reserved INTEGER, cleaned INTEGER DEFAULT 0, billed INTEGER,
                    UNIQUE(label, generation));
            """)
            db.execute(
                "INSERT INTO job VALUES(?,?,?,?,?,?,?,0)",
                (
                    plan["render_id"],
                    json.dumps(plan["jobs"]),
                    budget,
                    hold,
                    retries,
                    seconds,
                    workers,
                ),
            )
            db.commit()
        return cls(root, clock)

    def close(self):
        self.db.close()

    def output(self, token):
        if (
            not isinstance(token, str)
            or len(token) != 32
            or any(c not in "0123456789abcdef" for c in token)
        ):
            raise ValueError("Invalid token")
        return self.root / (token + ".sequence")

    def expected(self, label):
        return payload(self.job["render_id"], label, self.jobs[label])

    def _finish(self, token, outcome, digest=None):
        self.db.execute(
            "UPDATE attempts SET outcome=?,digest=? WHERE token=?",
            (outcome, digest, token),
        )

    def _reconcile(self):
        # A committed lease identifies the sole possible publication even if the
        # publisher died before SQLite committed its acknowledgement.
        for row in self.db.execute(
            "SELECT * FROM attempts WHERE outcome IS NULL OR outcome='accepted'"
        ).fetchall():
            token = row["token"]
            path = self.output(token)
            if path.exists() or path.is_symlink():
                expected = self.expected(row["label"])
                if (
                    not path.is_symlink()
                    and path.is_file()
                    and path.stat().st_size == len(expected)
                    and path.read_bytes() == expected
                ):
                    if not row["outcome"]:
                        self._finish(token, "accepted", sha256(expected).hexdigest())
                else:
                    path.rename(self.root / (token + ".quarantine"))
                    self._finish(token, "corrupt")
            elif row["outcome"]:
                self._finish(token, "missing")
            elif self.clock() >= row["expires"]:
                self._finish(token, "expired")

    @contextmanager
    def transaction(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._reconcile()
            yield

    def _status(self):
        rows = [
            dict(r) for r in self.db.execute("SELECT * FROM attempts ORDER BY rowid")
        ]
        latest = {r["label"]: r for r in rows}
        accepted = {
            k: r["digest"] for k, r in latest.items() if r["outcome"] == "accepted"
        }
        active = [r for r in rows if not r["outcome"]]
        cleanup = [r["token"] for r in rows if r["outcome"] and not r["cleaned"]]
        pending = []
        exhausted = []
        for label in self.jobs:
            row = latest.get(label)
            if not row:
                pending.append(label)
            elif row["outcome"] and label not in accepted:
                (
                    exhausted if row["generation"] > self.job["retries"] else pending
                ).append(label)
        billed = sum(r["billed"] or 0 for r in rows)
        outstanding = sum(r["reserved"] for r in rows if r["billed"] is None)
        remaining = self.job["budget"] - billed - outstanding
        cancelled = self.db.execute("SELECT cancelled FROM job").fetchone()[0]
        if cancelled:
            state = "cancelled"
        elif cleanup:
            state = "cleanup_required"
        elif any(r["cleaned"] and r["billed"] is None for r in rows):
            state = "receipt_pending"
        elif exhausted:
            state = "failed"
        elif active:
            state = "running"
        elif not pending:
            state = "completed"
        elif remaining < self.job["hold"]:
            state = "budget_refused"
        else:
            state = "ready"
        return dict(
            simulation=True,
            provisioning_enabled=False,
            render_id=self.job["render_id"],
            state=state,
            accepted=accepted,
            pending=pending,
            exhausted=exhausted,
            active=active,
            cleanup=cleanup,
            attempts=rows,
            budget_micro_usd=self.job["budget"],
            billed_micro_usd=billed,
            reserved_micro_usd=outstanding,
            remaining_micro_usd=remaining,
            projected_micro_usd=billed + outstanding + len(pending) * self.job["hold"],
        )

    def status(self):
        with self.transaction():
            return self._status()

    def claim(self, worker):
        with self.transaction():
            s = self._status()
            if s["state"] not in ("running", "ready") or not s["pending"]:
                return None
            if (
                len(s["active"]) >= self.job["workers"]
                or any(r["worker"] == worker for r in s["active"])
                or s["remaining_micro_usd"] < self.job["hold"]
            ):
                return None
            label = max(s["pending"], key=lambda k: self.jobs[k]["rendered"])
            generation = 1 + sum(r["label"] == label for r in s["attempts"])
            token = uuid4().hex
            self.db.execute(
                """INSERT INTO attempts
                (token,label,generation,worker,expires,reserved) VALUES(?,?,?,?,?,?)""",
                (
                    token,
                    label,
                    generation,
                    worker,
                    self.clock() + self.job["seconds"],
                    self.job["hold"],
                ),
            )
            return token

    def finish(self, token, data):
        """None represents worker failure. Only an unexpired lease may publish."""
        with self.transaction():
            row = self.db.execute(
                "SELECT * FROM attempts WHERE token=?", (token,)
            ).fetchone()
            if not row or row["outcome"] or self.clock() >= row["expires"]:
                return False
            if data is None:
                self._finish(token, "gpu_failure")
                return False
            if data != self.expected(row["label"]):
                self._finish(token, "invalid")
                return False
            path = self.output(token)
            stage = path.with_suffix(".partial")
            stage.unlink(missing_ok=True)
            with stage.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if self.clock() >= row["expires"]:
                stage.unlink()
                self._finish(token, "expired")
                return False
            stage.replace(path)
            self._finish(token, "accepted", sha256(data).hexdigest())
            return True

    def cancel(self):
        with self.transaction():
            self.db.execute("UPDATE job SET cancelled=1")
            self.db.execute(
                "UPDATE attempts SET outcome='cancelled' WHERE outcome IS NULL"
            )

    def cleanup(self, token, *, stopped, receipt=None):
        """A missing stop confirmation or final receipt keeps the full hold."""
        with self.transaction():
            row = self.db.execute(
                "SELECT * FROM attempts WHERE token=?", (token,)
            ).fetchone()
            if not row or not row["outcome"] or stopped is not True:
                return False
            if receipt is not None and (
                type(receipt) is not int or not 0 <= receipt <= 10**12
            ):
                raise ValueError("Invalid final receipt")
            if row["billed"] is not None:
                return row["billed"] == receipt
            self.output(token).with_suffix(".partial").unlink(missing_ok=True)
            self.db.execute(
                "UPDATE attempts SET cleaned=1,billed=? WHERE token=?", (receipt, token)
            )
            return True


class FakeFleet:
    """Two logical slots, one fixed simulated receipt per disposable worker."""

    def stop_finished(self, journal):
        for row in journal.status()["attempts"]:
            if row["outcome"] and row["billed"] is None:
                journal.cleanup(row["token"], stopped=True, receipt=row["reserved"])

    def run(self, journal, *, once=False):
        self.stop_finished(journal)
        while True:
            tokens = [journal.claim(name) for name in ("left", "right")]
            if not any(tokens):
                break
            for row in journal.status()["active"]:
                if row["token"] in tokens:
                    journal.finish(row["token"], journal.expected(row["label"]))
            self.stop_finished(journal)
            if once:
                break
        return journal.status()


def simulate(args):
    from unreal_benchmark import manifest
    from shot_plan import layout

    fleet = FakeFleet()
    try:
        if args.action == "run":
            plan = layout(
                json.loads(args.recipe.read_text()), manifest(args.project, {})["files"]
            )
            journal = Journal.create(
                args.directory,
                plan,
                budget=args.budget_micro_usd,
                hold=args.hold_micro_usd,
            )
        else:
            journal = Journal(args.directory)
        with closing(journal):
            if args.action == "cancel":
                journal.cancel()
                fleet.stop_finished(journal)
            if args.action in ("status", "cancel"):
                return journal.status()
            return fleet.run(journal, once=args.once)
    except sqlite3.Error as exc:
        raise ValueError("Check the simulation directory and journal") from exc
