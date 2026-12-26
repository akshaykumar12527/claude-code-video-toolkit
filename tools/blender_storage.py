"""Private batch assets and controller-owned PNG publication. No public host fallback."""

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from PIL import Image

from blender_session import digest


def manifest(scene, info):
    """Hash only identified dependencies and required disk cache files."""
    from blender_job import ASSET_SUFFIXES

    files = {}
    seen = set()
    for name in sorted({scene.name, *info["dependencies"]}):
        if not name.lower().endswith(ASSET_SUFFIXES) or name.casefold() in seen:
            raise ValueError("Unsupported or ambiguous dependency")
        seen.add(name.casefold())
        path = asset_path(scene.parent, name)
        if path.suffix.lower() == ".bphys":
            with path.open("rb") as stream:
                if stream.read(8) != b"BPHYSICS":
                    raise ValueError("Invalid disk bake")
        files[name] = digest(path)
    return files


def asset_path(root, name):
    root = Path(root).resolve(strict=True)
    path = root
    for part in name.split("/"):
        if part in ("", ".", "..") or "\\" in part or ":" in part or not part.isprintable():
            raise ValueError("Unsafe dependency")
        path = path / part
        if path.is_symlink():
            raise ValueError("Linked dependency outside package policy")
    if not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError("Missing or changed asset")
    return path


def verify_tree(root, files):
    for name, sha in files.items():
        if digest(asset_path(root, name)) != sha:
            raise ValueError("Missing or changed asset")


@contextmanager
def private_errors():
    try:
        yield
    except Exception:
        raise OSError("Private object transfer failed") from None


# A signed PUT may remain valid until its original expiry. Allow a minute
# for clock skew before the second pass. Retain the fence for later audits.
MAX_GRANT_SECONDS = 600
SWEEP_GRACE_SECONDS = 60


def _missing_object(exc):
    response = getattr(exc, "response", None)
    error = response.get("Error") if isinstance(response, dict) else None
    return isinstance(error, dict) and error.get("Code") in ("404", "NoSuchKey")


def check_endpoint(journal, job, bucket_hash, endpoint, *, bind=False):
    """Check durable placement. Never infer historical ownership from a recovery client."""
    db = journal.db
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='storage_endpoints'").fetchone():
        if bind:
            raise ValueError("Current storage journal required for staging")
        return False
    scope = (job, bucket_hash)
    row = db.execute("SELECT endpoint_hash FROM storage_endpoints WHERE job=? AND bucket_hash=?", scope).fetchone()
    fingerprint = None
    if isinstance(endpoint, str):
        if not endpoint.startswith("https://"):
            raise ValueError("Expected HTTPS storage")
        fingerprint = hashlib.sha256(endpoint.encode()).hexdigest()
    if row:
        if row[0] != fingerprint:
            raise ValueError("Storage endpoint mismatch")
        return True
    if not bind or fingerprint is None:
        return False
    if not db.in_transaction:
        raise ValueError("Storage binding requires a transaction")
    previous = db.execute(
        """SELECT 1 FROM channel_cleanup JOIN workers ON worker=id WHERE job=? AND bucket_hash=?
           UNION ALL SELECT 1 FROM queue_outputs JOIN attempts USING(token) WHERE job=? AND bucket_hash=?
           UNION ALL SELECT 1 FROM revoked_outputs WHERE job=? AND bucket_hash=? LIMIT 1""", scope * 3,
    ).fetchone()
    if previous:
        raise ValueError("Legacy transfers require independent placement review before new staging")
    db.execute("INSERT INTO storage_endpoints(job,bucket_hash,endpoint_hash) VALUES(?,?,?)",
               (*scope, fingerprint))
    return True


