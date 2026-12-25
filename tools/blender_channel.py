"""One disposable marketplace worker with a private, controller-written task object."""

import base64
import hashlib
import io
import json
import re
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

from blender_batch import request
from blender_queue import QueueTransfers
from blender_state import Lease, StaleLease
from blender_storage import MAX_GRANT_SECONDS, Outputs, _missing_object, private_errors

IMAGE = "ghcr.io/conalmullan/blender-studio@sha256:b55cc003d53008e908a9cf23fe279c8fc24c357b56e599e2b627f23a4082e1d2"
WORKER = Path(__file__).resolve().parents[1] / "lib/blender"
BOOT = """import certifi,ssl,os,urllib.request,hashlib,io,zipfile,tempfile,sys
try:
    context=ssl.create_default_context(cafile=certifi.where())
    data=urllib.request.urlopen(os.environ['CR_CODE'],context=context,timeout=15).read(1048576)
    if hashlib.sha256(data).hexdigest()!=os.environ['CR_SHA']:raise ValueError()
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        sys.path.insert(0,tmp)
        import {entrypoint}
        {entrypoint}.run()
except Exception:
    sys.exit('Marketplace worker stopped')
"""


class Channel:
    image = IMAGE

    def __init__(self, job, root, folder, store, *, output_root=None):
        self.job, self.root, self.folder, self.store = job, root, folder, store
        self.db = store.journal
        self.queue = QueueTransfers(store, Outputs(output_root or root, job))
        self.client = store.client
        self.key = store.job

    def _target(self, key):
        return {"Bucket": self.store.bucket, "Key": key}

    def _sign(self, action, key, **params):
        ttl = int(self.end - self.db.clock())
        if not 0 < ttl <= MAX_GRANT_SECONDS:
            raise TimeoutError("Channel deadline reached")
        with private_errors():
            url = self.client.generate_presigned_url(
                action, Params={**self._target(key), **params}, ExpiresIn=ttl
            )
            if not url.startswith("https://"):
                raise ValueError("Invalid URL")
        if self.db.clock() >= self.end:
            raise TimeoutError("Channel deadline reached")
        return url

    def _write(self, key, value):
        with private_errors():
            data = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.client.put_object(**self._target(key), Body=data)

    def clear(self, name):
        self.store.check_placement()
        row = self.db.db.execute(
            """SELECT c.bucket_hash FROM workers w LEFT JOIN channel_cleanup c ON w.id=c.worker
               WHERE w.id=? AND w.job=?""", (name, self.key)
        ).fetchone()
        if not row or row["bucket_hash"] not in (None, self.store.bucket_hash):
            raise ValueError("Unknown channel or wrong bucket")
        results = [
            self.store._remove_verified(f"{self.store.prefix}/workers/{name}/{kind}")
            for kind in ("task", "inputs", "code")
        ]
        if any(result != "verified" for result in results):
            raise OSError("Unconfirmed worker file cleanup")
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM channel_cleanup WHERE worker=? AND bucket_hash=?",
                         (name, self.store.bucket_hash))

    def recover(self, *, dispatch=False, bucket_only=False):
        """Under the dispatch lock, retry cleanup before any new reservation."""
        if self.db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
            raise ValueError("Reconcile open workers before recovery")
        if self.db.readonly or self.db.db.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('channel_cleanup','sweep_checks')"
        ).fetchone()[0] != 2:
            raise ValueError("Recovery requires a current writable journal")
        bucket = self.store.bucket_hash
        outstanding = self.db.outstanding_buckets(self.key)
        if bucket_only:
            if dispatch or (bucket not in outstanding and not self.db.db.execute(
                "SELECT 1 FROM revoked_outputs WHERE job=? AND bucket_hash=?", (self.key, bucket)
            ).fetchone()):
                raise ValueError("Expected a recorded bucket for cleanup only")
        elif outstanding - {bucket}:
            raise ValueError("Recover transfers in the original bucket")
        # Check before dispatch can sweep keys from a previous controller.
        with self.db.transaction():
            self.store.check_placement(bind=dispatch)
        pending = self.db.db.execute(
            """SELECT worker FROM channel_cleanup JOIN workers ON worker=id
               WHERE job=? AND bucket_hash=?""", (self.key, bucket)
        ).fetchall()
        failures = 0
        for row in pending:
            try:
                self.clear(row["worker"])
            except OSError:
                failures += 1
        transfers = self.queue.recover()
        sweep = self.store.sweep_revoked(incremental=dispatch)
        if failures:
            raise OSError(f"Unconfirmed worker cleanup count={failures}")
        if any(transfers[k] for k in ("cleanup_failed", "io_failed", "pending")):
            raise RuntimeError("Reconcile pending outputs before provisioning")
        return {"channels": len(pending), "transfers": transfers, "sweep": sweep}

    @contextmanager
    def prepare(self, job, row, *, delivery_sha=None):
        if job != self.job or row["job"] != self.key:
            raise ValueError("Wrong render job")
        scripts = ["session_worker.py", "frame_upload.py", "market_worker.py"]
        entrypoint = "market_worker"
        if delivery_sha is not None:
            doc = job.to_dict()
            if (not re.fullmatch("[a-f0-9]{64}", delivery_sha) or row["provider"] != "salad"
                    or doc["execution"]["sensitivity"] != "public" or len(doc["frames"]) != 1):
                raise ValueError("Expected one public Salad frame")
            scripts.append("salad_delivery.py")
            entrypoint = "salad_delivery"
        self.name = row["id"]
        self.end = min(row["deadline"] - 15, self.db.clock() + MAX_GRANT_SECONDS)
        prefix = f"{self.store.prefix}/workers/{self.name}/"
        self.task = prefix + "task"
        self.store.stage(self.root)
        inputs = job.to_dict()["inputs"]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            for script in scripts:
                archive.write(WORKER / script, script)
        code = buf.getvalue()
        # No worker object may be written until restart recovery knows its bucket.
        with self.db.transaction() as conn:
            conn.execute("INSERT INTO channel_cleanup(worker,bucket_hash) VALUES(?,?)",
                         (self.name, self.store.bucket_hash))
        try:
            self._write(prefix + "code", code)
            self._write(self.task, {})
            files = {
                path: {
                    "sha": sha,
                    "url": self._sign("get_object", self.store.asset_key(path)),
                }
                for path, sha in inputs["files"].items()
            }
            self._write(
                prefix + "inputs",
                {
                    "files": files,
                    "blend": inputs["blend"],
                    "build": inputs["blender_build"],
                    "version": inputs["blender_version"],
                },
            )
            seconds = int(self.end - self.db.clock())
            if seconds < 1:
                raise TimeoutError("No worker time left")
            self.env = {
                "CR_TASK": self._sign("get_object", self.task),
                "CR_CODE": self._sign("get_object", prefix + "code"),
                "CR_INPUTS": self._sign("get_object", prefix + "inputs"),
                "CR_SHA": hashlib.sha256(code).hexdigest(),
                "CR_SECONDS": str(seconds),
            }
            if delivery_sha is not None:
                self.env["CR_DELIVERY_SHA"] = delivery_sha
            boot = BOOT.format(entrypoint=entrypoint)
            self.command = [
                "/usr/bin/timeout",
                str(seconds),
                "/opt/blender/5.3/python/bin/python3.13",
                "-c",
                "import base64;exec(base64.b64decode('" + base64.b64encode(boot.encode()).decode() + "'))",
            ]
            if (
                any(len(x) > 1000 or any(c.isspace() for c in x) for x in self.env.values())
                or len(self.command[-1]) > 1000
            ):
                raise ValueError("Unsupported bootstrap size")
            yield self
        finally:
            self.clear(self.name)

    def _read(self, key):
        with private_errors():
            try:
                stream = self.client.get_object(**self._target(key))["Body"]
            except Exception as exc:
                if _missing_object(exc):
                    return None
                raise
            try:
                raw = stream.read(513)
            finally:
                stream.close()
            if len(raw) != 512:
                raise ValueError("Invalid declaration")
            return json.loads(raw)

    def render(self, lease, waiting, *, sleep=time.sleep):
        """One controller thread holds the journal. Renew the rest of the batch while polling."""
        self.db._owned(lease)
        if lease.job != self.key:
            raise StaleLease("Wrong job")
        token = hashlib.sha256(("reply-" + lease.token).encode()).hexdigest()[:32]
        reply = Lease(self.key, lease.frame, lease.shot, token)
        # Fence this metadata slot before signing so a crash still leaves a durable sweep.
        self.store.revoke(reply)
        key = self.store._attempt_key(token)
        try:
            self._write(
                self.task,
                {
                    "token": lease.token,
                    "request": request(self.job, lease.frame),
                    "reply": self._sign("put_object", key, ContentLength=512, IfNoneMatch="*"),
                },
            )
            issued = False
            timeout = self.job.to_dict()["execution"]["lease_seconds"]
            stop = min(self.end, self.db.clock() + timeout)
            while self.db.clock() < stop:
                self.db.renew([lease, *waiting])
                if not issued:
                    meta = self._read(key)
                    if meta is not None:
                        if meta["frame"] != lease.frame:
                            raise ValueError("Unexpected frame")
                        url = self.queue.issue(lease, meta["sha"], meta["size"], deadline=self.end)
                        self._write(self.task, {"token": lease.token, "output": url})
                        issued = True
                if issued:
                    status = self.queue.collect(lease)
                    if status != "pending":
                        return status
                sleep(1)
            raise TimeoutError("Controller deadline reached")
        finally:
            self.store.revoke(reply)


