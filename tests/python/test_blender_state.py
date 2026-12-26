"""Durable controller tests without Blender or a network."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_blender_job import fixture, RenderJob
from blender_state import Journal, StaleLease


class JournalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "state.db"
        self.now = 100
        self.db = self.connect()
        args = fixture()
        args["execution"].update(batch_size=1, max_retries=1)
        self.job = RenderJob.resolve(**args, frames=[1, 2001, 5400])
        self.key = self.db.submit(self.job)

    def connect(self):
        db = Journal(self.path, lambda: self.now)
        self.addCleanup(db.close)
        return db

    def test_interrupted_transaction(self):
        lease = self.db.claim(self.key, "A")[0]
        self.db.finish(lease, digest="f"*64)
        other = self.db.claim(self.key, "B")[0]
        code = """import os,sqlite3,sys
db=sqlite3.connect(sys.argv[1])
db.execute("UPDATE frames SET state='FAILED'")
db.execute("UPDATE jobs SET document='{}'")
os._exit(22)
"""
        result = subprocess.run([sys.executable, "-c", code, self.path])
        self.assertEqual(result.returncode, 22)
        db = self.connect()
        self.assertEqual(db.submit(self.job), self.key)
        self.assertEqual(db.load(self.key), self.job)
        self.assertEqual(db.status(self.key)["counts"], {"COMPLETED":1, "LEASED":1, "PENDING":1})
        self.assertEqual(other.shot, "close")
        db.finish(other, digest="e"*64)
        with self.assertRaises(StaleLease):
            self.db.finish(other, digest="d"*64)
        with self.assertRaises(ValueError):
            db.complete(self.key)
        doc = self.job.to_dict()
        doc["execution"]["budget_usd"] = 1
        with self.assertRaises(ValueError):
            db.submit(RenderJob(json.dumps(doc)))

    def test_concurrency_expiry_and_renewal(self):
        db = self.connect()
        first = self.db.claim(self.key, "one")[0]
        second = db.claim(self.key, "two")[0]
        self.assertFalse(db.claim(self.key, "three"))
        self.now += 59
        db.renew([second])
        self.now += 2
        with self.assertRaises(StaleLease):
            self.db.finish(first, digest="f"*64)
        retry = db.claim(self.key, "three")[0]
        self.assertEqual(retry.frame, first.frame)
        self.assertNotEqual(first.token, retry.token)
        db.finish(second, digest="e"*64)
        db.finish(retry, error="OOM")
        db.finish(db.claim(self.key, "four")[0], digest="b"*64)
        self.assertFalse(db.claim(self.key, "five"))
        self.assertEqual(db.status(self.key)["state"], "FAILED")
        self.assertEqual(db.status(self.key)["retries"], 1)

    def test_cancel_fences_outputs(self):
        lease = self.db.claim(self.key, "one")[0]
        self.connect().cancel(self.key)
        self.db.cancel(self.key)
        self.assertFalse(self.db.claim(self.key, "two"))
        with self.assertRaises(StaleLease):
            self.db.finish(lease, digest="d"*64)

    def test_finalise_and_deadline(self):
        for i in range(3):
            lease = self.db.claim(self.key, "one")[0]
            self.db.finish(lease, digest="f"*64)
        self.assertEqual(self.db.claim(self.key, "one"), [])
        self.db.complete(self.key)
        self.assertEqual(self.connect().status(self.key)["state"], "COMPLETED")
        key = self.db.submit(RenderJob.resolve(**fixture(), frames=[2]))
        self.db.claim(key, "one")
        self.now += 600
        self.assertFalse(self.db.claim(key, "two"))
        self.assertEqual(self.db.status(key)["state"], "FAILED")

    def test_deadline_caps_leases(self):
        from datetime import datetime, timezone
        args = fixture()
        args["execution"]["deadline"] = "2099-01-01T00:00:00Z"
        self.now = datetime(2099,1,1,tzinfo=timezone.utc).timestamp()-5
        key = self.db.submit(RenderJob.resolve(**args,frames=[1]))
        lease = self.db.claim(key,"worker")[0]
        self.db.renew([lease])
        self.now += 5
        with self.assertRaises(StaleLease):
            self.db.finish(lease,digest="a"*64)
        self.assertFalse(self.db.claim(key,"new"))
        self.assertEqual(self.db.row(key)["state"],"FAILED")
