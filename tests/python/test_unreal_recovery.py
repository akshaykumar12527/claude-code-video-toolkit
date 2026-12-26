"""Offline recovery, including a real subprocess exit during publication."""

from contextlib import closing
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import unreal_controller as controller
import unreal_benchmark as benchmark
import recovery
import shot_plan


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "simulation"
        example = controller.EXAMPLE
        self.plan = shot_plan.layout(
            benchmark.read(example / "shot-plan.json"),
            benchmark.manifest(example, {})["files"],
        )
        self.now = 100
        self.fleet = recovery.FakeFleet()

    def create(self, budget=1000, **kwargs):
        journal = recovery.Journal.create(
            self.directory,
            self.plan,
            budget=budget,
            hold=100,
            clock=lambda: self.now,
            **kwargs,
        )
        self.addCleanup(journal.close)
        return journal

    def cli(self, *args):
        return json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    str(ROOT / "tools/unreal_controller.py"),
                    "--project",
                    str(controller.EXAMPLE),
                    "simulate",
                    args[0],
                    str(self.directory),
                    *args[1:],
                ],
                env={},
                text=True,
            )
        )

    def test_controller_resume_and_no_external_calls(self):
        first = self.cli(
            "run", "--budget-micro-usd", "300", "--hold-micro-usd", "100", "--once"
        )
        self.assertEqual(first["pending"], ["detail"])
        self.assertEqual({a["worker"] for a in first["attempts"]}, {"left", "right"})
        self.assertEqual(first["render_id"], self.plan["render_id"])
        self.assertEqual(first["billed_micro_usd"], 200)
        with (
            patch.object(controller, "command", side_effect=AssertionError),
            patch("socket.socket", side_effect=AssertionError),
            patch("subprocess.Popen", side_effect=AssertionError),
        ):
            resumed = controller.execute(
                argparse.Namespace(
                    op="simulate", action="resume", directory=self.directory, once=False
                )
            )
        self.assertFalse(resumed["provisioning_enabled"])
        self.assertEqual(resumed["state"], "completed")
        self.assertEqual(len(resumed["attempts"]), 3)
        self.assertEqual(resumed["billed_micro_usd"], 300)
        self.assertEqual(resumed["reserved_micro_usd"], 0)
        self.assertEqual(self.cli("resume")["accepted"], resumed["accepted"])
        self.assertEqual(self.cli("status")["attempts"], resumed["attempts"])

    def test_exit_after_publish_before_commit(self):
        j = self.create()
        token = j.claim("left")
        j.close()
        # Exit in the acknowledgement call after atomic rename, inside the transaction.
        code = """
import os,sys
sys.path.insert(0,sys.argv[1])
from recovery import Journal
j=Journal(sys.argv[2],clock=lambda:101)
j._finish=lambda *args:os._exit(73)
j.finish(sys.argv[3],j.expected('wide'))
"""
        child = subprocess.run(
            [
                sys.executable,
                "-c",
                code,
                str(controller.LIB),
                str(self.directory),
                token,
            ],
            env={},
        )
        self.assertEqual(child.returncode, 73)
        path = j.output(token)
        stamp = path.stat().st_mtime_ns
        # Reopen after expiry. Accept the controller's durable publication first.
        status = self.cli("status")
        self.assertEqual(status["cleanup"], [token])
        self.assertIn("wide", status["accepted"])
        self.assertEqual(status["reserved_micro_usd"], 100)
        final = self.cli("resume")
        self.assertEqual(final["state"], "completed")
        self.assertEqual(len(final["attempts"]), 3)
        self.assertEqual(final["accepted"]["wide"], status["accepted"]["wide"])
        self.assertEqual(path.stat().st_mtime_ns, stamp)

    def test_fenced_claims_and_duplicates(self):
        j = self.create()
        left = j.claim("left")
        with closing(recovery.Journal(self.directory, clock=lambda: self.now)) as other:
            self.assertIsNone(other.claim("left"))
            right = other.claim("right")
            self.assertIsNone(j.claim("third"))
            self.assertEqual(len(j.status()["active"]), 2)
            self.assertTrue(other.finish(right, j.expected("next")))
            self.assertFalse(j.finish(right, b"conflict"))
            self.assertEqual(j.output(right).read_bytes(), j.expected("next"))
            self.now += 60
            self.assertFalse(j.finish(left, j.expected("wide")))
            self.assertEqual(other.status()["cleanup"], [left, right])
            self.fleet.stop_finished(other)
            new = other.claim("left")
            self.assertNotEqual(new, left)
            self.assertFalse(j.finish(left, j.expected("wide")))
            self.assertTrue(other.finish(new, j.expected("wide")))
            self.assertFalse(j.output(left).exists())
            self.assertEqual(j.status()["attempts"][-1]["generation"], 2)

    def test_corrupt_missing_and_valid_preserved(self):
        j = self.create()
        first = self.fleet.run(j)
        wide, nxt, detail = [j.output(r["token"]) for r in first["attempts"]]
        stamp = detail.stat().st_mtime_ns
        wide.write_bytes(b"X" * wide.stat().st_size)
        nxt.unlink()
        state = j.status()
        self.assertEqual(state["pending"], ["wide", "next"])
        self.assertEqual(state["accepted"], {"detail": first["accepted"]["detail"]})
        self.assertTrue(wide.with_suffix(".quarantine").is_file())
        final = self.fleet.run(j)
        self.assertEqual(final["accepted"], first["accepted"])
        self.assertEqual(len(final["attempts"]), 5)
        self.assertEqual(detail.stat().st_mtime_ns, stamp)
        self.assertEqual(final["billed_micro_usd"], 500)

    def test_gpu_failure_and_invalid_exhaust_retries(self):
        j = self.create(retries=1)
        for data in (None, j.expected("detail")):
            token = j.claim("left")
            self.assertFalse(j.finish(token, data))
            self.fleet.stop_finished(j)
        state = j.status()
        self.assertEqual(state["state"], "failed")
        self.assertEqual(state["exhausted"], ["wide"])
        self.assertEqual(
            [r["outcome"] for r in state["attempts"]], ["gpu_failure", "invalid"]
        )
        self.assertEqual(state["billed_micro_usd"], 200)
        self.assertIsNone(j.claim("left"))

    def test_cancellation_persists(self):
        j = self.create()
        left = j.claim("left")
        right = j.claim("right")
        j.finish(left, j.expected("wide"))
        # Cancel on the lease clock before a real-time CLI could expire it.
        j.cancel()
        state = j.status()
        self.assertEqual(
            [r["outcome"] for r in state["attempts"]], ["accepted", "cancelled"]
        )
        self.assertEqual(state["cleanup"], [left, right])
        self.assertEqual(state["reserved_micro_usd"], 200)
        self.assertFalse(j.finish(right, j.expected("next")))
        self.assertFalse(j.output(right).exists())
        result = self.cli("cancel")
        self.assertEqual(result["state"], "cancelled")
        self.assertFalse(result["cleanup"])
        self.assertFalse(j.finish(right, j.expected("next")))
        self.assertFalse(j.output(right).exists())
        self.assertEqual(self.cli("resume")["accepted"], result["accepted"])
        self.assertIsNone(j.claim("left"))
        self.assertEqual(j.status()["billed_micro_usd"], 200)

    def test_budget_and_failed_cleanup(self):
        j = self.create(budget=199)
        left = j.claim("left")
        self.assertIsNone(j.claim("right"))
        j.finish(left, None)
        self.assertFalse(j.cleanup(left, stopped=False, receipt=0))
        self.assertEqual(j.status()["state"], "cleanup_required")
        self.assertIsNone(j.claim("left"))
        self.assertTrue(j.cleanup(left, stopped=True))
        self.assertEqual(j.status()["state"], "receipt_pending")
        self.assertEqual(j.status()["reserved_micro_usd"], 100)
        self.assertTrue(j.cleanup(left, stopped=True, receipt=100))
        self.assertFalse(j.cleanup(left, stopped=True, receipt=0))
        self.assertEqual(j.status()["state"], "budget_refused")
        self.assertEqual(j.status()["remaining_micro_usd"], 99)
        self.assertIsNone(j.claim("left"))

    def test_failed_cleanup_blocks_even_when_funded(self):
        j = self.create()
        token = j.claim("left")
        j.finish(token, None)
        self.assertFalse(j.cleanup(token, stopped=False))
        self.assertIsNone(j.claim("right"))
        self.assertEqual(self.cli("status")["cleanup"], [token])
        self.assertTrue(j.cleanup(token, stopped=True, receipt=30))
        self.assertEqual(j.status()["remaining_micro_usd"], 970)
        self.assertEqual(self.fleet.run(j)["state"], "completed")

    def test_expired_after_partial_write(self):
        j = self.create()
        token = j.claim("left")
        partial = j.output(token).with_suffix(".partial")
        partial.write_bytes(b"partial")
        self.now += 61
        self.assertIn(token, j.status()["cleanup"])
        self.assertFalse(j.finish(token, j.expected("wide")))
        self.fleet.stop_finished(j)
        self.assertFalse(partial.exists())
        self.assertEqual(self.fleet.run(j)["state"], "completed")

    def test_run_has_no_start_or_transport(self):
        with (
            patch.object(controller, "command", side_effect=AssertionError),
            patch("socket.socket", side_effect=AssertionError),
            patch("subprocess.Popen", side_effect=AssertionError),
        ):
            result = controller.execute(
                argparse.Namespace(
                    op="simulate",
                    action="run",
                    directory=self.directory,
                    once=False,
                    project=controller.EXAMPLE,
                    recipe=controller.EXAMPLE / "shot-plan.json",
                    budget_micro_usd=200,
                    hold_micro_usd=100,
                )
            )
        self.assertEqual(result["state"], "budget_refused")
        self.assertEqual(result["projected_micro_usd"], 300)
        self.assertEqual(result["billed_micro_usd"], 200)
        self.assertEqual(len(result["attempts"]), 2)
        self.assertFalse(result["provisioning_enabled"])