class PrivateStore:
    """Controller only. Pass the configured private S3 client or a fake."""

    def __init__(self, client, bucket, job, *, clock=time.time, journal=None):
        if client is None or not bucket:
            raise ValueError("Private storage required")
        self.client, self.bucket, self.clock = client, bucket, clock
        doc = job.to_dict()
        self.prefix = hashlib.sha256(doc["project"].encode()).hexdigest()
        self.files = doc["inputs"]["files"]
        self.job = doc["id"]
        self.revoked = set()
        self.journal = journal
        self.bucket_hash = hashlib.sha256(bucket.encode()).hexdigest()
        if journal is not None and journal.load(self.job) != job:
            raise ValueError("Storage journal job mismatch")

    def check_placement(self, *, bind=False):
        if self.journal is not None:
            endpoint = getattr(getattr(self.client, "meta", None), "endpoint_url", None)
            check_endpoint(self.journal, self.job, self.bucket_hash, endpoint, bind=bind)

    def asset_key(self, name):
        return f"{self.prefix}/assets/{self.files[name]}"

    def stage(self, root):
        verify_tree(root, self.files)
        if self.journal is not None:
            with self.journal.transaction():
                self.check_placement(bind=True)
        uploaded = 0
        with private_errors():
            for name, sha in self.files.items():
                target = dict(Bucket=self.bucket, Key=self.asset_key(name))
                try:
                    head = self.client.head_object(**target)
                except Exception as exc:
                    if not _missing_object(exc):
                        raise
                else:
                    if head.get("Metadata", {}).get("sha256") == sha:
                        continue
                with (root / name).open("rb") as stream:
                    self.client.put_object(**target, Body=stream, Metadata={"sha256": sha})
                uploaded += 1
        return uploaded

    def _revoked(self, token):
        if self.journal is None:
            return token in self.revoked
        return (
            self.journal.db.execute(
                "SELECT 1 FROM revoked_outputs WHERE job=? AND bucket_hash=? AND token=?",
                (self.job, self.bucket_hash, token),
            ).fetchone()
            is not None
        )

    def _attempt_key(self, token):
        if not re.fullmatch("[a-f0-9]{32}", token):
            raise ValueError("Invalid attempt token")
        return f"{self.prefix}/attempts/{self.job}/{token}.png"

    def _output(self, lease, *, deleting=False):
        self.check_placement()
        if lease.job != self.job or (not deleting and self._revoked(lease.token)):
            raise ValueError("Invalid or revoked attempt")
        return self._attempt_key(lease.token)

    def grants(self, lease, expires):
        ttl = min(MAX_GRANT_SECONDS, int(expires - self.clock()))
        if ttl <= 0:
            raise ValueError("Expired attempt")
        output = self._output(lease)

        def sign(action, key):
            with private_errors():
                url = self.client.generate_presigned_url(
                    action, Params=dict(Bucket=self.bucket, Key=key), ExpiresIn=ttl
                )
                if not url.startswith("https://"):
                    raise ValueError("Unsafe transfer")
                return url

        return dict(
            inputs={name: sign("get_object", self.asset_key(name)) for name in self.files},
            output=sign("put_object", output),
        )

    def fetch(self, lease, path, sha, limit):
        key = self._output(lease)
        with private_errors(), tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            stage = Path(tmp) / "frame.png"
            body = self.client.get_object(Bucket=self.bucket, Key=key)["Body"]
            try:
                with stage.open("wb") as stream:
                    while chunk := body.read(1024 * 1024):
                        if stream.tell() + len(chunk) > limit:
                            raise ValueError("Oversized upload")
                        stream.write(chunk)
            finally:
                body.close()
            if digest(stage) != sha:
                raise ValueError("Transfer mismatch")
            os.replace(stage, path)

    def revoke(self, lease):
        key = self._output(lease, deleting=True)
        if self.journal is None:
            self.revoked.add(lease.token)
        else:
            # Commit before the remote delete. A lost response must not reopen the lease.
            with self.journal.transaction() as db:
                db.execute(
                    "INSERT OR IGNORE INTO revoked_outputs(job,bucket_hash,token,sweep_after) VALUES(?,?,?,?)",
                    (
                        self.job,
                        self.bucket_hash,
                        lease.token,
                        self.clock() + MAX_GRANT_SECONDS + SWEEP_GRACE_SECONDS,
                    ),
                )
        with private_errors():
            self.client.delete_object(Bucket=self.bucket, Key=key)

    def _remove_verified(self, key):
        target = dict(Bucket=self.bucket, Key=key)
        try:
            self.client.delete_object(**target)
        except Exception:
            return "failed"
        try:
            self.client.head_object(**target)
        except Exception as exc:
            return "verified" if _missing_object(exc) else "failed"
        return "remaining"

    def sweep_revoked(self, *, concurrency=1, incremental=False):
        """Recheck only this job's revoked attempt keys. Safe to repeat after restart."""
        if self.journal is None:
            raise ValueError("Sweeping requires a durable job journal")
        from collections import Counter
        from concurrent.futures import ThreadPoolExecutor

        if type(concurrency) is not int or not 1 <= concurrency <= 8:
            raise ValueError("Sweep concurrency must be between 1 and 8")
        self.check_placement()
        scope = (self.job, self.bucket_hash)
        journal = self.journal
        # A SQLite backup can replace an in-memory journal with an older schema.
        checkpoint = not journal.readonly and journal.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sweep_checks'"
        ).fetchone() is not None
        if incremental and not checkpoint:
            raise ValueError("Dispatch requires a current writable journal")
        if not incremental and checkpoint:
            # Even an interrupted audit must invalidate earlier evidence.
            with journal.transaction() as db:
                db.execute("DELETE FROM sweep_checks WHERE job=? AND bucket_hash=?", scope)
        query = "SELECT token,sweep_after FROM revoked_outputs WHERE job=? AND bucket_hash=?"
        if incremental:
            query += """ AND NOT EXISTS (SELECT 1 FROM sweep_checks s
                        WHERE s.job=revoked_outputs.job AND s.bucket_hash=revoked_outputs.bucket_hash
                        AND s.token=revoked_outputs.token)"""
        rows = journal.db.execute(query, scope).fetchall()
        now = self.clock()
        tokens = [r["token"] for r in rows if r["sweep_after"] <= now]
        keys = [self._attempt_key(token) for token in tokens]
        if concurrency == 1:
            results = list(map(self._remove_verified, keys))
        else:
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                results = list(pool.map(self._remove_verified, keys))
        counts = Counter(results)
        if counts["verified"] and checkpoint:
            # Keep the revocation fence. Only successful checks can skip a later dispatch pass.
            with journal.transaction() as db:
                db.executemany(
                    "INSERT OR REPLACE INTO sweep_checks(job,bucket_hash,token,verified_at) VALUES(?,?,?,?)",
                    [(*scope, token, now) for token, status in zip(tokens, results, strict=True)
                     if status == "verified"],
                )
        failures, remaining = counts["failed"], counts["remaining"]
        if failures or remaining:
            raise OSError(f"Sweep failed with transfer errors={failures}, objects remaining={remaining}")
        return dict(pending=len(rows) - len(keys), verified=counts["verified"])


