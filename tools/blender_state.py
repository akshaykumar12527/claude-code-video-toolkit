"""One local SQLite journal per project. Worker processes never access this file."""

from contextlib import contextmanager
from dataclasses import dataclass
import json
import re
import sqlite3
import time
from uuid import uuid4

from blender_job import RenderJob, _utc

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
 id TEXT PRIMARY KEY, document TEXT NOT NULL, picture TEXT NOT NULL,
 state TEXT NOT NULL, started REAL, ended REAL);
CREATE TABLE IF NOT EXISTS frames(
 job TEXT REFERENCES jobs(id), number INTEGER, shot TEXT NOT NULL,
 state TEXT NOT NULL, generation INTEGER NOT NULL DEFAULT 0, digest TEXT,
 PRIMARY KEY(job, number));
CREATE INDEX IF NOT EXISTS pending ON frames(job, state, number);
CREATE TABLE IF NOT EXISTS attempts(
 job TEXT, number INTEGER, generation INTEGER, owner TEXT NOT NULL, token TEXT UNIQUE,
 started REAL NOT NULL, expires REAL NOT NULL, outcome TEXT, ended REAL, metrics TEXT,
 PRIMARY KEY(job,number,generation), FOREIGN KEY(job,number) REFERENCES frames(job,number));
