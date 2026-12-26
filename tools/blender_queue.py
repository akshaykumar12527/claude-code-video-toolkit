"""Controller-side handoff between a queue delivery and validated local publication."""

import re
import tempfile
from pathlib import Path

from blender_state import Lease, StaleLease
from blender_storage import MAX_GRANT_SECONDS, private_errors


class CleanupError(OSError):
    """Publication and cleanup have separate recovery paths."""


class QueueTransfers:
    """Bind an upload to a claimed frame. A queue receipt alone never completes work."""

    def __init__(self, store, outputs):
        if store.journal is None or store.job != outputs.key:
            raise ValueError("Expected a matching durable output journal")
        self.store = store
        self.outputs = outputs
        self.db = store.journal
        picture = outputs.picture
        w, h = [n * picture["scale"] // 100 for n in picture["resolution"]]
        self.limit = 1024**2 + 10 * w * h

    def issue(self, lease, sha, size, *, deadline=None):
        """Persist the expected digest before granting a worker a single write target."""
        if (
            not isinstance(sha, str)
            or not re.fullmatch("[a-f0-9]{64}", sha)
            or type(size) is not int
            or not 0 < size <= self.limit
        ):
            raise ValueError("Invalid output declaration")
        with self.db.transaction() as conn:
            attempt = self.db._owned(lease)
            key = self.store._output(lease)
            end = attempt["expires"] if deadline is None else min(deadline, attempt["expires"])
            ttl = min(MAX_GRANT_SECONDS, int(end - self.db.clock()))
            if ttl < 1:
                raise StaleLease("Insufficient time to upload")
            # Four deliveries including the initial request. A new frame attempt
            # has its own token and consumes the journal's normal retry budget.
            changed = conn.execute(
                """INSERT INTO queue_outputs(token,bucket_hash,sha,size,grants) VALUES(?,?,?,?,1)
                ON CONFLICT(token) DO UPDATE SET grants=grants+1
                WHERE grants<4 AND cleaned=0 AND bucket_hash=excluded.bucket_hash
                AND sha=excluded.sha AND size=excluded.size""",
                (lease.token, self.store.bucket_hash, sha, size),
            )
            if not changed.rowcount:
                raise ValueError("Conflicting output or redelivery limit reached")
        with private_errors():
            url = self.store.client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": self.store.bucket,
                    "Key": key,
                    "ContentLength": size,
                    "IfNoneMatch": "*",
                },
                ExpiresIn=ttl,
            )
            if not url.startswith("https://"):
                raise ValueError("Invalid output grant")
        # A signing call can outlive the worker, lease or cancellation.
        self.db._owned(lease)
        if self.db.clock() >= end or self.store._revoked(lease.token):
            raise StaleLease("Upload grant expired or revoked")
        return url

    def _cleanup(self, lease):
        try:
            self.store.revoke(lease)
        except OSError:
            raise CleanupError("Could not remove output") from None
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE queue_outputs SET cleaned=1 WHERE token=?", (lease.token,)
            )

    def collect(self, lease):
        """Acknowledge only verified delivery. Retry retrieval until the lease expires."""
        row = self.db.db.execute(
            """SELECT q.*,a.outcome,a.expires FROM queue_outputs q JOIN attempts a USING(token)
            JOIN frames f USING(job,number) WHERE job=? AND number=? AND shot=? AND token=? AND bucket_hash=?""",
            (
                self.store.job,
                lease.frame,
                lease.shot,
                lease.token,
                self.store.bucket_hash,
            ),
        ).fetchone()
        if not row or lease.job != self.store.job:
            raise StaleLease("Unknown queue output")
        if row["outcome"] or row["expires"] <= self.db.clock():
            if not row["cleaned"]:
                self._cleanup(lease)
            return "accepted" if row["outcome"] == "COMPLETED" else "discarded"

        with tempfile.TemporaryDirectory(dir=self.outputs.root) as tmp:
            path = Path(tmp) / "delivery.png"
            try:
                self.store.fetch(lease, path, row["sha"], row["size"])
            except StaleLease:
                self._cleanup(lease)
                return "discarded"
            except OSError:
                return "pending"
            try:
                if path.stat().st_size != row["size"]:
                    raise ValueError("Unexpected frame length")
                self.outputs.publish(self.db, lease, path)
            except StaleLease:
                self._cleanup(lease)
                return "discarded"
            except (ValueError, SyntaxError):
                try:
                    self.db.finish(lease, error="INVALID_OUTPUT")
                except StaleLease:
                    pass  # The journal owns expiry and reassignment.

                self._cleanup(lease)
                return "discarded"
        self._cleanup(lease)
        return "accepted"

    def recover(self):
        """Poll only this job and bucket. Other buckets need their own authenticated client."""
        rows = self.db.db.execute(
            """SELECT job,number,shot,token FROM queue_outputs JOIN attempts USING(token)
            JOIN frames USING(job,number) WHERE job=? AND bucket_hash=? AND cleaned=0
               AND NOT EXISTS (
                 SELECT 1 FROM workers w WHERE w.id=attempts.owner AND w.job=attempts.job
                 AND w.state IN ('INTENT','PROVISIONING','READY','BUSY')
               )""",
            (self.store.job, self.store.bucket_hash),
        ).fetchall()
        counts = {
            "accepted": 0,
            "pending": 0,
            "discarded": 0,
            "cleanup_failed": 0,
            "io_failed": 0,
        }
        for row in rows:
            try:
                counts[self.collect(Lease(*row))] += 1
            except CleanupError:
                counts["cleanup_failed"] += 1
            except OSError:
                counts["io_failed"] += 1
        return counts