def validate_png(path, picture):
    size = tuple(d * picture["scale"] // 100 for d in picture["resolution"])
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024**2 + 10 * size[0] * size[1]:
        raise ValueError("Missing or oversized frame")
    with path.open("rb") as stream:
        header = stream.read(26)
        if (
            len(header) != 26
            or header[24] != picture["depth"]
            or header[25] != (6 if picture["alpha"] else 2)
        ):
            raise ValueError("Unexpected PNG channels or bit depth")
        stream.seek(-12, 2)
        if stream.read() != b"\x00\x00\x00\x00IEND\xaeB\x60\x82":
            raise ValueError("Incomplete PNG")
    with Image.open(path, formats=["PNG"]) as img:
        if img.size != size or getattr(img, "is_animated", False):
            raise ValueError("Unexpected dimensions or animation")
        img.verify()
    with Image.open(path, formats=["PNG"]) as img:
        img.load()
    return digest(path)


class Outputs:
    def __init__(self, root, job):
        self.root = Path(root)
        self.blobs = self.root / "blobs"
        self.blobs.mkdir(mode=0o700, exist_ok=True)
        self.picture = job.to_dict()["picture"]
        self.key = job.to_dict()["id"]
        self.hash = job.picture_hash

    def publish(self, db, lease, source, metrics=None):
        if lease.job != self.key or db.row(self.key)["picture"] != self.hash:
            raise ValueError("Wrong render job")
        # Validate a controller copy, never a path that the worker can still modify.
        if source.is_symlink() or not source.is_file():
            raise ValueError("Invalid staged output")
        with tempfile.TemporaryDirectory(dir=self.blobs) as tmp:
            stage = Path(tmp) / "image"
            shutil.copyfile(source, stage)
            sha = validate_png(stage, self.picture)
            target = self.blobs / sha
            if not target.is_file() or target.is_symlink() or digest(target) != sha:
                with stage.open("rb") as stream:
                    os.fsync(stream.fileno())
                os.replace(stage, target)
            db.finish(lease, digest=sha, metrics=metrics)
        return sha

    def inspect(self, db):
        """Reopen only broken outputs. Preserve attempt history and generation fencing."""
        broken = []
        rows = db.db.execute("SELECT * FROM frames WHERE job=? AND state='COMPLETED'", (self.key,)).fetchall()
        for row in rows:
            sha = row["digest"]
            try:
                if re.fullmatch("[a-f0-9]{64}", sha) and validate_png(self.blobs / sha, self.picture) == sha:
                    continue
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                pass
            broken.append(row["number"])
            with db.transaction() as conn:
                if db.row(self.key)["state"] in ("CANCELLED", "FAILED"):
                    continue
                changed = conn.execute(
                    """UPDATE frames SET state='RETRY_PENDING',digest=NULL
                    WHERE job=? AND number=? AND digest=? AND generation=?""",
                    (self.key, row["number"], sha, row["generation"]),
                ).rowcount
                if changed:
                    conn.execute("UPDATE jobs SET state='RENDERING',ended=NULL WHERE id=?", (self.key,))
                    db.event(self.key, "CORRUPT", row["number"])
        return broken

    def sequence(self, db, out):
        if self.inspect(db) or db.row(self.key)["state"] != "COMPLETED" or db.status(self.key)["outstanding"]:
            raise ValueError("Invalid or missing frames")
        rows = list(db.db.execute("SELECT * FROM frames WHERE job=? ORDER BY number", (self.key,)))
        doc = db.load(self.key).to_dict()
        if [r["number"] for r in rows] != doc["frames"] or db.row(self.key)["picture"] != self.hash:
            raise ValueError("Sequence mismatch")
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        for row in rows:
            target = out / row["shot"] / f"f_{row['number']:04d}.png"
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(self.blobs / row["digest"], target)
            if digest(target) != row["digest"]:
                raise ValueError("Frame changed during assembly")
        return rows


def retention_report(paths, days, *, clock=time.time):
    """Review logical cache references offline. Never infer ownership of remote objects."""
    from contextlib import closing
    import math
    import sqlite3

    from blender_state import Journal

    if type(days) is not int or not 1 <= days <= 36500 or not paths:
        raise ValueError("Supply journals and a retention period of 1 to 36500 days")
    now = clock()
    records = {}
    jobs = 0
    try:
        sources = {Path(path).resolve(strict=True) for path in paths}
        for path in sources:
            with closing(Journal(path, readonly=True)) as journal:
                db = journal.db
                tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "jobs" not in tables or db.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Incomplete journal")
                for job, state, ended in db.execute("SELECT id,state,ended FROM jobs"):
                    doc = journal.load(job).to_dict()
                    if doc["id"] != job:
                        raise ValueError("Job identity mismatch")
                    jobs += 1
                    reasons = set()
                    if state not in ("COMPLETED", "CANCELLED"):
                        reasons.add("active_or_failed")
                    times = [ended]
                    for worker in db.execute("SELECT state,ended,deadline FROM workers WHERE job=?", (job,)):
                        if worker["state"] != "CLOSED":
                            reasons.add("open_worker")
                        times.extend((worker["ended"], worker["deadline"]))
                    if any(t is None or not math.isfinite(t) or t <= 0 for t in times):
                        reasons.add("unknown_end")
                    elif max(times) + days * 86400 > now:
                        reasons.add("recent")
                    if not {"channel_cleanup", "sweep_checks"} <= tables:
                        reasons.add("legacy_cleanup")
                    elif db.execute(
                        """SELECT 1 FROM channel_cleanup JOIN workers ON worker=id WHERE job=?
                           UNION ALL SELECT 1 FROM queue_outputs JOIN attempts USING(token)
                           WHERE job=? AND cleaned=0
                           UNION ALL SELECT 1 FROM revoked_outputs LEFT JOIN sweep_checks
                           USING(job,bucket_hash,token) WHERE job=? AND verified_at IS NULL LIMIT 1""",
                        (job, job, job),
                    ).fetchone():
                        reasons.add("pending_cleanup")
                    prefix = hashlib.sha256(doc["project"].encode()).hexdigest()
                    for sha in set(doc["inputs"]["files"].values()):
                        tag = hashlib.sha256(f"{prefix}/assets/{sha}".encode()).hexdigest()
                        item = records.setdefault(tag, {"references": 0, "protect": set()})
                        item["references"] += 1
                        item["protect"].update(reasons)
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, RuntimeError):
        raise ValueError("Cannot review all controller journals") from None

    return {
        "journals": len(sources), "jobs": jobs, "retain_days": days,
        "protected": sum(bool(item["protect"]) for item in records.values()),
        "review_only": sum(not item["protect"] for item in records.values()),
        "assets": [
            {"key_sha256": tag, "references": item["references"], "protect": sorted(item["protect"])}
            for tag, item in sorted(records.items())
        ],
    }
