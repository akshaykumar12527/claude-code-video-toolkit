"""Supervised submission with local storage and HTTP doubles. Never use real accounts."""

import argparse
from contextlib import ExitStack, closing, nullcontext
from pathlib import Path
import hashlib
import io
import json
from unittest import TestCase
from unittest.mock import patch

import test_blender_market as market
from blender_batch import add_parser, main
from blender_submit import submit


class SubmitTests(TestCase):
    def setUp(self):
        fixture = self.case = market.MarketplaceTests("test_vast")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        root = fixture.root
        self.journal = root / "state"
        self.job = root / "job.json"
        self.job.write_text(fixture.job.json_text)
        self.file = root / "request.json"
        profile = root / "private-config"
        profile.write_text("test profile")
        profile.chmod(0o600)
        self.request = dict(
            provider="vast", account=12345678, ceiling_usd=2, expires="2026-12-17T01:00:00Z",
            terms=dict(startup_s=20, load_s=1, transfer_s=3, idle_s=0, seconds_per_frame=8,
                       retry_fraction=0.1, fixed_usd=0.01, bounded_extras=True),
            storage=dict(account_id="a" * 32, bucket_name="private"),
            recovery=dict(alias="fixture", profile=str(profile), scope="b" * 32),
        )
        self.file.touch(mode=0o600)
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.stack = stack
        self.connector = stack.enter_context(patch("blender_submit.connect"))
        self.connector.side_effect = lambda provider: nullcontext(getattr(fixture, provider))
        self.preflight = stack.enter_context(patch("blender_submit.check_recovery", return_value={"ok": True}))
        stack.enter_context(patch("blender_submit._request", return_value={"id": 12345678}))
        for api in (fixture.salad, fixture.vast):
            stack.enter_context(patch.object(api, "audit_inventory", return_value=[]))
        self.client = stack.enter_context(patch("file_transfer.get_r2_client", return_value=fixture.fake_r2()))
        stack.enter_context(patch("blender_batch.preflight"))
        guard = stack.enter_context(patch("blender_watchdog.guard"))
        guard.return_value.__enter__.return_value.poll.return_value = None
        self.replies = []

        def accept(phase, payload):
            self.replies.append(phase)
            return hashlib.sha256(payload).hexdigest()

        self.delivery = stack.enter_context(patch("blender_submit.delivery", return_value=accept))

    def cli(self, approval=None, code=0):
        self.file.write_text(json.dumps(self.request))
        parser = argparse.ArgumentParser()
        add_parser(parser.add_subparsers())
        args = ["batch", "submit", str(self.job), "--journal", str(self.journal), "--request", str(self.file)]
        if approval is not None:
            args += ["--approve-start", approval]
        out = io.StringIO()

        def run(*values):
            return submit(*values, clock=self.case.db.clock, sleep=lambda _: None)

        with patch("blender_submit.submit", side_effect=run), patch("sys.stdout", out):
            result = main(parser.parse_args(args))
        self.assertEqual(result, code, out.getvalue())
        for secret in ("private-key", str(self.case.root), "12345678", "a" * 32, "b" * 32):
            self.assertNotIn(secret, out.getvalue())
        return json.loads(out.getvalue())

    def test_preview_offline_and_changed_terms(self):
        self.journal = self.case.root / "new.sqlite"
        preview = self.cli()
        self.assertTrue(preview["preview"])
        self.assertGreater(preview["hold_usd"], 0)
        self.request["terms"]["fixed_usd"] = 0.02
        self.assertIn("error", self.cli(preview["approval"], 2))
        self.assertFalse(self.journal.exists())
        self.connector.assert_not_called()
        self.client.assert_not_called()
        self.preflight.assert_not_called()

    def test_salad(self):
        self.request.update(provider="salad", account="org/project")
        self.assert_complete()

    def test_vast(self):
        self.assert_complete()

    def assert_complete(self):
        digest = self.cli()["approval"]
        result = self.cli(digest)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(result["valid"], 2)
        self.assertEqual(result["active_workers"], 0)
        self.assertEqual(result["pending_storage_buckets"], 1)
        self.assertIsNone(self.case.active)
        self.assertEqual(self.replies, ["intent", "receipt"])
        self.assertIn("error", self.cli(digest, 2))
        self.assertEqual(len(self.case.created), 1)

    def test_lost_confirmation_consumes_scope(self):
        self.delivery.return_value = lambda *a: "wrong"
        digest = self.cli()["approval"]
        self.assertIn("error", self.cli(digest, 2))
        self.assertIn("error", self.cli(digest, 2))
        self.assertFalse(self.case.created)
        self.assertEqual(self.case.db.db.execute("SELECT reserved FROM workers").fetchone()[0], 0)
        self.request["recovery"]["scope"] = "c" * 32
        self.assertNotEqual(self.cli()["approval"], digest)

    def test_no_spend_on_unsafe_inputs(self):
        for key, value in [("expires", "2026-12-17T00:21:00Z"), ("ceiling_usd", 0.01),
                           ("provider", "unknown"), ("unexpected", True)]:
            with patch.dict(self.request, {key: value}):
                self.assertIn("error", self.cli(code=2))
        self.request["terms"]["bounded_extras"] = False
        self.assertIn("error", self.cli(code=2))
        self.connector.assert_not_called()
        self.client.assert_not_called()

    def interrupt_second_frame(self):
        from blender_channel import Channel

        render = Channel.render

        def interrupt(channel, lease, waiting, **kwargs):
            if lease.frame == 2001:
                raise TimeoutError("private")
            return render(channel, lease, waiting, **kwargs)

        with patch.object(Channel, "render", interrupt):
            self.cli(self.cli()["approval"], 2)

    def test_last_timeout_persists_failure_without_another_start(self):
        self.case.args["execution"]["max_retries"] = 0
        job = market.RenderJob.resolve(**self.case.args, frames=[1, 2001])
        self.job.write_text(job.json_text)
        self.journal = self.case.root / "timeout.sqlite"
        self.interrupt_second_frame()
        with closing(market.Journal(self.journal, readonly=True)) as db:
            key = job.to_dict()["id"]
            state = db.status(key)
            self.assertEqual(state["state"], "FAILED")
            self.assertEqual(state["counts"], {"COMPLETED": 1, "FAILED": 1})
            self.assertTrue(db.outstanding_buckets(key))
            worker, = db.db.execute("SELECT state, reserved FROM workers")
            self.assertEqual(worker["state"], "CLOSED")
            self.assertGreater(worker["reserved"], 0)
        self.assertEqual(self.case.storage.frames, [1])
        self.assertEqual(len(self.case.created), 1)

    def test_fresh_approval_resumes_after_partial_delivery(self):
        self.interrupt_second_frame()
        self.assertIsNone(self.case.active)
        self.assertEqual(self.case.storage.frames, [1])
        self.assertEqual(self.case.db.status(self.case.key)["counts"], {"COMPLETED": 1, "RETRY_PENDING": 1})
        self.request["recovery"]["scope"] = "c" * 32
        plan = self.cli()
        self.assertGreater(plan["pending_sweeps"], 0)
        self.assertGreater(plan["committed_usd"], 0)
        result = self.cli(plan["approval"])
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(self.case.storage.frames, [1, 2001])
        self.assertEqual(len(self.case.created), 2)

    def test_changed_profile_and_failed_preflight(self):
        digest = self.cli()["approval"]
        Path(self.request["recovery"]["profile"]).write_text("changed")
        self.cli(digest, 2)
        self.preflight.assert_not_called()
        self.preflight.return_value = {"ok": False}
        self.cli(self.cli()["approval"], 2)
        self.connector.assert_not_called()
        self.client.assert_not_called()

    def test_new_journal_only_on_approved_start(self):
        folder = self.case.root / "controller"
        folder.mkdir(mode=0o700)
        self.journal = folder / "render.sqlite"
        preview = self.cli()
        self.assertFalse(self.journal.exists())
        self.assertEqual(self.cli(preview["approval"])["state"], "COMPLETED")
        self.assertTrue(self.journal.is_file())
        self.assertTrue(any((folder / "blobs").iterdir()))

    def test_uncertain_previous_submission_blocks_preview(self):
        self.case.db.db.execute(
            "INSERT INTO workers(id,job,state,provider,reserved) VALUES(?,?,'CLOSED','vast',1)",
            ("studio-" + "0" * 16, self.case.key),
        )
        self.assertIn("error", self.cli(code=2))
        self.connector.assert_not_called()
        self.client.assert_not_called()

    def test_changed_storage_or_excessive_rate(self):
        self.client.return_value[1]["account_id"] = "b" * 32
        digest = self.cli()["approval"]
        self.cli(digest, 2)
        self.assertFalse(self.case.storage.items)
        self.case.rate = 100
        self.client.reset_mock()
        self.cli(digest, 2)
        self.client.assert_not_called()
        self.assertFalse(self.case.created)

    def test_wrong_account_or_occupied(self):
        self.request["account"] += 1
        self.cli(self.cli()["approval"], 2)
        self.request["account"] -= 1
        self.case.vast.audit_inventory.return_value = [{"name": "private"}]
        self.cli(self.cli()["approval"], 2)
        self.client.assert_not_called()
        self.assertFalse(self.case.created)

    def record_prior(self, amount):
        self.case.db.db.execute(
            "INSERT INTO workers(id,job,state,provider,reserved,handle) VALUES(?,?,'CLOSED','vast',?,'42')",
            ("studio-" + "0" * 16, self.case.key, amount),
        )

    def test_ineligible_job_and_prior_exposure(self):
        self.record_prior(1900000)
        self.request["ceiling_usd"] = 8
        self.assertEqual(self.cli(code=2)["error"], "Insufficient budget")
        self.request["ceiling_usd"] = 0.19
        self.case.db.db.execute("UPDATE workers SET reserved=50000")
        self.assertEqual(self.cli(code=2)["error"], "Insufficient budget")
        self.case.db.cancel(self.case.key)
        self.assertEqual(self.cli(code=2)["error"], "Wrong or terminal job")
        self.connector.assert_not_called()

    def test_private_files(self):
        self.file.chmod(0o644)
        self.cli(code=2)
        self.file.chmod(0o600)
        profile = Path(self.request["recovery"]["profile"])
        profile.chmod(0o644)
        self.cli(code=2)
        profile.chmod(0o600)
        for path in (profile, self.file):
            actual = path.with_suffix(".real")
            path.rename(actual)
            path.symlink_to(actual)
            self.cli(code=2)
            path.unlink()
            actual.rename(path)
        self.connector.assert_not_called()

    def test_changed_ledger_before_claim(self):
        digest = self.cli()["approval"]

        def update(*args, **kwargs):
            self.record_prior(1)
            return {"ok": True}

        self.preflight.side_effect = update
        self.assertEqual(self.cli(digest, 2)["error"], "Changed plan")
        self.assertFalse(self.case.db.db.execute("SELECT 1 FROM market_starts").fetchone())
        self.assertFalse(self.case.created)
        self.assertFalse(self.case.storage.items)
