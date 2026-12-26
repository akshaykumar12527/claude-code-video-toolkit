"""Read-only inventory checks against private local fixtures and simulated provider pages."""

import argparse
import io
import json
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from blender_batch import add_parser, main
from blender_state import Journal
from test_blender_job import RenderJob, fixture


def response(payload, status=200):
    reply = Mock(status_code=status, links={})
    reply.json.return_value = payload
    return reply


def page(items, total, token=None):
    return {
        "success": True, "instances": items, "total_instances": total,
        "instances_found": len(items), "next_token": token,
    }


class ResourceAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "private.db"
        self.db = Journal(self.path)
        self.addCleanup(self.db.close)
        self.key = self.db.submit(RenderJob.resolve(**fixture(), frames=[1]))
        self.parser = argparse.ArgumentParser()
        add_parser(self.parser.add_subparsers())
        credentials = patch("blender_market.credentials", return_value=(["private-secret"], []))
        self.creds = credentials.start()
        self.addCleanup(credentials.stop)
        http = patch("requests.Session.request")
        self.http = http.start()
        self.addCleanup(http.stop)

    def worker(self, i, handle, state="CLOSED", provider="vast", *, overdue=False):
        name = f"studio-{i:016x}"
        self.db.db.execute(
            """INSERT INTO workers(id,job,provider,state,started,deadline,seen,handle,reserved)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (name, self.key, provider, state, 10, 20 if overdue else time.time() + 300, 11, handle, 100000),
        )
        return name

    def check(self, provider="vast", *, snapshot=None, ok=False):
        opts = ["--live"]
        if snapshot is not None:
            path = self.root / "private.json"
            path.write_text(json.dumps(snapshot))
            opts = ["--inventory", str(path)]
        args = self.parser.parse_args(["batch", "audit", "--journal", str(self.path), "--provider", provider, *opts])
        before = self.path.read_bytes()
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(args)
        result = json.loads(out.getvalue())
        self.assertEqual(code, 0 if ok else 2, result)
        self.assertIs(result["ok"], ok)
        self.assertEqual(before, self.path.read_bytes())
        for secret in ("studio-", "private", self.key, str(self.root), "987654321"):
            self.assertNotIn(secret, out.getvalue())
        for call in self.http.call_args_list:
            self.assertEqual(call.args[0], "GET")
            self.assertFalse(call.kwargs["allow_redirects"])
        return result

    def test_vast_pages_and_identity_conflicts(self):
        closed = self.worker(1, "987654321")
        active = self.worker(2, "2", "BUSY")
        self.worker(3, "3", "BUSY")
        overdue = self.worker(4, "4", "BUSY", overdue=True)
        self.worker(5, "5", "READY")
        ambiguous = self.worker(6, "6")
        self.worker(7, None)
        first = [{"id": 987654321, "label": closed}, {"id": 2, "label": active}, {"id": 3, "label": "private"}]
        second = [{"id": 4, "label": overdue}, {"id": 6, "label": ambiguous}, {"id": 7, "label": ambiguous},
                  {"id": 8, "label": None}, {"id": 9, "label": "studio-aaaaaaaaaaaaaaaa"}]
        self.http.side_effect = [response(page(first, 8, "private-token")), response(page(second, 8))]
        result = self.check()
        self.assertEqual(result["counts"], {
            "CLOSED_VISIBLE": 1, "ACTIVE": 1, "MISMATCH": 1, "DUE": 1, "MISSING": 1,
            "AMBIGUOUS": 1, "UNCONFIRMED": 1,
        })
        self.assertEqual((result["untracked"], result["untracked_studio"]), (2, 1))
        self.assertEqual(self.http.call_args_list[1].kwargs["params"]["after_token"], "private-token")

    def test_incomplete_or_inconsistent_never_reports_absence(self):
        self.worker(1, "1")
        item = {"id": 9, "label": "private"}
        for replies in (
            [response(page([], 0), 206)],
            [response(page([], 1))],
            [response(page([item], 2, "a")), requests.Timeout("private")],
            [response(page([item], 2, "a")), response(page([item], 2, "a"))],
            [response(page([item, item], 2))],
            [response(page([item], 2, "a")), response(page([], 1))],
            [response({"instances": []})],
            [response(page([{"id": True, "label": None}], 1))],
        ):
            with self.subTest(pages=len(replies)):
                self.http.side_effect = replies
                result = self.check()
                self.assertIn("error", result)
                self.assertNotIn("visible", result)

    def test_salad_only_expected_project_collection(self):
        self.creds.return_value = (["private-key", "private-org", "private-project"], [])
        name = self.worker(1, "private-receipt", provider="salad")
        self.http.return_value = response({"items": [{"name": name, "id": "private-receipt"}]})
        self.assertEqual(self.check("salad")["counts"], {"CLOSED_VISIBLE": 1})
        self.assertTrue(self.http.call_args.args[1].endswith("/projects/private-project/containers"))
        self.http.return_value = response({"items": [], "next_token": "private-token"})
        self.assertIn("error", self.check("salad"))
        self.http.return_value = response({"items": []})
        self.assertEqual(self.check("salad", ok=True)["visible"], 0)

    def test_offline_snapshot_and_stale_refusal(self):
        self.worker(1, "1")
        snapshot = {
            "provider": "vast", "resources": [], "total": 0, "complete": True, "captured": "2025-01-01T00:00:00Z",
        }
        self.assertEqual(self.check(snapshot=snapshot, ok=True)["source"], "snapshot")
        for change in ({"complete": False}, {"total": 1}, {"provider": "salad"}, {"captured": "1970-01-01T00:00:01Z"}):
            self.assertIn("error", self.check(snapshot={**snapshot, **change}))
        self.creds.assert_not_called()
        self.http.assert_not_called()

    def test_missing_credentials_and_mismatched_selection(self):
        self.worker(1, "1")
        self.assertIn("error", self.check("salad"))
        self.creds.assert_not_called()
        self.creds.return_value = ([""], ["VAST_API_KEY"])
        self.assertIn("error", self.check())
        self.http.assert_not_called()

    def test_closed_missing_receipt_holds_and_no_untracked_adoption(self):
        self.worker(1, None)
        self.http.return_value = response(page([], 0))
        self.assertEqual(self.check()["counts"], {"UNCONFIRMED": 1})
        self.db.db.execute("UPDATE workers SET reserved=0,billed=0")
        self.check(ok=True)
        self.http.return_value = response(page([{"id": 8, "label": "studio-aaaaaaaaaaaaaaaa"}], 1))
        self.assertEqual(self.check()["untracked_studio"], 1)

    def test_missing_journal_never_created(self):
        self.path = self.root / "missing.db"
        self.assertFalse(self.path.exists())
        args = self.parser.parse_args(["batch", "audit", "--journal", str(self.path), "--provider", "vast", "--live"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(args), 2)
        self.assertFalse(self.path.exists())
        self.http.assert_not_called()

    def statement(self, charges, *, ok=False, **changes):
        path = self.root / "private-bill.json"
        path.write_text(json.dumps({
            "provider": "vast", "captured": "2025-01-01T00:00:00Z", "currency": "USD",
            "charges": charges, **changes,
        }))
        args = self.parser.parse_args(["batch", "billing", "--provider", "vast",
                                      "--journal", str(self.path), "--statement", str(path)])
        before = self.path.read_bytes()
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(args)
        result = json.loads(out.getvalue())
        self.assertEqual(code, 0 if ok else 2, result)
        self.assertIs(result["ok"], ok)
        self.assertEqual(self.path.read_bytes(), before)
        self.creds.assert_not_called()
        self.http.assert_not_called()
        for value in ("studio-", "987654321", "private", str(self.root)):
            self.assertNotIn(value, out.getvalue())
        return result

    def test_partial_delayed_and_final_statement(self):
        name = self.worker(1, "987654321")
        self.db.db.execute("UPDATE workers SET ended=12,billed=30000")
        item = {"id": "987654321", "name": name, "amount_usd": "0.030", "final": False}
        self.assertEqual(self.statement([])["findings"][0]["status"], "MISSING")
        self.assertEqual(self.statement([item])["findings"][0]["status"], "PARTIAL")
        item.update(amount_usd="0.051234", final=True)
        for _ in range(2):
            result = self.statement([item], ok=True)
            self.assertEqual(result["final_matches"], 1)
            self.assertEqual(result["matched_statement_usd"], 0.051234)
            self.assertEqual(result["committed_usd"], 0.1)
        self.assertIn("error", self.statement([item, item]))
        for amount in ("-1", "NaN", "1.0000001", 0.1, True):
            self.assertIn("error", self.statement([{**item, "amount_usd": amount}]))
        for changes in ({"currency": "EUR"}, {"provider": "salad"}, {"captured": "invalid"}):
            self.assertIn("error", self.statement([item], **changes))

    def test_statement_identity_and_outstanding_commitments(self):
        name = self.worker(1, "987654321")
        self.worker(2, None)
        self.db.db.execute("UPDATE workers SET ended=12,billed=30000")
        item = {"id": "987654321", "name": name, "amount_usd": "0.11", "final": True}
        result = self.statement([item])
        self.assertEqual(result["over_hold_usd"], 0.01)
        self.assertEqual(result["committed_usd"], 0.2)
        self.assertEqual([x["status"] for x in result["findings"]], ["OVER_HOLD", "UNCONFIRMED"])
        result = self.statement([{**item, "name": "studio-aaaaaaaaaaaaaaaa"}])
        self.assertEqual(result["unmatched_charges"], 1)
        self.assertEqual(result["matched_statement_usd"], 0)
        self.assertEqual(result["findings"][0]["status"], "MISMATCH")
        self.assertEqual(self.statement([{**item, "amount_usd": "0.01"}])["findings"][0]["status"], "CONFLICT")
        result = self.statement([item], captured="1970-01-01T00:00:11Z")
        self.assertEqual(result["findings"][0]["status"], "STALE")

    def test_snapshot_with_cursor_or_invalid_id_is_incomplete(self):
        self.worker(1, "1")
        snapshot = {
            "provider": "vast", "resources": [], "total": 0, "complete": True, "captured": "2025-01-01T00:00:00Z",
        }
        self.assertIn("error", self.check(snapshot={**snapshot, "next_token": "private"}))
        self.assertIn("error", self.check(snapshot={
            **snapshot, "resources": [{"id": "0", "name": None}], "total": 1,
        }))

    def test_duplicate_handle_and_open_worker_block_final_match(self):
        name = self.worker(1, "987654321", "BUSY")
        item = {"id": "987654321", "name": name, "amount_usd": "0.02", "final": True}
        self.assertEqual(self.statement([item])["findings"][0]["status"], "OPEN")
        self.worker(2, "987654321")
        result = self.statement([item])
        self.assertEqual(result["unmatched_charges"], 1)
        self.assertEqual(result["matched_statement_usd"], 0)
        self.assertEqual([x["status"] for x in result["findings"]], ["AMBIGUOUS", "AMBIGUOUS"])

    def test_no_workers_and_changes_during_scan(self):
        self.assertIn("error", self.check())
        self.http.assert_not_called()
        self.worker(1, "1")

        def change(*args, **kwargs):
            self.db.db.execute("UPDATE workers SET ended=?", (time.time() + 1,))
            return response(page([], 0))

        self.http.side_effect = change
        args = self.parser.parse_args(["batch", "audit", "--journal", str(self.path), "--provider", "vast", "--live"])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(args), 2)
        self.assertNotIn("visible", json.loads(out.getvalue()))

    def test_link_and_page_limit_refuse_partial_results(self):
        self.worker(1, "1")
        linked = response(page([], 0))
        linked.links = {"next": {"url": "private"}}
        self.http.return_value = linked
        self.assertIn("error", self.check())
        self.http.reset_mock()
        self.http.side_effect = [
            response(page([{"id": i, "label": None}], 51, str(i))) for i in range(1, 51)
        ]
        self.assertIn("error", self.check())
        self.assertEqual(self.http.call_count, 50)

    def test_final_comparison_does_not_override_settled_price(self):
        name = self.worker(1, "987654321")
        self.db.db.execute("UPDATE workers SET ended=12,billed=30000")
        self.db.db.execute("INSERT INTO worker_prices(worker,settled) VALUES(?,30000)", (name,))
        item = {"id": "987654321", "name": name, "amount_usd": "0.04", "final": True}
        self.assertEqual(self.statement([item])["findings"][0]["status"], "CONFLICT")


class RecoveryDrillTests(unittest.TestCase):
    def setUp(self):
        from datetime import datetime, timezone
        from blender_batch import recovery_snapshot

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.copy = self.root / "backup.sqlite"
        self.now = time.time() - 10
        self.utc = lambda delta: datetime.fromtimestamp(self.now + delta, timezone.utc).isoformat().replace("+00:00", "Z")
        source = self.root / "source.db"
        db = Journal(source, clock=lambda: self.now - 20)
        try:
            job = db.submit(RenderJob.resolve(**fixture(), frames=[1]))
            self.name = "studio-1234567890abcdef"
            db.db.execute(
                """INSERT INTO workers(id,job,provider,state,started,deadline,seen,handle,reserved,billed)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (self.name, job, "vast", "BUSY", self.now - 20, self.now + 1, self.now - 5, "123456", 200000, 1000),
            )
            report = recovery_snapshot(source, self.copy)
        finally:
            db.close()
        source.rename(self.root / "unavailable")
        self.fence = dict(provider="vast", sha256=report["sha256"], snapshot_at=self.utc(0),
                          fenced_at=self.utc(2), restart_disabled=True, account_verified=True)
        self.inventory = dict(provider="vast", complete=True, captured=self.utc(3), total=1,
                              resources=[dict(id="123456", name=self.name)])

    def run_drill(self, outcome="success", *, ok=False, later=None):
        parser = argparse.ArgumentParser()
        add_parser(parser.add_subparsers())
        fence = self.root / "fence"
        inventory = self.root / "inventory"
        fence.write_text(json.dumps(self.fence))
        inventory.write_text(json.dumps(self.inventory))
        extra = []
        if later is not None:
            follow_up = self.root / "follow-up"
            follow_up.write_text(json.dumps(later))
            extra = ["--follow-up", str(follow_up)]
        args = parser.parse_args(["batch", "recovery-drill", "--provider", self.fence["provider"],
                                  "--snapshot", str(self.copy), "--inventory", str(inventory),
                                  "--fence", str(fence), "--deletion", outcome, *extra])
        before = self.copy.read_bytes()
        out = io.StringIO()
        with (redirect_stdout(out), patch("socket.socket", side_effect=AssertionError),
              patch("blender_market.credentials", side_effect=AssertionError)):
            code = main(args)
        result = json.loads(out.getvalue())
        self.assertEqual(code, 0 if ok else 2, result)
        self.assertIs(result["ok"], ok)
        self.assertEqual(before, self.copy.read_bytes())
        for secret in (self.name, "123456", str(self.root), self.fence["sha256"]):
            self.assertNotIn(secret, out.getvalue())
        return result

    def test_isolated_both_providers(self):
        from blender_session import digest

        for provider in ("vast", "salad"):
            with closing(sqlite3.connect(self.copy)) as db, db:
                db.execute("UPDATE workers SET provider=?", (provider,))
            self.inventory["provider"] = self.fence["provider"] = provider
            self.fence["sha256"] = digest(self.copy)
            result = self.run_drill(ok=True)
            self.assertEqual(result["before"]["counts"], {"DUE": 1})
            self.assertEqual(result["attempted"], 1)
            self.assertTrue(result["after"]["ok"])
            self.assertEqual(result["retained_micro_usd"], 200000)

    def test_failed_or_uncertain_deletion(self):
        for outcome, error in (("failed", "Deletion failed"), ("unknown", "Absence unconfirmed")):
            result = self.run_drill(outcome)
            self.assertEqual(result["error"], error)
            self.assertEqual(result["after"]["counts"], {"DUE": 1})
            self.assertEqual(result["retained_micro_usd"], 200000)

    def test_fence_and_freshness(self):
        for change in (dict(restart_disabled=False), dict(account_verified=1), dict(sha256="a"*64),
                       dict(fenced_at=self.utc(5)), dict(snapshot_at=self.utc(-600))):
            with patch.dict(self.fence, change):
                self.assertEqual(self.run_drill()["attempted"], 0)
        with patch("blender_recovery.time.time", return_value=self.now + 301):
            result = self.run_drill()
            self.assertNotIn("before", result)
            self.assertEqual(result["attempted"], 0)
        del self.fence["fenced_at"]
        self.assertEqual(self.run_drill()["attempted"], 0)

    def test_inventory_conflicts(self):
        for change in (dict(complete=False), dict(captured=self.utc(-1)), dict(total=0, resources=[]),
                       dict(resources=[dict(id="2", name=self.name)]),
                       dict(total=2, resources=self.inventory["resources"] + [dict(id="2", name=self.name)]),
                       dict(total=2, resources=self.inventory["resources"] + [dict(id="3", name="other")])):
            with patch.dict(self.inventory, change):
                result = self.run_drill()
                self.assertEqual(result["attempted"], 0)
                if "resources" in change:
                    self.assertIn("ownership", result["error"])
                else:
                    self.assertNotIn("before", result)

    def test_active_worker_and_missing_receipt(self):
        from blender_session import digest

        for sql, status in (("UPDATE workers SET deadline=deadline+600", "ACTIVE"),
                            ("UPDATE workers SET handle=NULL", "UNCONFIRMED")):
            with closing(sqlite3.connect(self.copy)) as db, db:
                db.execute(sql)
            self.fence["sha256"] = digest(self.copy)
            result = self.run_drill()
            self.assertEqual(result["before"]["counts"], {status: 1})
            self.assertEqual(result["attempted"], 0)

    def test_previous_deletion_and_sidecar(self):
        from blender_session import digest

        with closing(sqlite3.connect(self.copy)) as db, db:
            db.execute("INSERT INTO market_deletions VALUES(?,?)", (self.name, "123456"))
        self.fence["sha256"] = digest(self.copy)
        result = self.run_drill()
        self.assertEqual(result["attempted"], 0)
        self.assertIn("previous deletion", result["error"])
        Path(str(self.copy) + "-wal").touch()
        self.assertNotIn("before", self.run_drill())

    def later(self, *resources):
        return dict(self.inventory, resources=list(resources), total=len(resources), captured=self.utc(5))

    def edit_copy(self, sql):
        from blender_session import digest

        with closing(sqlite3.connect(self.copy)) as db, db:
            db.execute(sql)
        self.fence["sha256"] = digest(self.copy)

    def test_return_after_cleanup_and_changed_identities(self):
        for provider in ("vast", "salad"):
            self.inventory["provider"] = self.fence["provider"] = provider
            if provider == "salad":
                self.edit_copy("UPDATE workers SET provider='salad'")
            for item, status, changed in (
                (self.inventory["resources"][0], "CLOSED_VISIBLE", 0),
                (dict(id="2", name=self.name), "MISMATCH", 1),
                (dict(id="123456", name="renamed"), "MISMATCH", 1),
            ):
                result = self.run_drill(later=self.later(item))
                self.assertEqual(result["attempted"], 1)
                self.assertTrue(result["after"]["ok"])
                self.assertEqual(result["follow_up"]["counts"], {status: 1})
                self.assertEqual(result["changes"]["changed_identity"], changed)
                self.assertEqual(result["retained_micro_usd"], 200000)

    def test_missing_then_late_without_adoption(self):
        later = self.later(self.inventory["resources"][0], dict(id="2", name="studio-0000000000000002"))
        self.inventory.update(total=0, resources=[])
        result = self.run_drill(later=later)
        self.assertEqual(result["attempted"], 0)
        self.assertEqual(result["before"]["counts"], {"MISSING": 1})
        self.assertEqual(result["changes"]["late"], 2)
        self.assertEqual(result["follow_up"]["counts"], {"DUE": 1})
        self.assertEqual(result["follow_up"]["untracked_studio"], 1)

    def test_follow_up_must_be_complete_and_later(self):
        for change in (dict(complete=False), dict(total=1), dict(provider="salad"),
                       dict(captured=self.utc(3)), dict(captured=self.utc(2)),
                       dict(resources=[dict(id="bad", name=self.name)], total=1)):
            result = self.run_drill(later=dict(self.later(), **change))
            self.assertEqual(result["before"]["counts"], {"DUE": 1})
            self.assertEqual(result["attempted"], 0)
            self.assertNotIn("after", result)

    def test_multi_worker_partial_failure_and_mixed_providers(self):
        self.edit_copy("""INSERT INTO workers(id,job,provider,state,started,deadline,seen,handle,reserved)
                          SELECT 'studio-0000000000000002',job,provider,state,started,deadline,seen,'2',300000
                          FROM workers""")
        self.inventory["resources"].append(dict(id="2", name="studio-0000000000000002"))
        self.inventory["total"] = 2
        for outcome in ("failed", "unknown"):
            result = self.run_drill(outcome, later=self.later())
            self.assertEqual(result["attempted"], 1)
            self.assertEqual(result["after"]["counts"], {"DUE": 2})
            self.assertEqual(result["retained_micro_usd"], 500000)
        self.assertEqual(self.run_drill(later=self.later(), ok=True)["attempted"], 2)
        self.edit_copy("UPDATE workers SET provider='salad' WHERE handle='2'")
        self.assertEqual(self.run_drill(later=self.later())["attempted"], 0)

    def test_clean_and_mixed_closed_rows(self):
        self.edit_copy("UPDATE workers SET state='CLOSED'")
        self.inventory.update(total=0, resources=[])
        self.assertEqual(self.run_drill(later=self.later(), ok=True)["attempted"], 0)
        result = self.run_drill(later=self.later(dict(id="3", name=None)))
        self.assertEqual(result["follow_up"]["untracked"], 1)
        self.edit_copy("""INSERT INTO workers(id,job,provider,state,started,deadline,seen,handle,reserved)
                          SELECT 'studio-0000000000000002',job,provider,'BUSY',started,deadline,seen,'2',300000
                          FROM workers""")
        self.inventory.update(total=1, resources=[dict(id="2", name="studio-0000000000000002")])
        self.assertEqual(self.run_drill(later=self.later(), ok=True)["attempted"], 1)

    def test_loss_before_receipt_commit(self):
        from blender_batch import recovery_snapshot

        for provider in ("salad", "vast"):
            for marked in (False, True):
                with self.subTest(provider=provider, marked=marked):
                    self.fence["provider"] = self.inventory["provider"] = provider
                    self.inventory.update(resources=[], total=0)
                    self.copy = self.root / f"{provider}-{marked}.sqlite"
                    with tempfile.TemporaryDirectory() as source:
                        path = Path(source) / "controller.db"
                        with closing(Journal(path, clock=lambda: self.now - 20)) as db:
                            key = db.submit(RenderJob.resolve(**fixture(), frames=[1]))
                            db.db.execute(
                                """INSERT INTO workers(id,job,provider,state,started,deadline,seen,reserved)
                                VALUES(?,?,?,'INTENT',?,?,?,310000)""",
                                (self.name, key, provider, self.now - 20, self.now + 1, self.now - 5),
                            )
                            if marked:
                                db.db.execute("INSERT INTO market_submissions VALUES(?)", (self.name,))
                            db.db.execute("BEGIN IMMEDIATE")
                            if not marked:
                                db.db.execute("INSERT INTO market_submissions VALUES(?)", (self.name,))
                            db.db.execute("UPDATE workers SET handle='123456',state='PROVISIONING'")
                            report = recovery_snapshot(path, self.copy)
                    self.assertFalse(path.exists())
                    self.assertEqual(report["missing_receipts"], 1)
                    self.fence["sha256"] = report["sha256"]
                    later = self.later(dict(name=self.name, id="123456"))
                    with patch("blender_recovery.reconcile", side_effect=AssertionError):
                        result = self.run_drill(later=later)
                    gap = dict(worker_row=1, submission_marker=marked, name_matches=0,
                               retained_micro_usd=310000)
                    self.assertEqual(result["receipt_gaps"], [gap])
                    self.assertEqual(result["follow_up"]["receipt_gaps"], [dict(gap, name_matches=1)])
                    self.assertEqual(result["attempted"], 0)
                    self.assertEqual(result["retained_micro_usd"], 310000)
                    self.assertEqual(result["follow_up"]["counts"], {"UNCONFIRMED": 1})

    def test_missing_submission_table_cannot_imply_no_marker(self):
        self.edit_copy("DROP TABLE market_submissions")
        result = self.run_drill()
        self.assertNotIn("receipt_gaps", result)
        self.assertEqual(result["attempted"], 0)

    def test_receipt_gap_blocks_due_peer(self):
        self.edit_copy("""INSERT INTO workers(id,job,provider,state,started,deadline,seen,reserved)
                          SELECT 'studio-0000000000000002',job,provider,'INTENT',started,deadline,seen,50000
                          FROM workers""")
        with patch("blender_recovery.reconcile", side_effect=AssertionError):
            result = self.run_drill()
        self.assertEqual(result["before"]["counts"], {"DUE": 1, "UNCONFIRMED": 1})
        self.assertEqual(result["receipt_gaps"][0]["worker_row"], 2)
        self.assertEqual(result["retained_micro_usd"], 250000)
        self.assertEqual(result["attempted"], 0)

    def test_historical_gap_and_duplicate_labels(self):
        self.edit_copy("UPDATE workers SET state='CLOSED',handle=NULL")
        self.inventory["resources"].append(dict(id="2", name=self.name))
        self.inventory["total"] = 2
        result = self.run_drill(later=self.later())
        self.assertEqual(result["receipt_gaps"][0]["name_matches"], 2)
        self.assertEqual(result["follow_up"]["receipt_gaps"][0]["name_matches"], 0)
        self.assertEqual(result["attempted"], 0)
        self.assertEqual(result["retained_micro_usd"], 200000)

    def test_isolated_cli_handoff_from_live_wal(self):
        """Export while a controller has an uncommitted update, then lose the source."""
        import hashlib
        import os
        import shutil
        import subprocess

        cli = Path(__file__).resolve().parents[2] / "tools" / "blender_render.py"

        def run(folder, *args, code=0):
            env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT") if key in os.environ}
            env.update(HOME=str(folder), USERPROFILE=str(folder))
            proc = subprocess.run([sys.executable, cli, "batch", *args], cwd=folder, env=env,
                                  text=True, capture_output=True, timeout=60)
            self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
            return json.loads(proc.stdout)

        receiver = self.root / "isolated receiver"
        receiver.mkdir()
        with tempfile.TemporaryDirectory() as source:
            primary = Path(source)
            shutil.copyfile(self.copy, primary / "controller.db")
            with closing(sqlite3.connect(primary / "controller.db")) as db:
                self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
                db.execute("UPDATE workers SET reserved=310000")
                db.commit()
                db.execute("UPDATE workers SET state='CLOSED', reserved=0")
                report = run(primary, "snapshot", "--journal", "controller.db", "--out", "export.sqlite")
                self.assertEqual(report["open_workers"], 1)
                shutil.copyfile(primary / "export.sqlite", receiver / "copy.sqlite")
        self.assertFalse(primary.exists())
        copy = receiver / "copy.sqlite"
        self.assertEqual(hashlib.sha256(copy.read_bytes()).hexdigest(), report["sha256"])
        fence = dict(self.fence, sha256=report["sha256"])
        for name, data in (("fence", fence), ("initial", self.inventory), ("later", self.later())):
            (receiver / name).write_text(json.dumps(data))
        args = ("recovery-drill", "--provider", "vast", "--snapshot", "copy.sqlite",
                "--inventory", "initial", "--follow-up", "later", "--fence", "fence", "--deletion", "success")
        result = run(receiver, *args)
        self.assertTrue(result["ok"])
        self.assertEqual(result["attempted"], 1)
        self.assertEqual(result["retained_micro_usd"], 310000)
        self.assertEqual(hashlib.sha256(copy.read_bytes()).hexdigest(), report["sha256"])
        # A different valid SQLite file must fail before reconciliation.
        shutil.copyfile(self.copy, copy)
        refused = run(receiver, *args, code=2)
        self.assertEqual(refused["attempted"], 0)
        self.assertFalse(refused["ok"])


class CheckpointAuditTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.scope = "a" * 32
        self.name = "studio-" + "0" * 16
        self.parser = argparse.ArgumentParser()
        add_parser(self.parser.add_subparsers())
        self.receipt = self.root / "receipt.record"
        self.intent = self.root / "intent.record"
        self.write()

    def write(self, provider="vast", amount=100):
        from blender_checkpoint import _request, encode
        record = dict(format="marketplace-v1", worker=self.name, binding="b" * 64, provider=provider,
                      deadline_us=42, held_micro_usd=100)
        self.intent.write_bytes(_request(provider, self.scope, "intent", encode(record)))
        record.update(receipt="987654321", held_micro_usd=amount)
        self.receipt.write_bytes(_request(provider, self.scope, "receipt", encode(record)))

    def check(self, resources=None, provider="vast", scope=None):
        opts = ["--live"]
        if resources is not None:
            snapshot = self.root / "inventory"
            snapshot.write_text(json.dumps(dict(provider=provider, captured="2026-01-01T00:00:00Z",
                                                total=len(resources), complete=True, resources=resources)))
            opts = ["--inventory", str(snapshot)]
        args = self.parser.parse_args(["batch", "audit", "--checkpoint", str(self.root),
                                      "--provider", provider, "--scope", scope or self.scope, *opts])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(args), 2)
        result = json.loads(out.getvalue())
        self.assertFalse(result["ok"])
        self.assertTrue(result["review_required"])
        for sensitive in [self.name, "987654321", self.scope, str(self.root), "private"]:
            self.assertNotIn(sensitive, out.getvalue())
        return result

    @patch("blender_audit.connect")
    def test_offline_findings(self, connect):
        exact = dict(id="987654321", name=self.name)
        other = dict(id="1234", name=self.name)
        for resources, finding in (([], "NOT_VISIBLE"), ([exact], "MATCH"), ([other], "MISMATCH"),
                                   ([dict(exact, name=None)], "MISMATCH"), ([exact, other], "AMBIGUOUS")):
            result = self.check(resources)
            self.assertEqual(result["status"], finding)
            self.assertTrue(result["deadline_reached_at_capture"])
            self.assertEqual(result["held_micro_usd"], 100)
        self.assertIn("error", self.check([exact, exact]))
        self.receipt.unlink()
        self.assertEqual(self.check([exact])["status"], "UNCONFIRMED")
        self.assertEqual(self.check([])["status"], "UNCONFIRMED")
        connect.assert_not_called()

    @patch("blender_audit.connect")
    def test_invalid_before_http(self, connect):
        self.assertIn("error", self.check(scope="c" * 32))
        self.assertIn("error", self.check(provider="salad"))
        self.write(amount=101)
        self.assertIn("error", self.check())
        self.receipt.write_bytes(b"private")
        self.assertIn("error", self.check())
        self.receipt.unlink()
        self.receipt.symlink_to(self.root / "missing")
        self.assertIn("error", self.check())
        connect.assert_not_called()

    @patch("blender_audit.connect")
    def test_change_during_read(self, connect):
        def observe():
            self.receipt.unlink()
            return []
        connect.return_value.__enter__.return_value.audit_inventory.side_effect = observe
        self.assertIn("error", self.check())

    @patch("blender_market.credentials", return_value=(["private", "org", "project"], []))
    @patch("requests.Session.request")
    def test_salad_read_only(self, http, _credentials):
        self.write(provider="salad")
        http.return_value = response(dict(items=[dict(id="987654321", name=self.name)]))
        self.assertEqual(self.check(provider="salad")["status"], "MATCH")
        self.assertEqual(http.call_count, 1)
        self.assertEqual(http.call_args.args[0], "GET")
