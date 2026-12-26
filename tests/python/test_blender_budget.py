import concurrent.futures
from datetime import datetime, timezone
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock

from test_blender_plan import quote
from test_blender_job import fixture, RenderJob
from blender_state import Journal
from blender_budget import Approval, Budget, exposure


class BudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = datetime(2026, 12, 17, 0, 20, tzinfo=timezone.utc).timestamp()
        self.path = Path(tmp.name) / "db"
        self.db = Journal(self.path, lambda: self.now)
        self.addCleanup(self.db.close)
        self.b = Budget(self.db)
        self.job = RenderJob.resolve(**fixture(), frames=[1])
        self.key = self.db.submit(self.job)
        self.approval = Approval(
            self.key, self.job.picture_hash, "runpod", "EU", 0.30, "2026-12-17T01:00:00Z", True
        )
        self.offer = quote(bounded_extras=True)

    def test_race_and_delayed_bill(self):
        def start(i):
            db = Journal(self.path, lambda: self.now)
            try:
                b = Budget(db)
                worker = b.reserve(self.key, self.offer, self.approval)
                b.record(worker, "PROVISIONING", handle=str(i))
                return worker
            except ValueError:
                return None
            finally:
                db.close()

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            result = list(filter(None, pool.map(start, [1, 2])))
        self.assertEqual(len(result), 1)
        w = result[0]
        self.b.record(w, "CLOSED", billed=0.01)
        self.assertEqual(exposure(self.db.db.execute("SELECT * FROM workers").fetchone()), 178334)
        self.b.record(w, "CLOSED", billed=0.34)
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.b.reserve(self.key, self.offer, self.approval)

    def test_rejections(self):
        for changes in (
            {"bounded_extras": False},
            {"region": "US"},
            {"gpu_usd_h": 4},
            {"expires": "2026-12-17T00:10:00Z"},
            {"startup_s": 500},
        ):
            with self.assertRaises(ValueError):
                self.b.reserve(self.key, {**self.offer, **changes}, self.approval)
        with self.assertRaises(ValueError):
            self.b.reserve(self.key, self.offer, None)
        self.assertEqual(self.db.db.execute("SELECT count(*) FROM workers").fetchone()[0], 0)

    def test_lost_create_and_timeout(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        terminate = Mock()
        report = self.b.audit("runpod", lambda: [dict(name=w, id="unknown")], terminate)
        terminate.assert_not_called()
        self.assertEqual(report[0]["status"], "UNRESOLVED")
        with self.assertRaisesRegex(ValueError, "Reconcile"):
            self.b.reserve(self.key, self.offer, self.approval)

    def test_failed_delete_and_reconciliation(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(w, "PROVISIONING", handle="owned")
        self.b.record(w, "READY")
        pods = [dict(name=w, id="owned"), dict(name="studio-other", id="other")]
        self.assertFalse(self.b.audit("runpod", lambda: pods))
        self.now += 31
        failed = Mock(side_effect=TimeoutError())
        self.b.audit("runpod", lambda: pods, failed)
        failed.assert_called_once_with("owned")
        report = self.b.audit("runpod", lambda: pods, lambda _: pods.pop(0))
        self.assertEqual(report[0]["status"], "CLOSED")
        self.assertEqual(pods[0]["id"], "other")

    def test_provision_deadline(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(w, "PROVISIONING", handle="one")
        self.now += 121
        with self.assertRaises(ValueError):
            self.b.record(w, "READY")

    def test_definite_rejection_only(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        receipt = dict(name=w, status="rejected", reserved_usd=0, http_status=400)
        for changes in ({"id": "one"}, {"status": "pending"}, {"http_status": 503}, {"name": "another"}):
            with self.assertRaises(ValueError):
                self.b.reject(w, {**receipt, **changes})
        self.b.reject(w, receipt)
        self.assertNotEqual(w, self.b.reserve(self.key, self.offer, self.approval))

    def test_confirm_absent_after_lost_delete(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(w, "PROVISIONING", handle="owned")
        pods = [dict(name=w, id="owned")]

        def lost(handle):
            pods.clear()
            raise TimeoutError()

        self.now += 121
        self.assertEqual(self.b.audit("runpod", lambda: pods, lost)[0]["status"], "UNRESOLVED")
        self.assertEqual(self.b.audit("runpod", lambda: pods)[0]["status"], "CLOSED")
        self.assertGreater(exposure(self.db.db.execute("SELECT * FROM workers").fetchone()), 0)

    def test_unused_intent(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b._release_unallocated(w, "NOT_SUBMITTED")
        second = self.b.reserve(self.key, self.offer, self.approval)
        self.assertNotEqual(second, w)
        self.assertEqual(self.b.audit("runpod", lambda: [])[0]["status"], "UNRESOLVED")

    def test_cost_snapshot(self):
        import sqlite3

        from blender_dispatch import report
        from blender_reporting import display

        worker = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(worker, "PROVISIONING", handle="private-receipt")
        self.b.record(worker, "READY")
        self.b.record(worker, "BUSY")
        lease = self.db.claim(self.key, worker)[0]
        self.now += 10
        self.db.finish(lease, error="TRANSFER")
        self.b.record(worker, "CLEANUP_REQUIRED")
        with self.assertRaises(ValueError):
            self.b.settle(worker, 0.1)
        snap = Journal(self.path, lambda: self.now, readonly=True)
        try:
            view = report(snap, self.key)
            self.assertEqual(view["cleanup_required"], 1)
            self.assertEqual(view["failed_attempts"], 1)
            self.assertAlmostEqual(view["estimated_failed_lease_usd"], 10 * 0.91 / 3600)
            self.assertNotIn("private-receipt", str(view))
            self.assertIn("cleanup required 1", display(view))
            with self.assertRaises(sqlite3.OperationalError):
                snap.db.execute("DELETE FROM workers")
        finally:
            snap.close()
        self.b.record(worker, "CLOSED", billed=0.01)
        self.assertIsNone(report(self.db, self.key)["settled_usd"])
        self.b.settle(worker, 0.02)
        view = report(self.db, self.key)
        self.assertEqual(view["settled_usd"], 0.02)
        self.assertIsNone(view["settled_per_frame_usd"])
        self.assertGreater(view["committed_usd"], 0.02)
        self.b.record(worker, "CLOSED", billed=0.03)
        self.assertIsNone(report(self.db, self.key)["settled_usd"])

    def test_overlap_and_compute_projection(self):
        from blender_dispatch import report

        job = RenderJob.resolve(**fixture(), frames=[1, 2, 3])
        key = self.db.submit(job)
        approval = Approval(key, job.picture_hash, "runpod", "EU", 0.30, self.approval.expires, True)
        worker = self.b.reserve(key, self.offer, approval)
        self.b.record(worker, "PROVISIONING", handle="hidden")
        self.now += 5
        self.b.record(worker, "READY")
        self.b.record(worker, "BUSY")
        leases = self.db.claim(key, worker)
        self.assertIsNone(report(self.db, key)["projected_compute_usd"])
        self.now += 4
        self.db.finish(leases[0], digest="1" * 64)
        active = report(self.db, key)
        self.assertEqual(active["unleased_s"], 5)
        self.assertAlmostEqual(active["projected_compute_usd"], 27 * 0.91 / 3600)
        self.now += 3
        self.db.finish(leases[1], error="TRANSFER")
        live = report(self.db, key)
        self.assertEqual(live["failed_only_s"], 0)
        self.assertIsNone(live["projected_compute_usd"])
        self.now += 2
        self.db.finish(leases[2], error="TRANSFER")
        self.now += 6
        self.b.record(worker, "CLOSED")
        view = report(self.db, key)
        self.assertAlmostEqual(view["estimated_gpu_hours"], 20 / 3600)
        self.assertEqual(view["unleased_s"], 11)
        self.assertEqual(view["failed_only_s"], 5)
        self.assertEqual(view["workers"][0]["failed_only_s"], 5)
        self.assertAlmostEqual(view["estimated_failed_lease_usd"], 9 * 0.91 / 3600)
        self.assertAlmostEqual(view["estimated_compute_per_frame_usd"], 20 * 0.91 / 3600)
        self.assertIsNone(view["settled_per_frame_usd"])

    def test_expired_lease_clips_time_before_and_after_reaping(self):
        from blender_dispatch import report

        job = RenderJob.resolve(**fixture(), frames=[1, 2])
        key = self.db.submit(job)
        approval = Approval(key, job.picture_hash, "runpod", "EU", 0.30, self.approval.expires, True)
        worker = self.b.reserve(key, self.offer, approval)
        self.b.record(worker, "PROVISIONING", handle="hidden")
        self.b.record(worker, "READY")
        self.b.record(worker, "BUSY")
        leases = self.db.claim(key, worker)
        self.now += 5
        self.db.finish(leases[0], digest="1" * 64)
        self.now += 65
        view = report(self.db, key)
        self.assertEqual(view["unleased_s"], 10)
        self.assertIsNone(view["projected_compute_usd"])
        self.db.refresh(key)
        self.now += 5
        self.b.record(worker, "CLOSED")
        view = report(self.db, key)
        self.assertEqual(view["unleased_s"], 15)
        self.assertEqual(view["failed_only_s"], 55)
        self.assertEqual(view["failed_attempts"], 1)

    def test_receipt_gap_and_unused_intent(self):
        from blender_dispatch import report

        worker = self.b.reserve(self.key, self.offer, self.approval)
        self.now += 8
        self.assertIsNone(report(self.db, self.key)["estimated_gpu_hours"])
        self.b._release_unallocated(worker, "NOT_SUBMITTED")
        view = report(self.db, self.key)
        self.assertEqual(view["estimated_gpu_hours"], 0)
        self.assertEqual(view["unleased_s"], 0)
        self.assertIsNone(view["estimated_compute_per_frame_usd"])

    def test_forecast_requires_enough_time_and_includes_teardown_on_completion(self):
        from blender_dispatch import report

        job = RenderJob.resolve(**fixture(), frames=[1, 2])
        key = self.db.submit(job)
        approval = Approval(key, job.picture_hash, "runpod", "EU", 0.30, self.approval.expires, True)
        worker = self.b.reserve(key, self.offer, approval)
        self.b.record(worker, "PROVISIONING", handle="hidden")
        self.b.record(worker, "READY")
        self.b.record(worker, "BUSY")
        leases = self.db.claim(key, worker)
        self.now += 4
        self.db.finish(leases[0], digest="1" * 64)
        self.db.db.execute("UPDATE workers SET deadline=? WHERE id=?", (self.now + 3, worker))
        self.assertIsNone(report(self.db, key)["projected_compute_usd"])
        self.now += 1
        self.db.finish(leases[1], digest="2" * 64)
        self.db.refresh(key)
        self.db.complete(key)
        self.assertIsNone(report(self.db, key)["projected_compute_usd"])
        self.now += 2
        self.b.record(worker, "CLOSED")
        result = report(self.db, key)
        self.assertAlmostEqual(result["projected_compute_usd"], 7 * 0.91 / 3600)
        self.assertEqual(result["projected_compute_usd"], result["estimated_compute_usd"])
        self.assertEqual(result["unleased_s"], 2)

    def test_replacement_wave_cannot_inherit_prior_throughput(self):
        from blender_dispatch import report

        args = fixture()
        args["execution"]["batch_size"] = 1
        job = RenderJob.resolve(**args, frames=[1, 2, 3])
        key = self.db.submit(job)
        approval = Approval(key, job.picture_hash, "runpod", "EU", 0.60, self.approval.expires, True)
        first = self.b.reserve(key, self.offer, approval)
        self.b.record(first, "PROVISIONING", handle="first")
        self.b.record(first, "READY")
        self.b.record(first, "BUSY")
        lease = self.db.claim(key, first)[0]
        self.now += 3
        self.db.finish(lease, digest="1" * 64)
        self.assertIsNotNone(report(self.db, key)["projected_compute_usd"])
        self.b.record(first, "CLOSED")
        second = self.b.reserve(key, self.offer, approval)
        self.assertIsNone(report(self.db, key)["estimated_compute_per_frame_usd"])
        self.b.record(second, "PROVISIONING", handle="second")
        self.b.record(second, "READY")
        view = report(self.db, key)
        self.assertIsNotNone(view["estimated_compute_per_frame_usd"])
        self.assertIsNone(view["projected_compute_usd"])

    def test_paid_report_cli(self):
        import io
        import json
        from argparse import Namespace
        from contextlib import redirect_stdout

        from blender_batch import main

        worker = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(worker, "PROVISIONING", handle="hidden")
        self.b.record(worker, "READY")
        self.b.record(worker, "BUSY")
        lease = self.db.claim(self.key, worker)[0]
        self.now += 3
        self.db.finish(lease, digest="1" * 64)
        self.b.record(worker, "CLOSED")
        self.b.settle(worker, 0.02)
        for action in ("report", "logs", "status"):
            output = io.StringIO()
            args = Namespace(action=action, journal=self.path, job=self.key, text=action == "status")
            with redirect_stdout(output):
                self.assertEqual(main(args), 0)
            self.assertNotIn("hidden", output.getvalue())
            if action == "report":
                self.assertEqual(json.loads(output.getvalue())["settled_per_frame_usd"], 0.02)
            elif action == "logs":
                self.assertEqual(json.loads(output.getvalue())[-1]["kind"], "SETTLED")
            else:
                self.assertIn("1/1 frames", output.getvalue())
                self.assertIn("Estimated GPU hours 0.000833", output.getvalue())
                self.assertIn("projected compute unknown", output.getvalue())

    def test_ten_worker_shared_ceiling(self):
        import threading

        from blender_dispatch import report

        args = fixture()
        args["execution"].update(max_workers=11, budget_usd=2, providers=["salad"], sensitivity="public")
        job = RenderJob.resolve(**args, frames=list(range(1, 34)))
        key = self.db.submit(job)
        approval = Approval(key, job.picture_hash, "salad", "EU", 1.80, self.approval.expires)
        offer = quote(provider="salad", capacity=11, bounded_extras=True)
        inventory = []
        for i in range(10):
            worker = self.b.reserve(key, offer, approval)
            self.b.record(worker, "PROVISIONING", handle=str(i))
            self.b.record(worker, "READY")
            self.b.record(worker, "BUSY")
            inventory.append(dict(name=worker, id=str(i)))
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.b.reserve(key, offer, approval)
        barrier = threading.Barrier(10, timeout=15)

        def claim(item):
            db = Journal(self.path, lambda: self.now)
            try:
                barrier.wait()
                return db.claim(key, item["name"])
            finally:
                db.close()

        with concurrent.futures.ThreadPoolExecutor(10) as pool:
            batches = list(pool.map(claim, inventory))
        self.assertEqual(len({x.frame for batch in batches for x in batch}), 30)
        self.now += 8
        for batch in batches:
            self.db.finish(batch[0], digest="b" * 64)
        self.db.cancel(key)
        self.assertEqual(report(self.db, key)["cleanup_required"], 10)

        def remove(handle):
            inventory[:] = [item for item in inventory if item["id"] != handle]

        self.b.audit("salad", lambda: inventory.copy(), remove)
        self.assertFalse(inventory)
        result = report(self.db, key)
        self.assertEqual(result["active_workers"], 0)
        self.assertEqual(result["valid"], 10)
        self.assertAlmostEqual(result["estimated_gpu_hours"], 80 / 3600)
        self.assertEqual(result["failed_only_s"], 0)
        self.assertEqual(result["unleased_s"], 0)
        self.assertEqual(result["committed_usd"], 1.78334)

    def test_headroom_matches_real_hold_and_retains_larger_receipt(self):
        from blender_budget import headroom

        values = {
            "provider": "runpod", "ceiling": 0.30, "workers": 1, "seconds": 600,
            "hourly": 1.01, "fixed": 0.01,
        }
        projection = headroom(self.db, **values)
        self.assertEqual(projection["worker_hold_usd"], 0.178334)
        self.assertEqual(self.db.db.execute("SELECT count(*) FROM workers").fetchone()[0], 0)
        worker = self.b.reserve(self.key, self.offer, self.approval)
        live = headroom(self.db, **values)
        self.assertEqual(live["committed_usd"], projection["worker_hold_usd"])
        self.assertEqual(live["shortfall_usd"], 0.056668)
        self.assertFalse(live["fits_budget"])
        self.assertTrue(live["requires_reconciliation"])
        self.b.record(worker, "PROVISIONING", handle="private")
        self.b.record(worker, "CLOSED", billed=0.36)
        closed = headroom(self.db, **values)
        self.assertEqual(closed["committed_usd"], 0.36)
        self.assertEqual(closed["uncommitted_usd"], 0)
        self.assertFalse(closed["requires_reconciliation"])
        with self.assertRaises(ValueError):
            headroom(self.db, **{**values, "provider": "salad"})

    def test_headroom_cli(self):
        import argparse
        import io
        import json
        from contextlib import redirect_stdout

        from blender_batch import add_parser, main

        parser = argparse.ArgumentParser()
        add_parser(parser.add_subparsers())
        args = parser.parse_args([
            "batch", "headroom", "--journal", str(self.path), "--provider", "salad",
            "--ceiling-usd", "5", "--workers", "10", "--seconds", "600",
            "--hourly-usd", "0.9", "--fixed-usd", "0.6",
        ])
        before = self.path.read_bytes()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(args), 0)
        self.assertEqual(json.loads(out.getvalue())["shortfall_usd"], 2.5)
        for field, value in (("workers", 0), ("seconds", -2), ("hourly_usd", float("nan")), ("fixed_usd", -1)):
            with self.subTest(field=field), redirect_stdout(io.StringIO()):
                self.assertEqual(main(argparse.Namespace(**{**vars(args), field: value})), 2)
        self.assertEqual(self.path.read_bytes(), before)