CREATE TABLE IF NOT EXISTS queue_outputs(
 token TEXT PRIMARY KEY REFERENCES attempts(token), bucket_hash TEXT NOT NULL,
 sha TEXT NOT NULL, size INTEGER NOT NULL, grants INTEGER NOT NULL, cleaned INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS events(
 seq INTEGER PRIMARY KEY, job TEXT REFERENCES jobs(id), at REAL, kind TEXT, number INTEGER);
CREATE TABLE IF NOT EXISTS revoked_outputs(
 job TEXT REFERENCES jobs(id), bucket_hash TEXT, token TEXT, sweep_after REAL NOT NULL,
 PRIMARY KEY(job,bucket_hash,token));
CREATE TABLE IF NOT EXISTS sweep_checks(
 job TEXT, bucket_hash TEXT, token TEXT, verified_at REAL NOT NULL,
 PRIMARY KEY(job,bucket_hash,token),
 FOREIGN KEY(job,bucket_hash,token) REFERENCES revoked_outputs(job,bucket_hash,token));
CREATE TABLE IF NOT EXISTS workers(
 id TEXT PRIMARY KEY, job TEXT REFERENCES jobs(id), provider TEXT, gpu TEXT,
 state TEXT, started REAL, deadline REAL, seen REAL, handle TEXT,
 reserved INTEGER NOT NULL, billed INTEGER, ended REAL);
CREATE TABLE IF NOT EXISTS worker_offers(
 worker TEXT PRIMARY KEY REFERENCES workers(id), address TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS worker_prices(
 worker TEXT PRIMARY KEY REFERENCES workers(id), hourly REAL, retrieved TEXT, settled INTEGER);
CREATE TABLE IF NOT EXISTS storage_endpoints(
 job TEXT REFERENCES jobs(id), bucket_hash TEXT, endpoint_hash TEXT NOT NULL,
 PRIMARY KEY(job,bucket_hash));
CREATE TABLE IF NOT EXISTS channel_cleanup(
 worker TEXT PRIMARY KEY REFERENCES workers(id), bucket_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS market_deletions(
 worker TEXT PRIMARY KEY REFERENCES workers(id), handle TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS market_starts(
 scope_hash TEXT PRIMARY KEY, approval TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS market_submissions(worker TEXT PRIMARY KEY REFERENCES workers(id));
"""


@dataclass(frozen=True)
class Lease:
    job: str
    frame: int
    shot: str
    token: str


class StaleLease(ValueError):
    pass


class Journal:
    def __init__(self, path, clock=time.time, *, readonly=False, existing=False):
        self.clock = clock
        self.readonly = readonly
        if readonly:
            from pathlib import Path

            self.db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, isolation_level=None)
            self.db.row_factory = sqlite3.Row
            self.db.execute("BEGIN")
            return
        if existing:
            from pathlib import Path

            path = Path(path).resolve().as_uri() + "?mode=rw"
        self.db = sqlite3.connect(path, uri=existing, isolation_level=None, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        if not existing:
            self.db.executescript(_SCHEMA)

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def event(self, job, kind, number=None):
        self.db.execute("INSERT INTO events(job,at,kind,number) VALUES(?,?,?,?)",
                        (job, self.clock(), kind, number))

    def submit(self, job: RenderJob):
        doc = job.to_dict()
        key = doc["id"]
        with self.transaction() as db:
            row = db.execute("SELECT document FROM jobs WHERE id=?", (key,)).fetchone()
            if row:
                if row[0] != job.json_text:
                    raise ValueError("Job ID already bound to another document")
                return key
            db.execute("INSERT INTO jobs(id,document,picture,state) VALUES(?,?,?,'QUEUED')",
                       (key, job.json_text, job.picture_hash))
            shots = iter(doc["picture"]["shots"])
            shot = next(shots)
            rows = []
            for n in doc["frames"]:
                while n > shot["frames"][1]:
                    shot = next(shots)
                rows.append((key, n, shot["id"]))
            db.executemany("INSERT INTO frames(job,number,shot,state) VALUES(?,?,?,'PENDING')", rows)
            self.event(key, "QUEUED")
        return key

    def row(self, key):
        row = self.db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("Unknown render job")
        return row

    def load(self, key):
        row = self.row(key)
        job = RenderJob(row["document"])
        if job.picture_hash != row["picture"]:
            raise ValueError("Journal picture mismatch")
        return job

    def status(self, key):
        row = self.row(key)
        counts = dict(self.db.execute("SELECT state,count(*) FROM frames WHERE job=? GROUP BY state", (key,)))
        retries = self.db.execute("SELECT count(*) FROM attempts WHERE job=? AND generation>1", (key,)).fetchone()[0]
        return dict(id=key, state=row["state"], frames=sum(counts.values()), counts=counts,
                    outstanding=sum(counts.values()) - counts.get("COMPLETED", 0), retries=retries,
                    elapsed_s=(row["ended"] or self.clock()) - row["started"] if row["started"] is not None else 0)

    def _end_attempt(self, attempt, outcome, options, *, digest=None, metrics=None):
        job, n = attempt["job"], attempt["number"]
        state = "COMPLETED" if digest else ("RETRY_PENDING" if attempt["generation"] <= options["max_retries"]
                                             else "FAILED")
        self.db.execute("UPDATE attempts SET ended=?, outcome=?,metrics=? WHERE token=?",
                        (self.clock(), outcome, json.dumps(metrics, allow_nan=False), attempt["token"]))
        self.db.execute("UPDATE frames SET state=?,digest=? WHERE job=? AND number=?", (state, digest, job, n))
        self.event(job, outcome, n)

    def cutoff(self, key):
        row = self.row(key)
        opts = json.loads(row["document"])["execution"]
        started = row["started"] if row["started"] is not None else self.clock()
        end = started + opts["max_seconds"]
        return min(end, _utc(opts["deadline"]).timestamp()) if "deadline" in opts else end

    def _expire(self, db, key, now, options):
        for old in db.execute("SELECT * FROM attempts WHERE job=? AND ended IS NULL AND expires<=?",
                              (key, now)).fetchall():
            self._end_attempt(old, "EXPIRED", options)

    def refresh(self, key):
        """Reap expired work and finalise an interrupted job without claiming another frame."""
        with self.transaction() as db:
            if self.row(key)["state"] == "RENDERING":
                self._expire(db, key, self.clock(), self.load(key).to_dict()["execution"])
                counts = self.status(key)["counts"]
                if not any(counts.get(k) for k in ("PENDING", "LEASED", "RETRY_PENDING")):
                    if counts.get("FAILED"):
                        self._stop(key, "FAILED")
                    else:
                        db.execute("UPDATE jobs SET state='FINALISING' WHERE id=?", (key,))
                        self.event(key, "FINALISING")

    def claim(self, key, owner, *, finalise=True):
        with self.transaction() as db:
            row = self.row(key)
            if row["state"] not in ("QUEUED", "RENDERING"):
                return []
            options = json.loads(row["document"])["execution"]
            now = self.clock()
            if row["state"] == "QUEUED":
                db.execute("UPDATE jobs SET started=coalesce(started,?),state='RENDERING' WHERE id=?", (now, key))
                self.event(key, "RENDERING")
            cutoff = self.cutoff(key)
            if now >= cutoff:
                self._stop(key, "FAILED")
                return []
            self._expire(db, key, now, options)
            active = {r[0] for r in db.execute("SELECT DISTINCT owner FROM attempts WHERE job=? AND ended IS NULL", (key,))}
            if owner in active or len(active) >= options["max_workers"]:
                return []
            frames = db.execute("""SELECT * FROM frames WHERE job=? AND state IN ('PENDING','RETRY_PENDING')
                                   ORDER BY number LIMIT ?""", (key, options["batch_size"])).fetchall()
            leases = []
            for f in frames:
                n = f["number"]
                token = uuid4().hex
                db.execute("UPDATE frames SET state='LEASED',generation=generation+1 WHERE job=? AND number=?", (key, n))
                db.execute("""INSERT INTO attempts(job,number,generation,owner,token,started,expires)
                              VALUES(?,?,?,?,?,?,?)""",
                           (key, n, f["generation"] + 1, owner, token, now, min(cutoff, now + options["lease_seconds"])))
                self.event(key, "LEASED", n)
                leases.append(Lease(key, n, f["shot"], token))
            if finalise and not leases and not active:
                counts = self.status(key)["counts"]
                if counts.get("FAILED"):
                    self._stop(key, "FAILED")
                else:
                    db.execute("UPDATE jobs SET state='FINALISING' WHERE id=?", (key,))
                    self.event(key, "FINALISING")
            return leases

    def _owned(self, lease):
        attempt = self.db.execute("""SELECT a.* FROM attempts a JOIN frames f USING(job,number,generation)
            WHERE job=? AND number=? AND shot=? AND token=? AND ended IS NULL AND expires>?""",
                                  (lease.job, lease.frame, lease.shot, lease.token, self.clock())).fetchone()
        if not attempt:
            raise StaleLease("Frame lease no longer valid")
        return attempt

    def renew(self, leases):
        with self.transaction() as db:
            for lease in leases:
                self._owned(lease)
                row = self.row(lease.job)
                opts = json.loads(row["document"])["execution"]
                until = min(self.cutoff(lease.job), self.clock() + opts["lease_seconds"])
                db.execute("UPDATE attempts SET expires=? WHERE token=?", (until, lease.token))

    def finish(self, lease, *, digest=None, error=None, metrics=None):
        if (digest is None) == (error is None):
            raise ValueError("Supply one digest or failure code")
        if digest is not None and not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Invalid output digest")
        if error is not None and error not in ("WORKER_LOST", "INVALID_OUTPUT", "OOM", "TRANSFER", "TIMEOUT"):
            raise ValueError("Unknown failure code")
        with self.transaction():
            attempt = self._owned(lease)
            self._end_attempt(attempt, error or "COMPLETED", json.loads(self.row(lease.job)["document"])["execution"],
                              digest=digest, metrics=metrics)

    def _stop(self, key, state):
        now = self.clock()
        self.db.execute("UPDATE jobs SET state=?,ended=? WHERE id=?", (state, now, key))
        self.db.execute("UPDATE attempts SET ended=?,outcome=? WHERE job=? AND ended IS NULL", (now, state, key))
        self.db.execute("UPDATE frames SET state=? WHERE job=? AND state NOT IN ('COMPLETED','FAILED')", (state, key))
        self.event(key, state)

    def cancel(self, key):
        with self.transaction():
            state = self.row(key)["state"]
            if state not in ("COMPLETED", "FAILED", "CANCELLED"):
                self._stop(key, "CANCELLED")

    def outstanding_buckets(self, key):
        return {row[0] for row in self.db.execute(
            """SELECT bucket_hash FROM channel_cleanup JOIN workers ON worker=id WHERE job=?
               UNION SELECT bucket_hash FROM queue_outputs JOIN attempts USING(token)
               WHERE job=? AND cleaned=0
               UNION SELECT bucket_hash FROM revoked_outputs LEFT JOIN sweep_checks
               USING(job,bucket_hash,token) WHERE job=? AND verified_at IS NULL""",
            (key, key, key),
        )}

    def cancel_marketplace(self, key):
        """Fence a running public job. Its controller and watchdog own provider cleanup."""
        with self.transaction() as db:
            doc = self.load(key).to_dict()
            workers = db.execute("SELECT * FROM workers WHERE job=?", (key,)).fetchall()
            if (doc["id"] != key or doc["execution"]["sensitivity"] != "public" or not workers
                    or any(w["provider"] not in ("salad", "vast")
                           or w["provider"] not in doc["execution"]["providers"] for w in workers)):
                raise ValueError("Expected a public marketplace job with recorded reservations")
            if self.row(key)["state"] in ("QUEUED", "RENDERING", "FINALISING"):
                self._stop(key, "CANCELLED")
            status = self.status(key)
            active = sum(w["state"] != "CLOSED" for w in workers)
            unconfirmed = sum(w["state"] == "CLOSED" and not w["handle"] and w["reserved"] > 0
                              for w in workers)
            pending = len(self.outstanding_buckets(key))
            return dict(status, active_workers=active, unconfirmed=unconfirmed,
                        pending_storage_buckets=pending, held_micro_usd=sum(w["reserved"] for w in workers),
                        ok=status["state"] == "CANCELLED" and not (active or pending or unconfirmed))

    def complete(self, key):
        with self.transaction():
            status = self.status(key)
            if status["state"] != "FINALISING" or status["outstanding"]:
                raise ValueError("Incomplete job")
            self._stop(key, "COMPLETED")

    def release(self, leases):
        """Unstarted batch members keep unique tokens but don't count as render failures."""
        with self.transaction() as db:
            for lease in leases:
                try:
                    row = self._owned(lease)
                except StaleLease:
                    continue
                db.execute("DELETE FROM attempts WHERE token=?", (row["token"],))
                db.execute("UPDATE frames SET generation=generation-1,state='PENDING' WHERE job=? AND number=?",
                           (lease.job,lease.frame))
                self.event(lease.job,"RELEASED",lease.frame)