def recover_transfers(channel, *, wait_seconds=0, sleep=time.sleep, bucket_only=False):
    """Supervised cleanup only. Never quote, reserve or create a worker."""
    from blender_session import lock
    from blender_storage import SWEEP_GRACE_SECONDS

    if type(wait_seconds) is not int or not 0 <= wait_seconds <= MAX_GRANT_SECONDS + SWEEP_GRACE_SECONDS:
        raise ValueError("Invalid cleanup wait")
    path = channel.db.db.execute("PRAGMA database_list").fetchone()[2]
    if not path:
        raise ValueError("A durable worker journal is required")
    with lock(Path(path + ".market.lock")):
        return _recover_locked(channel, wait_seconds, sleep, bucket_only)


def _recover_locked(channel, wait_seconds, sleep, bucket_only):
    result = channel.recover(bucket_only=bucket_only)
    if wait_seconds and result["sweep"]["pending"]:
        store = channel.store
        latest = channel.db.db.execute(
            "SELECT MAX(sweep_after) FROM revoked_outputs WHERE job=? AND bucket_hash=?",
            (channel.key, store.bucket_hash),
        ).fetchone()[0]
        # No open workers. Keep dispatch fenced and release SQLite before waiting.
        sleep(min(wait_seconds, max(0, latest - store.clock())))
        result["sweep"] = store.sweep_revoked()
    if bucket_only:
        result["other_buckets_pending"] = len(channel.db.outstanding_buckets(channel.key) - {channel.store.bucket_hash})
    return result


