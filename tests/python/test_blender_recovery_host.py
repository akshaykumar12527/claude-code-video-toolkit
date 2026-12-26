"""Synthetic cross-host watchdog exercise. No account access or render assets."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager, nullcontext
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from blender_session import digest
from blender_state import Journal, Lease, StaleLease

PROVIDERS = ("salad", "vast")
NAME = "studio-0000000000000001"


def stage(folder, delay):
    with primary(folder, delay) as hashes:
        return hashes


@contextmanager
def primary(folder, delay):
    """Run on the source. Keep just two checked exports and the separate digest record."""
    from blender_batch import recovery_snapshot
    from test_blender_job import RenderJob, fixture

    hashes = {}
    deadline = time.time() + delay
    with tempfile.TemporaryDirectory() as source, ExitStack() as stack:
        for provider in PROVIDERS:
            path = Path(source) / provider
            data = fixture()
            data["execution"].update(
                providers=[provider], regions=["ANY"], sensitivity="public", max_retries=1, batch_size=2,
            )
            db = stack.enter_context(closing(Journal(path)))
            key = db.submit(RenderJob.resolve(**data, frames=[1, 2]))
            first, _ = db.claim(key, NAME)
            db.finish(first, digest="1" * 64)
            now = time.time()
            db.db.execute(
                """INSERT INTO workers(id,job,provider,state,started,deadline,seen,handle,reserved)
                VALUES(?,?,?,'BUSY',?,?,?,'123456',250000)""",
                (NAME, key, provider, now, deadline, now),
            )
            db.db.execute("INSERT INTO market_submissions VALUES(?)", (NAME,))
            hashes[provider] = recovery_snapshot(path, folder / f"{provider}.sqlite")["sha256"]
        yield hashes


def _recover_frame(db, key):
    # Advance only the isolated journal clock, after measuring real watchdog latency.
    attempt = db.db.execute("SELECT * FROM attempts WHERE ended IS NULL").fetchone()
    lost = Lease(key, 2, "wide", attempt["token"])
    after_expiry = max(db.clock(), attempt["expires"] + 1)
    db.clock = lambda: after_expiry
    retry, = db.claim(key, "replacement")
    if retry.frame != 2 or retry.token == lost.token:
        raise RuntimeError("Unexpected frame reassignment")
    try:
        db.finish(lost, digest="3" * 64)
    except StaleLease:
        pass
    else:
        raise RuntimeError("Stale completion accepted")
    db.finish(retry, digest="2" * 64)
    db.refresh(key)
    frames = db.db.execute(
        "SELECT number, generation, digest FROM frames WHERE job=? ORDER BY number", (key,)
    )
    if [tuple(r) for r in frames] != [(1, 1, "1" * 64), (2, 2, "2" * 64)]:
        raise RuntimeError("Completed frame changed or retry lost")
    if db.row(key)["state"] != "FINALISING":
        raise RuntimeError("Recovered frames incomplete")


def _exercise(folder, provider, expected):
    from blender_budget import Budget, exposure
    from blender_market import CatalogError, reconcile
    from blender_recovery import _Marketplace
    from blender_watchdog import watch

    path = folder / f"{provider}.sqlite"
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / "copy.sqlite"
        shutil.copyfile(path, copy)
        if digest(copy) != expected:
            raise ValueError("Snapshot mismatch")
        with closing(Journal(copy)) as db:
            row = db.db.execute("SELECT * FROM workers").fetchone()
            if row["provider"] != provider or row["id"] != NAME or row["handle"] != "123456":
                raise ValueError("Unexpected synthetic worker")
            active = db.db.execute("SELECT owner FROM attempts WHERE ended IS NULL").fetchall()
            if [r[0] for r in active] != [NAME]:
                raise ValueError("Missing synthetic lease")
            remaining = row["deadline"] - time.time()
            if not 0 < remaining <= 120:
                raise ValueError("Expected a pending deadline within two minutes")
            api = _Marketplace(provider, [{"id": row["handle"], "name": NAME}], "success")
            # An open pipe rules out local EOF as the reason for cleanup.
            read, write = os.pipe()
            with os.fdopen(read) as pipe, os.fdopen(write, "w"):
                watch(db, NAME, pipe, lambda: None, connector=lambda _: nullcontext(api))
            closed = db.db.execute("SELECT * FROM workers").fetchone()
            if (api.resources or closed["state"] != "CLOSED" or closed["ended"] < row["deadline"]
                    or exposure(closed) != exposure(row)):
                raise RuntimeError("Deadline or hold check failed")
            _recover_frame(db, row["job"])

        # A stale receipt must never authorize removal of the replacement.
        shutil.copyfile(path, copy)
        if digest(copy) != expected:
            raise ValueError("Snapshot mismatch")
        with closing(Journal(copy)) as db:
            replacement = _Marketplace(provider, [{"id": "999", "name": NAME}], "success")
            with patch.object(replacement, "destroy", side_effect=AssertionError) as destroy:
                try:
                    reconcile(replacement, Budget(db), NAME, require_receipt=True)
                except CatalogError:
                    pass
                else:
                    raise RuntimeError("Changed identity accepted")
                destroy.assert_not_called()
            unresolved = db.db.execute("SELECT * FROM workers").fetchone()
            if unresolved["state"] != "CLEANUP_REQUIRED" or exposure(unresolved) != exposure(row):
                raise RuntimeError("Lost unresolved hold")
        if digest(path) != expected:
            raise RuntimeError("Original export changed")
        return dict(provider=provider, waited_s=round(remaining, 3),
                    late_s=round(closed["ended"] - row["deadline"], 3),
                    retained_micro_usd=exposure(unresolved), replacement_refused=True,
                    completed_preserved=True, abandoned_recovered=True, stale_refused=True)


def receive(folder, hashes):
    """Run with only the test modules, synthetic exports and expected hashes."""
    with (patch("socket.socket", side_effect=AssertionError),
          patch("blender_market.credentials", side_effect=AssertionError),
          ThreadPoolExecutor(max_workers=2) as pool):
        futures = [pool.submit(_exercise, folder, p, hashes[p]) for p in PROVIDERS]
        return [task.result() for task in futures]


@unittest.skipUnless(os.name == "posix", "POSIX watchdog pipes required")
class HostHandoffTests(unittest.TestCase):
    def test_uncertain_primary_blocks_recovery(self):
        import blender_primary_loss as loss

        for failure in ("present", "unavailable", "changed"):
            with (self.subTest(failure=failure), patch.object(loss, "docker") as docker,
                  patch.object(loss, "receive") as receive_copy, patch.object(loss.time, "sleep")):
                identities = iter((b"original", b"other"))
                def command(*args):
                    if args[0] == "run":
                        return b"a" * 64
                    if args[0] == "logs":
                        return b"{}"
                    if args[0] == "info":
                        return next(identities)
                    if args[0] == "ps" and failure == "changed":
                        return b""
                    if args[0] == "ps" and failure == "unavailable":
                        raise OSError("Inventory unavailable")
                    return b"a" * 64

                docker.side_effect = command
                with self.assertRaises(OSError if failure == "unavailable" else RuntimeError):
                    loss.exercise()
                receive_copy.assert_not_called()
                docker.assert_any_call("kill", "--signal=KILL", "a" * 64)

    def test_deadline_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            hashes = stage(folder, 6)
            results = receive(folder, hashes)
            self.assertEqual([r["provider"] for r in results], list(PROVIDERS))
            self.assertTrue(all(r["retained_micro_usd"] == 250000 for r in results))
            # Allow for the one-second polling interval and scheduling on shared CI.
            self.assertTrue(all(0 <= r["late_s"] <= 5 for r in results), results)
            with self.assertRaisesRegex(ValueError, "Snapshot mismatch"):
                receive(folder, dict.fromkeys(PROVIDERS, "0" * 64))
