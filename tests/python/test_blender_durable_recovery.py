"""Synthetic reservations only. Each transfer runs a fresh standard-library reader."""

from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

from test_blender_job import fixture, RenderJob
from test_blender_plan import quote
from blender_intent_reader import encode
from blender_budget import Approval, Budget
from blender_operator import _confirm, _handoff, _record
from blender_state import Journal

READER = Path(__file__).resolve().parents[2] / "tools/blender_intent_reader.py"


def _reserve(db, provider):
    data = fixture()
    data["execution"].update(providers=[provider], sensitivity="public", regions=["ANY"])
    job = RenderJob.resolve(**data, frames=[1])
    offer = quote(provider=provider, backend="CUDA", region="ANY", bounded_extras=True)
    key = db.submit(job)
    budget = Budget(db)
    approval = Approval(key, job.picture_hash, provider, "ANY", 1, offer["expires"])
    worker = budget.reserve(key, offer, approval)
    return key, budget, worker


def exercise(provider, transfer):
    """Use a fresh private destination. transfer(phase, digest, bytes or None) returns bytes."""
    def refused(phase, digest, data):
        try:
            transfer(phase, digest, data)
        except subprocess.CalledProcessError as exc:
            if exc.returncode == 1 and b"Synthetic handoff refused" in exc.stderr:
                return
            raise
        raise AssertionError("Invalid transfer accepted")

    with tempfile.TemporaryDirectory() as source:
        path = Path(source) / "controller.sqlite"
        with closing(Journal(path, clock=lambda: 1797466800)) as db:
            key, budget, worker = _reserve(db, provider)
            saved = {}

            def reader(folder, digest):
                body = (folder / "intent.json").read_bytes()
                if not saved:
                    refused("intent", digest, body[:100])
                    transfer("intent", digest, body)
                    saved["intent"] = (digest, body)
                    raise TimeoutError("Simulated lost reply")
                if saved["intent"] != (digest, body):
                    raise AssertionError("Changed reservation on retry")
                return transfer("intent", digest, body)

            try:
                _handoff(db, path, worker, reader=reader)
            except ValueError as exc:
                if "reader unavailable" not in str(exc):
                    raise
            else:
                raise AssertionError("Submitted without acknowledgement")
            if db.db.execute("SELECT COUNT(*) FROM market_submissions").fetchone()[0]:
                raise AssertionError("Unexpected submission marker")
            folder = _handoff(db, path, worker, reader=reader)
            budget.record(worker, "PROVISIONING", handle="simulation-" + worker)

            def confirm(folder, digest):
                body = (folder / "receipt.json").read_bytes()
                saved["receipt"] = (digest, body)
                refused("receipt", digest, body[:-1])
                record = json.loads(body)
                for change in (dict(held_micro_usd=1), dict(binding="0" * 64),
                               dict(deadline_us=record["deadline_us"] - 1), dict(receipt="untrusted")):
                    other = encode(dict(record, **change))
                    refused("receipt", sha256(other).hexdigest(), other)
                ack = transfer("receipt", digest, body)
                if ack != transfer("receipt", digest, body):
                    raise AssertionError("Receipt replay changed")
                refused("intent", *saved["intent"])
                return ack

            _confirm(db, folder, worker, "receipt", confirm)

    # The source and its journal have gone. Reopen each remote copy in another process.
    for phase, (digest, _) in saved.items():
        expected = sha256((worker + digest).encode("ascii")).hexdigest().encode("ascii")
        if transfer(phase, digest, None).strip() != expected:
            raise AssertionError("Stored phase changed")
    return dict(provider=provider, simulation=True, lost_reply_blocked=True, phases_verified=len(saved),
                sizes=[len(body) for _, body in saved.values()])


@unittest.skipUnless(os.name == "posix", "Directory sync requires POSIX")
class HandoffTests(unittest.TestCase):
    def test_record_excludes_job_and_refuses_extra_fields(self):
        from blender_intent_reader import validate

        with closing(Journal(":memory:", clock=lambda: 1797466800)) as db:
            key, budget, worker = _reserve(db, "salad")
            data = _record(db, worker, "intent")
            record = json.loads(data)
            self.assertEqual(set(record), {"format", "provider", "binding", "worker",
                                           "deadline_us", "held_micro_usd"})
            for value in (key, "scene.blend", "textures/oak.png", db.row(key)["picture"]):
                self.assertNotIn(value.encode(), data)
            for bad in (dict(project="private"), dict(held_micro_usd=True),
                        dict(deadline_us=-1), dict(provider="other"), dict(format="live")):
                with self.assertRaises(ValueError):
                    validate(encode(dict(record, **bad)), "intent")
            with self.assertRaises(ValueError):
                validate(b'{"worker":"duplicate",' + data[1:], "intent")
            budget.record(worker, "PROVISIONING", handle="untrusted")
            with self.assertRaises(ValueError):
                _record(db, worker, "receipt")

    def test_sync_failures_withhold_acknowledgement(self):
        from io import BytesIO
        from unittest.mock import patch
        from blender_intent_reader import durable

        with tempfile.TemporaryDirectory() as target:
            source = Path(target) / "controller.sqlite"
            with closing(Journal(source, clock=lambda: 1797466800)) as db:
                _, _, worker = _reserve(db, "salad")
                data = _record(db, worker, "intent")
                digest = sha256(data).hexdigest()
            previous = Path.cwd()
            try:
                os.chdir(target)
                with patch("os.fsync", side_effect=OSError("file sync failed")):
                    with self.assertRaises(OSError):
                        durable("intent", digest, BytesIO(data))
                self.assertFalse(Path("intent.json").exists())
                with patch("os.fsync", side_effect=[None, OSError("directory sync failed")]):
                    with self.assertRaises(OSError):
                        durable("intent", digest, BytesIO(data))
                self.assertEqual(Path("intent.json").read_bytes(), data)
                self.assertEqual(durable("intent", digest, BytesIO(data)), durable("intent", digest))
            finally:
                os.chdir(previous)

    def test_two_phase_restart(self):
        for provider in ("salad", "vast"):
            with self.subTest(provider=provider), tempfile.TemporaryDirectory() as target:
                def transfer(phase, digest, data):
                    action = "check" if data is None else "store"
                    return subprocess.run(
                        [sys.executable, "-ISB", READER, action, phase, digest],
                        cwd=target, input=data, capture_output=True, timeout=10, check=True, env={},
                    ).stdout

                self.assertEqual(exercise(provider, transfer)["phases_verified"], 2)
                self.assertEqual(sorted(os.listdir(target)), ["intent.json", "receipt.json"])
