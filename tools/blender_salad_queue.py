"""One correlation-only probe per dedicated hosted queue. No live CLI entry point."""

import hashlib
import re
from uuid import UUID, uuid4

from blender_market import CatalogError, Marketplace


def _identifier(value):
    try:
        if isinstance(value, str) and str(UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise CatalogError("Invalid Salad queue identifier")


class SaladQueueProbe(Marketplace):
    """Controller transport only. Never pass scene data, grants or provider keys as job input."""

    def __init__(self, session, args, journal, name, queue_id):
        super().__init__(session, args)
        key, org, project = args
        if not key or any(not isinstance(s, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s)
                          for s in (org, project, name)):
            raise CatalogError("Invalid Salad queue scope")
        self.name = name
        self.queue_id = _identifier(queue_id)
        self.headers = {"Salad-Api-Key": key}
        self.base = f"https://api.salad.com/api/public/organizations/{org}/projects/{project}/queues/{name}"
        self.scope = hashlib.sha256(self.base.encode()).hexdigest()
        self.journal = journal
        self._marker = str(uuid4())
        with journal.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS salad_probes(
                queue_id TEXT PRIMARY KEY, scope TEXT NOT NULL UNIQUE,
                marker TEXT NOT NULL UNIQUE, receipt TEXT UNIQUE)""")

    def delivery_digest(self):
        """Pin the dedicated worker before submitting with this same probe instance."""
        return hashlib.sha256(self._marker.encode("ascii")).hexdigest()

    def _check_queue(self):
        queue = self._call("GET", "")
        if queue.get("id") != self.queue_id or queue.get("name") != self.name:
            raise CatalogError("Salad queue identity changed")
        return queue

    @staticmethod
    def _input(marker):
        return {"toolkit_probe": marker}

    def _receipt(self):
        row = self.journal.db.execute(
            "SELECT * FROM salad_probes WHERE queue_id=?", (self.queue_id,)
        ).fetchone()
        if not row or row["scope"] != self.scope or not row["receipt"]:
            raise CatalogError("Missing or unresolved Salad probe receipt")
        return row["marker"], _identifier(row["receipt"])

    def submit_once(self, *, group_id):
        """Commit intent before POST. Any lost or malformed reply requires manual review."""
        # A running group can name the queue while the queue lists no consumers.
        # Check only on submission. A detached job must still be cancellable.
        expected = _identifier(group_id)
        groups = self._check_queue().get("container_groups")
        if not isinstance(groups, list) or len(groups) != 1 or not isinstance(groups[0], dict):
            raise CatalogError("Expected one attached Salad group")
        group = groups[0]
        if (group.get("id") != expected or type(group.get("replicas")) is not int
                or group["replicas"] != 1 or group.get("queue_connection") != {
                    "queue_name": self.name, "port": 8080, "path": "/render"
                }):
            raise CatalogError("Unexpected Salad delivery group")
        marker = self._marker
        with self.journal.transaction() as db:
            if not db.execute(
                "INSERT OR IGNORE INTO salad_probes(queue_id,scope,marker) VALUES(?,?,?)",
                (self.queue_id, self.scope, marker),
            ).rowcount:
                raise CatalogError("Salad probe already attempted")
        payload = self._input(marker)
        reply = self._call("POST", "/jobs", body={"input": payload})
        receipt = _identifier(reply.get("id"))
        if reply.get("input") != payload:
            raise CatalogError("Salad probe input mismatch")
        with self.journal.transaction() as db:
            if not db.execute(
                "UPDATE salad_probes SET receipt=? WHERE queue_id=? AND marker=? AND receipt IS NULL",
                (receipt, self.queue_id, marker),
            ).rowcount:
                raise CatalogError("Salad probe intent changed")

    def observe(self):
        return self._observe(*self._receipt())

    def _observe(self, marker, receipt):
        self._check_queue()
        job = self._call("GET", "/jobs/" + receipt)
        if job.get("id") != receipt or job.get("input") != self._input(marker):
            raise CatalogError("Salad probe identity changed")
        if job.get("status") not in ("pending", "running", "succeeded", "cancelled", "failed"):
            raise CatalogError("Invalid Salad probe state")
        return job["status"]

    def cancel(self):
        """Never delete a queue or infer cancellation from an HTTP acknowledgement."""
        marker, receipt = self._receipt()
        if self._observe(marker, receipt) in ("pending", "running"):
            self._call("DELETE", "/jobs/" + receipt)
        return self._observe(marker, receipt)
