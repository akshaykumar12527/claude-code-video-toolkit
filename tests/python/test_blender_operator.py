"""Offline marketplace operator controls."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_blender_job import fixture, RenderJob
from test_blender_plan import quote
import blender_render
from blender_operator import rehearse


class OperatorTests(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.data["execution"].update(providers=["salad", "vast"], sensitivity="public",
                                      regions=["ANY"], max_retries=1)
        self.job = RenderJob.resolve(**self.data, frames=[1, 2, 2001, 2002])
        self.offer = quote(provider="vast", backend="CUDA", region="ANY", bounded_extras=True)
        self.params = dict(job=self.job, offer=self.offer, ceiling=1.0, expires=self.offer["expires"],
                           scenario="recover", clock=lambda: 1797466800)
        sockets = patch("socket.socket", side_effect=AssertionError)
        sockets.start()
        self.addCleanup(sockets.stop)

    def simulate(self, **changes):
        args = {**self.params, **changes}
        preview = rehearse(**args, approval_digest=None)
        return rehearse(**args, approval_digest=preview["request_sha256"])

    def test_restart_both_markets(self):
        for provider in ("salad", "vast"):
            result = self.simulate(offer=dict(self.offer, provider=provider))
            self.assertEqual(result["state"], "COMPLETED")
            self.assertEqual(result["active_workers"], 0)
            self.assertEqual(result["simulated_holds_usd"], 0.356668)
            steps = result["progress"]
            self.assertEqual([s["action"] for s in steps],
                             ["submit", "lost", "cleanup", "resume", "first_batch", "cleanup"])
            self.assertTrue(all(steps[i]["intent_acknowledged"] and steps[i]["receipt_acknowledged"]
                                for i in (0, 3)))
            self.assertEqual(steps[3]["counts"], {"COMPLETED": 1, "RETRY_PENDING": 1, "PENDING": 2})
            self.assertEqual(steps[-1]["retries"], 1)
            self.assertEqual(steps[-1]["outstanding"], 0)

    def test_preview_skips_reader_and_timeout_blocks_launch(self):
        import subprocess

        with (patch("blender_operator.subprocess.run", side_effect=subprocess.TimeoutExpired("reader", 10)) as run,
              patch("blender_operator.Budget.record", side_effect=AssertionError)):
            preview = rehearse(**self.params, approval_digest=None)
            run.assert_not_called()
            with self.assertRaisesRegex(ValueError, "reader unavailable"):
                rehearse(**self.params, approval_digest=preview["request_sha256"])
            self.assertEqual(run.call_count, 1)
            self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

    def test_replacement_refuses_replayed_acknowledgement(self):
        import subprocess

        actual = subprocess.run
        replies = []

        def replay(*args, **kwargs):
            replies.append(actual(*args, **kwargs))
            return replies[0] if len(replies) == 3 else replies[-1]

        with patch("blender_operator.subprocess.run", side_effect=replay):
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                self.simulate()
        self.assertEqual(len(replies), 3)
        self.assertNotEqual(replies[0].stdout, replies[2].stdout)

    def test_missing_receipt_ack_blocks_render(self):
        import subprocess

        actual = subprocess.run

        def lose_reply(*args, **kwargs):
            if (Path(kwargs["cwd"]) / "receipt.json").exists():
                raise subprocess.TimeoutExpired("reader", 10)
            return actual(*args, **kwargs)

        with (patch("blender_operator.subprocess.run", side_effect=lose_reply),
              patch("blender_operator._simulate", side_effect=AssertionError)):
            with self.assertRaisesRegex(ValueError, "during receipt"):
                self.simulate()

    def test_changed_intent_blocks_submission(self):
        from contextlib import closing
        import sqlite3
        import subprocess

        actual = subprocess.run

        def changed(*args, **kwargs):
            reply = actual(*args, **kwargs)
            with closing(sqlite3.connect(Path(kwargs["cwd"]).parent / "simulation.sqlite")) as db, db:
                db.execute("UPDATE workers SET reserved=reserved+1")
            return reply

        with (patch("blender_operator.subprocess.run", side_effect=changed),
              patch("blender_operator.Budget.record", side_effect=AssertionError)):
            with self.assertRaisesRegex(ValueError, "Reservation changed"):
                self.simulate()

    def test_cancel_with_live_lease(self):
        result = self.simulate(scenario="cancel")
        self.assertEqual(result["active_workers"], 0)
        self.assertEqual(result["progress"][-1]["counts"], {"COMPLETED": 1, "CANCELLED": 3})
        self.assertEqual(result["state"], "CANCELLED")

    def test_failure_and_replacement_limits(self):
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.simulate(ceiling=0.25)
        self.data["execution"]["max_retries"] = 0
        result = self.simulate(job=RenderJob.resolve(**self.data, frames=[1]))
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(result["active_workers"], 0)

    def test_invalid_inputs(self):
        self.data["execution"]["sensitivity"] = "private"
        self.data["execution"]["regions"] = ["EU"]
        for change in (
            dict(job=RenderJob.resolve(**self.data, frames=[1])),
            dict(offer=dict(self.offer, provider="runpod")),
            dict(offer=dict(self.offer, bounded_extras=False)),
            dict(offer=dict(self.offer, capacity=0)),
            dict(offer=dict(self.offer, region="EU")),
            dict(offer=dict(self.offer, expires=self.offer["retrieved"])),
            dict(expires=self.offer["retrieved"]), dict(ceiling=float("nan")),
        ):
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                self.simulate(**change)

    def test_approval_scope(self):
        digest = rehearse(**self.params, approval_digest=None)["request_sha256"]
        for change in (
            dict(job=RenderJob.resolve(**self.data, frames=[1])),
            dict(offer=dict(self.offer, provider="salad")), dict(offer=dict(self.offer, fixed_usd=0.02)),
            dict(scenario="cancel"), dict(ceiling=2), dict(expires="2026-12-17T00:50:00Z"),
        ):
            with self.assertRaisesRegex(ValueError, "does not match"):
                rehearse(**{**self.params, **change}, approval_digest=digest)

    def cli(self, job, scenario, ceiling, digest=None, code=0):
        with tempfile.TemporaryDirectory() as folder:
            path, offer = Path(folder) / "job", Path(folder) / "offer"
            path.write_text(job.json_text)
            offer.write_text(json.dumps(self.offer))
            args = ["blender_render.py", "batch", "rehearse", str(path), "--offer", str(offer),
                    "--ceiling-usd", str(ceiling), "--expires", self.offer["expires"], "--scenario", scenario]
            if digest is not None:
                args.extend(["--approve-simulation", digest])
            with (patch("sys.argv", args), patch("builtins.print") as output,
                  patch("blender_operator.rehearse", side_effect=lambda *a: rehearse(*a, clock=self.params["clock"])),
                  self.assertRaises(SystemExit) as exit):
                blender_render.main()
            self.assertEqual(exit.exception.code, code)
            self.assertEqual(set(Path(folder).iterdir()), {path, offer})
            return json.loads(output.call_args.args[0])

    def test_cli_preview_and_complete(self):
        for scenario, state in (("complete", "COMPLETED"), ("cancel", "CANCELLED")):
            preview = self.cli(self.job, scenario, 1)
            self.assertTrue(preview["preview"])
            result = self.cli(self.job, scenario, 1, preview["request_sha256"])
            self.assertTrue(result["simulation"])
            self.assertFalse(result["preview"])
            self.assertEqual(result["state"], state)

    def test_cli_refusals(self):
        self.assertIn("error", self.cli(self.job, "complete", 1, "wrong", code=2))
        preview = self.cli(self.job, "recover", 0.25)
        refused = self.cli(self.job, "recover", 0.25, preview["request_sha256"], code=2)
        self.assertIn("Replacement refused", refused["error"])
        self.data["execution"]["max_retries"] = 0
        job = RenderJob.resolve(**self.data, frames=[1])
        preview = self.cli(job, "recover", 1)
        failed = self.cli(job, "recover", 1, preview["request_sha256"], code=2)
        self.assertEqual(failed["state"], "FAILED")