def _transfer_plan(db, job, scope, wait, *, sweep_path=None):
    """Fingerprint exactly one job's recorded work before contacting storage."""
    import re
    from blender_storage import SWEEP_GRACE_SECONDS, check_endpoint

    doc = job.to_dict()
    key = doc["id"]
    if (set(scope) != {"job", "account_id", "bucket_name"} or scope["job"] != key
            or not re.fullmatch("[a-f0-9]{32}", scope["account_id"])
            or not re.fullmatch("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", scope["bucket_name"])
            or doc["execution"]["sensitivity"] != "public"
            or type(wait) is not int or not 0 <= wait <= MAX_GRANT_SECONDS + SWEEP_GRACE_SECONDS):
        raise ValueError("Invalid transfer scope")
    if db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone():
        raise ValueError("Reconcile open workers first")
    bucket = hashlib.sha256(scope["bucket_name"].encode()).hexdigest()
    endpoint = "https://" + scope["account_id"] + ".r2.cloudflarestorage.com"
    bound = check_endpoint(db, key, bucket, endpoint)

    def rows(sql):
        return [tuple(row) for row in db.db.execute(sql, (key, bucket))]

    channels = rows("""SELECT worker FROM channel_cleanup JOIN workers ON worker=id
                       WHERE job=? AND bucket_hash=? ORDER BY worker""")
    outputs = rows("""SELECT token,number,sha,size,expires,outcome FROM queue_outputs JOIN attempts USING(token)
                      WHERE job=? AND bucket_hash=? AND cleaned=0 ORDER BY token""")
    revoked = rows("""SELECT token,sweep_after FROM revoked_outputs
                      WHERE job=? AND bucket_hash=? ORDER BY token""")
    if (not (channels or outputs or revoked)
            or any(not re.fullmatch("studio-[a-f0-9]{16}", w[0]) for w in channels)
            or any(not re.fullmatch("[a-f0-9]{32}", r[0]) for r in outputs + revoked)):
        raise ValueError("Expected recorded marketplace work")
    proof = [job.json_text, scope, bound, wait, channels, outputs, revoked]
    extra = {}
    if sweep_path is not None:
        import math

        if (not bound or wait or channels or outputs or db.outstanding_buckets(key) - {bucket}
                or db.db.execute("""SELECT 1 FROM revoked_outputs JOIN sweep_checks
                    USING(job,bucket_hash,token) WHERE job=? AND bucket_hash=? AND verified_at<sweep_after""",
                    (key, bucket)).fetchone()
                or db.db.execute("SELECT 1 FROM attempts WHERE job=? AND ended IS NULL", (key,)).fetchone()):
            raise ValueError("Scheduled checks require an isolated, idle, verified target")
        # Keep the digest stable across partial success, including a lost scheduler reply.
        proof.extend(["sweep-only-v1", str(sweep_path)])
        extra = dict(sweep_only=True, run_after_unix=math.ceil(max(row[1] for row in revoked)))
    digest = hashlib.sha256(json.dumps(proof, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return dict(**extra, preview=True, endpoint_verified=bound, approval=digest, channels=len(channels), outputs=len(outputs),
                revoked=len(revoked), wait_seconds=wait, other_buckets_pending=len(db.outstanding_buckets(key) - {bucket}))


def recover_r2(path, key, scope_file, wait, approval, *, sweep_only=False):
    """Require an independently recorded target and explicit confirmation of the current plan."""
    from contextlib import closing
    from blender_batch import read
    from blender_session import lock
    from blender_state import Journal
    from blender_storage import PrivateStore

    with private_errors():
        scope_path = Path(scope_file)
        if scope_path.is_symlink() or not scope_path.is_file() or scope_path.stat().st_mode & 0o077:
            raise ValueError("Expected private scope")
        scope = read(scope_path)
        path = Path(path).resolve(strict=True)
        sweep_path = path if sweep_only else None
        with closing(Journal(path, readonly=True)) as db:
            job = db.load(key)
            if job.to_dict()["id"] != key:
                raise ValueError("Job identity mismatch")
            plan = _transfer_plan(db, job, scope, wait, sweep_path=sweep_path)
        if approval is None:
            return plan
        if plan["approval"] != approval:
            raise ValueError("Recovery plan changed")

        from file_transfer import get_r2_client

        with lock(Path(str(path) + ".market.lock")), closing(Journal(path, existing=True)) as db:
            with db.transaction():
                if db.load(key) != job or _transfer_plan(db, job, scope, wait, sweep_path=sweep_path) != plan:
                    raise ValueError("Recovery plan changed")
                if sweep_only:
                    pending = db.db.execute(
                        """SELECT COUNT(*) FROM revoked_outputs LEFT JOIN sweep_checks
                           USING(job,bucket_hash,token) WHERE job=? AND bucket_hash=? AND verified_at IS NULL""",
                        (key, hashlib.sha256(scope["bucket_name"].encode()).hexdigest()),
                    ).fetchone()[0]
                    if not pending or db.clock() < plan["run_after_unix"]:
                        return dict(preview=False, sweep_only=True, ok=not pending,
                                    sweep=dict(pending=pending, verified=0))
            client, config = get_r2_client()
            with closing(client):
                endpoint = "https://" + scope["account_id"] + ".r2.cloudflarestorage.com"
                if (config["account_id"] != scope["account_id"] or config["bucket_name"] != scope["bucket_name"]
                        or config["endpoint_url"] != endpoint or client.meta.endpoint_url != endpoint):
                    raise ValueError("Storage configuration changed")
                store = PrivateStore(client, scope["bucket_name"], job, journal=db)
                if sweep_only:
                    sweep = store.sweep_revoked(incremental=True)
                    return dict(preview=False, sweep_only=True, ok=not sweep["pending"], sweep=sweep)
                channel = Channel(job, path.parent, path.parent, store)
                result = _recover_locked(channel, wait, time.sleep, True)
                return dict(result, preview=False,
                            ok=not (result["sweep"]["pending"] or result["other_buckets_pending"]))
