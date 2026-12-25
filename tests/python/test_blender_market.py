"""Private in-memory object store and provider HTTP doubles. Never use a cloud account."""

import hashlib
import io
import json
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from blender_budget import Approval, Budget
from blender_channel import IMAGE, Channel
from blender_discovery import discover, live_plan, timing
from blender_market import CatalogError, Salad, Vast, reconcile, run_worker
from blender_session import digest
from blender_state import Journal
from blender_storage import PrivateStore
from test_blender_job import RenderJob, fixture


class MemoryStore:
    def __init__(self):
        self.items = {}
        self.links = {}
        self.images = {}
        self.pending = {}
        self.lock = threading.Lock()
        self.frames = []
        buf = io.BytesIO()
        Image.new("RGBA", (64, 32), "red").save(buf, format="PNG")
        self.png = buf.getvalue()

    def generate_presigned_url(self, action, Params, ExpiresIn):
        with self.lock:
            url = f"https://private.invalid/{len(self.links)}"
            self.links[url] = Params
        return url

    def put_object(self, Key, Body, **kwargs):
        self.items[Key] = Body if isinstance(Body, bytes) else Body.read()
        if not Key.endswith("/task"):
            return
        msg = json.loads(Body)
        if "request" in msg:
            n = msg["request"]["frame"]
            self.frames.append(n)
            image = self.images.get(n, self.png)
            self.pending[msg["token"]] = image
            reply = {
                "frame": n,
                "size": len(image),
                "sha": hashlib.sha256(image).hexdigest(),
            }
            self.items[self.links[msg["reply"]]["Key"]] = json.dumps(reply).encode().ljust(512)
        elif "output" in msg:
            self.items[self.links[msg["output"]]["Key"]] = self.pending.pop(msg["token"])

    def get_object(self, Key, **kwargs):
        if Key not in self.items:
            error = OSError()
            error.response = {"Error": {"Code": "404"}}
            raise error
        return {"Body": io.BytesIO(self.items[Key])}

    head_object = get_object

    def delete_object(self, Key, **kwargs):
        self.items.pop(Key, None)


class MarketplaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        args = fixture()
        args["settings"]["depth"] = 8
        args["checks"]["resolution"] = [64, 32]
        args["execution"].update(
            providers=["vast", "salad"],
            regions=["ANY"],
            sensitivity="public",
            ram_gib=16,
            max_workers=1,
            max_retries=1,
            gpu="4090",
            backends=["CUDA"],
        )
        self.args = args
        args["inputs"]["image_sha256"] = IMAGE.split(":")[-1]
        for name in args["inputs"]["files"]:
            p = self.root / name
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b"fixture")
            args["inputs"]["files"][name] = digest(p)
        self.job = RenderJob.resolve(**args, frames=[1, 2001])
        self.now = datetime(2026, 12, 17, 0, 20, tzinfo=timezone.utc)
        self.db = Journal(self.root / "state", lambda: self.now.timestamp())
        self.addCleanup(self.db.close)
        self.key = self.db.submit(self.job)
        self.budget = Budget(self.db)
        self.storage = MemoryStore()
        self.channel = Channel(
            self.job,
            self.root,
            self.root,
            PrivateStore(self.storage, "private", self.job, journal=self.db, clock=self.db.clock),
        )
        self.session = Mock()
        self.session.request.side_effect = self.api
        self.vast = Vast(self.session, ["private-key"])
        self.salad = Salad(self.session, ["private-key", "org", "project"])
        self.active = None
        self.fail_delete = self.fail_create = False
        self.rate = 0.42
        self.created = []

    def api(self, method, url, **kwargs):
        self.assertFalse(kwargs["allow_redirects"])
        body = kwargs["json"]
        if url.endswith("/bundles/"):
            data = {
                "offers": [
                    {
                        "id": 123,
                        "gpu_name": "RTX 4090",
                        "num_gpus": 1,
                        "verification": "verified",
                        "gpu_frac": 1,
                        "reliability": 0.999,
                        "gpu_max_power": 450,
                        "cuda_max_good": 13,
                        "gpu_ram": 24564,
                        "cpu_cores_effective": 4,
                        "cpu_ram": 32000,
                        "disk_space": 40,
                        "disk_bw": 900,
                        "storage_cost": 0.3,
                        "inet_down": 800,
                        "inet_up": 200,
                        "inet_down_cost": 0.01,
                        "inet_up_cost": 0.01,
                        "duration": 7200,
                        "dph_total": self.rate,
                    }
                ]
            }
        elif url.endswith("/gpu-classes"):
            data = {
                "items": [
                    {
                        "name": "RTX 4090 (24 GB)",
                        "id": "desktop",
                        "prices": [
                            {"priority": p, "price": ".3"} for p in ("batch", "low", "medium", "high")
                        ],
                    }
                ]
            }
        elif url.endswith("/quotas"):
            data = {
                "container_groups_quotas": {
                    "container_replicas_quota": 2,
                    "container_replicas_used": 1,
                }
            }
        elif "availability/" in url:
            data = {"available_gpu_" + p: 6 for p in ("batch", "low", "medium", "high")}
        elif url.endswith("/containers") and method == "GET":
            data = {}
        elif "/asks/" in url or (url.endswith("/containers") and method == "POST"):
            self.assertNotIn("private-key", str(body))
            self.created.append(body)
            self.active = body.get("label", body.get("name"))
            if self.fail_create:
                raise requests.Timeout("private-key")
            data = {"new_contract": 42, "id": "receipt"}
        elif method == "DELETE":
            if self.fail_delete:
                raise requests.Timeout("private-key")
            self.active = None
            data = {}
        elif url.endswith("/v1/instances/"):
            data = {
                "instances": [
                    {
                        "id": 42,
                        "label": self.active,
                        "actual_status": "running",
                        "dph_total": self.rate,
                    }
                ]
                if self.active
                else []
            }
        elif url.endswith("/stop"):
            data = {}
        elif "/containers/" in url:
            if not self.active:
                return Mock(status_code=404)
            data = {
                "id": "receipt",
                "name": self.active,
                "current_state": {
                    "status": "running",
                    "instance_status_counts": {"running_count": 1},
                },
            }
        else:
            raise AssertionError("Unexpected provider operation")
        return Mock(status_code=200, json=Mock(return_value=data))

    def execute(self, api, *, quote=None, ceiling=2, checkpoint=None):
        terms = {
            "startup_s": 20,
            "load_s": 1,
            "transfer_s": 3,
            "idle_s": 0,
            "seconds_per_frame": 8,
            "retry_fraction": 0.1,
            "fixed_usd": 0.01,
            "bounded_extras": True,
        }
        approval = Approval(
            self.key,
            self.job.picture_hash,
            api.provider,
            "ANY",
            ceiling,
            "2026-12-17T01:00:00Z",
        )
        with patch("blender_batch.preflight"), patch("blender_watchdog.guard") as guard:
            guard.return_value.__enter__.return_value.poll.return_value = None
            return run_worker(
                api,
                self.budget,
                approval,
                self.job,
                quote or api.quotes(self.now)[0],
                terms,
                self.channel,
                sleep=lambda _: None,
                checkpoint=checkpoint,
            )

    def check_handoff(self, api, receipt):
        calls = []

        def accept(phase, payload):
            marker = self.db.db.execute("SELECT COUNT(*) FROM market_submissions").fetchone()[0]
            row = self.db.db.execute("SELECT * FROM workers").fetchone()
            calls.append((phase, json.loads(payload), self.db.db.in_transaction, marker,
                          row["handle"], list(self.storage.frames)))
            return hashlib.sha256(payload).hexdigest()

        self.assertEqual(self.execute(api, checkpoint=accept)["state"], "COMPLETED")
        intent = calls[0][1]
        self.assertEqual(set(intent), {"format", "worker", "provider", "binding",
                                       "deadline_us", "held_micro_usd"})
        self.assertEqual(intent["format"], "marketplace-v1")
        self.assertEqual(intent["provider"], api.provider)
        self.assertEqual(intent["binding"], hashlib.sha256(
            json.dumps([intent["worker"], self.key]).encode()).hexdigest())
        self.assertEqual(calls, [
            ("intent", intent, False, 0, None, []),
            ("receipt", dict(intent, receipt=receipt), False, 1, receipt, []),
        ])

    def test_salad_handoff(self):
        self.check_handoff(self.salad, "receipt")

    def test_vast_handoff(self):
        self.check_handoff(self.vast, "42")

    def test_missing_intent_reply(self):
        with self.assertRaisesRegex(ValueError, "^Recovery acknowledgement unavailable$"):
            self.execute(self.vast, checkpoint=Mock(side_effect=TimeoutError("private-key")))
        self.assertFalse(self.created)
        self.assertEqual(tuple(self.db.db.execute("SELECT state,reserved FROM workers").fetchone()),
                         ("CLOSED", 0))

    def test_cancel_during_handoff(self):
        def cancel(phase, payload):
            self.db.cancel(self.key)
            return hashlib.sha256(payload).hexdigest()

        with self.assertRaisesRegex(ValueError, "Reservation changed"):
            self.execute(self.salad, checkpoint=cancel)
        self.assertFalse(self.created)

    def test_committed_marker_blocks_release(self):
        def mark(phase, payload):
            with self.db.transaction() as conn:
                conn.execute("INSERT INTO market_submissions(worker) VALUES(?)",
                             (json.loads(payload)["worker"],))
            raise TimeoutError()

        with self.assertRaisesRegex(ValueError, "Cannot release"):
            self.execute(self.vast, checkpoint=mark)
        self.assertGreater(self.db.db.execute("SELECT reserved FROM workers").fetchone()[0], 0)

    def test_stale_receipt_reply(self):
        replies = []

        def stale(phase, payload):
            replies.append(hashlib.sha256(payload).hexdigest())
            return replies[0]

        with self.assertRaisesRegex(ValueError, "Invalid recovery"):
            self.execute(self.salad, checkpoint=stale)
        self.assertIsNone(self.active)
        self.assertFalse(self.storage.frames)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual(row["state"], "CLOSED")
        self.assertGreater(row["reserved"], 0)

    def test_receipt_timeout_and_failed_delete(self):
        def lose(phase, payload):
            if phase == "receipt":
                raise TimeoutError()
            return hashlib.sha256(payload).hexdigest()

        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.vast, checkpoint=lose)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual(row["state"], "CLEANUP_REQUIRED")
        self.assertGreater(row["reserved"], 0)
        self.assertFalse(self.storage.frames)
        with self.assertRaisesRegex(ValueError, "Reconcile"):
            self.execute(self.vast)
        self.assertEqual(len(self.created), 1)

    def test_vast(self):
        self.assertEqual(self.execute(self.vast)["state"], "COMPLETED")
        self.assertIsNone(self.active)
        self.assertEqual(self.storage.frames, [1, 2001])
        self.assertTrue(all("/assets/" in k for k in self.storage.items))
        self.assertEqual(self.created[0]["disk"], 30)
        self.assertEqual(self.execute(self.vast)["state"], "COMPLETED")
        self.assertEqual(len(self.created), 1)

    def test_salad(self):
        self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
        self.assertIsNone(self.active)
        self.assertEqual(self.storage.frames, [1, 2001])
        self.assertEqual(self.created[0]["replicas"], 1)
        self.assertEqual(self.created[0]["container"]["priority"], "medium")

    def test_resume_acknowledged_salad_delete(self):
        find = self.salad.find

        def interrupt_after_delete(*args, **kwargs):
            if self.created and self.active is None:
                raise CatalogError("Interrupted after DELETE")
            return find(*args, **kwargs)

        with patch.object(self.salad, "find", side_effect=interrupt_after_delete), self.assertRaises(CatalogError):
            self.execute(self.salad)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual(row["state"], "CLEANUP_REQUIRED")
        from contextlib import closing

        with (
            closing(Journal(self.root / "state")) as reopened,
            patch.object(self.salad, "_delete") as delete,
            patch.object(self.salad, "find", return_value=("someone-else", True, None)) as lookup,
        ):
            with self.assertRaises(CatalogError):
                reconcile(self.salad, Budget(reopened), row["id"], sleep=lambda _: None)
            lookup.reset_mock()
            lookup.return_value = None
            reconcile(self.salad, Budget(reopened), row["id"], sleep=lambda _: None)
            self.assertEqual(lookup.call_count, 5)
            delete.assert_not_called()
        after = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual((after["state"], after["reserved"]), ("CLOSED", row["reserved"]))

    def test_failed_delete(self):
        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.vast)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual(row["state"], "CLEANUP_REQUIRED")
        self.assertEqual(self.db.status(self.key)["outstanding"], 0)
        self.fail_delete = False
        reconcile(self.vast, self.budget, row["id"], sleep=lambda _: None)
        self.assertIsNone(self.active)

    def test_lost_receipt(self):
        self.fail_create = True
        with self.assertRaises(CatalogError):
            self.execute(self.salad)
        self.assertIsNone(self.active)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual((row["state"], row["handle"]), ("CLOSED", "receipt"))
        self.assertGreater(row["reserved"], 0)

    def test_retry_inventory(self):
        from blender_market import Transient

        with (
            patch.object(self.vast, "find", side_effect=[Transient(), None] + [None] * 5),
            patch.object(self.vast, "_delete") as delete,
        ):
            self.vast.destroy("ours", "42", sleep=lambda _: None)
            delete.assert_called_once()

    def test_stop_without_delete(self):
        with (
            patch.object(self.salad, "find", side_effect=[("42", True, None)] + [None] * 15),
            patch.object(self.salad, "_call") as call,
            self.assertRaises(CatalogError),
        ):
            self.salad.destroy("ours", "42", sleep=lambda _: None)
        self.assertEqual([x.args[0] for x in call.call_args_list], ["POST"])

    def test_vast_operator_review(self):
        from datetime import timedelta

        db = self.db.db
        db.execute("""INSERT INTO workers(id,job,provider,state,started,handle,reserved)
                      VALUES('previous',?,'vast','CLOSED',?,'42',750000)""",
                   (self.key, self.now.timestamp()))
        db.execute("""INSERT INTO workers(id,job,provider,state,started,deadline,reserved)
                      VALUES('lost',?,'vast','CLEANUP_REQUIRED',?,?,750000)""",
                   (self.key, self.now.timestamp(), self.now.timestamp() + 600))

        def review():
            self.vast.review_absence(self.db, "lost", reviewed_receipts={"42"})

        from blender_session import lock

        with lock(self.root / "state.market.lock"), self.assertRaisesRegex(RuntimeError, "Already busy"):
            review()
        empty = {"instances": []}
        receipt = {"source": "instance-42"}
        ledger = {"results": [receipt]}
        with self.assertRaises(ValueError):
            review()
        self.now += timedelta(hours=4)
        with self.assertRaises(ValueError):
            self.vast.review_absence(self.db, "lost", reviewed_receipts={"42", "43"})
        for replies in (
            [{"instances": [], "next_token": "more"}],
            [empty, {"results": []}],
            [empty, {"results": [receipt], "next_token": "more"}],
            [empty, {"results": [{"source": "instance-43"}]}],
            [empty, {"results": [{**receipt, "metadata": {"label": "lost"}}]}],
            [empty, ledger, {"instances": [{"id": 43}]}],
        ):
            with patch.object(self.vast, "_call", side_effect=replies), self.assertRaises(CatalogError):
                review()
        with patch.object(self.vast, "_call", side_effect=[empty, ledger, empty]), self.assertRaises(ValueError):
            review()
        db.execute("INSERT INTO market_submissions VALUES('lost')")
        with patch.object(self.vast, "_call", side_effect=[empty, ledger, empty]):
            review()
        row = db.execute("SELECT state,handle,reserved,billed FROM workers WHERE id='lost'").fetchone()
        self.assertEqual(tuple(row), ("CLOSED", None, 750000, None))
        from blender_budget import exposure
        self.assertEqual(exposure(row), 750000)
        with self.assertRaises(ValueError):
            review()

    def test_uncertain_create(self):
        original = self.api

        def lost(*args, **kwargs):
            try:
                return original(*args, **kwargs)
            finally:
                self.active = None

        self.session.request.side_effect = lost
        self.fail_create = True
        with self.assertRaisesRegex(CatalogError, "Unconfirmed"):
            self.execute(self.salad)
        with self.assertRaisesRegex(ValueError, "Reconcile"):
            self.execute(self.vast)
        self.assertEqual(len(self.created), 1)

    def test_price_and_budget(self):
        quote = self.vast.quotes(self.now)[0]
        self.rate = 0.5
        with self.assertRaisesRegex(ValueError, "changed"):
            self.execute(self.vast, quote=quote)
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.execute(self.salad, ceiling=0.001)
        self.assertFalse(self.created)

    def test_no_private_or_unconfigured_discovery(self):
        with (
            patch("blender_discovery.connect") as get,
            patch("blender_discovery.configured", return_value=False),
        ):
            self.assertFalse(discover(self.args["execution"])["offers"])
            self.assertFalse(discover(dict(self.args["execution"], sensitivity="private"))["offers"])
            get.assert_not_called()

    def test_ranking_and_fallback(self):
        def catalog(_):
            now = datetime.now(timezone.utc)
            return {
                "offers": [a.quotes(now)[0].offer for a in (self.vast, self.salad)],
                "skipped": {},
            }

        self.args["execution"]["provision_seconds"] = 360
        with patch("blender_discovery.discover", catalog):
            self.assertIsNone(live_plan(self.job)["best"])
            for strategy, provider in (("fastest", "vast"), ("cheapest", "salad")):
                self.args["execution"]["strategy"] = strategy
                job = RenderJob.resolve(**self.args, frames=list(range(1, 31)))
                result = live_plan(job, scenario=True)
                self.assertEqual(result["best"]["provider"], provider)
                self.assertNotEqual(result["fallback"]["provider"], provider)
                self.assertNotIn("private-key", json.dumps(result))
            with self.assertRaises(ValueError):
                live_plan(self.job, history={"eligible_for_prediction": False})

    def test_history(self):
        row = self.vast.quotes(self.now)[0].offer
        runs = [
            {
                "provider": "vast",
                "elapsed_s": t + 10,
                "frames": [{"frame": 1, "render_s": t, "passes_numeric_gate": True}],
            }
            for t in (4, 5, 900)
        ]
        runs.append({"provider": "vast", "elapsed_s": 12, "frames": []})
        report = {"gpu": "4090", "backend": "CUDA", "frames": [1], "runs": runs}
        stats = timing(report, row)
        self.assertEqual(stats["seconds_per_frame"], 5)
        self.assertEqual(stats["retry_fraction"], 0.8)
        self.assertEqual(timing(dict(report, backend="OPTIX"), row), {})

    def test_controller_restart_after_commit(self):
        for lease in self.db.claim(self.key, "interrupted"):
            p = self.root / "stage.png"
            p.write_bytes(self.storage.png)
            self.channel.queue.outputs.publish(self.db, lease, p)
        self.assertEqual(self.db.row(self.key)["state"], "RENDERING")
        self.assertEqual(self.execute(self.vast)["state"], "COMPLETED")
        self.assertEqual(self.created, [])

    def test_expired_last_lease(self):
        for lease in self.db.claim(self.key, "interrupted"):
            if lease.frame == 1:
                p = self.root / "stage.png"
                p.write_bytes(self.storage.png)
                self.channel.queue.outputs.publish(self.db, lease, p)
        self.db.clock = lambda: self.now.timestamp() + 61
        self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
        self.assertEqual(self.storage.frames, [2001])

    def test_initialisation_failure_releases_hold(self):
        with patch.object(self.channel.store, "stage", side_effect=OSError), self.assertRaises(OSError):
            self.execute(self.salad)
        self.assertFalse(self.created)
        self.assertEqual(self.db.db.execute("SELECT reserved FROM workers").fetchone()[0], 0)

    def test_provider_identity_mismatch(self):
        with (
            patch.object(
                self.vast,
                "find",
                side_effect=[None, ("different", True, 0.42), ("different", True, 0.42)],
            ),
            self.assertRaisesRegex(CatalogError, "identity changed"),
        ):
            self.execute(self.vast)
        self.assertEqual(
            self.db.db.execute("SELECT state FROM workers").fetchone()[0],
            "CLEANUP_REQUIRED",
        )
        self.assertFalse(any(c.args[0] == "DELETE" for c in self.session.request.call_args_list))

    def test_vast_pagination_and_duplicate_identity(self):
        row = {"label": "ours", "id": 9, "actual_status": "running", "dph_total": 0.42}
        pages = [
            {"instances": [], "next_token": "page"},
            {"instances": [row]},
            {"instances": [row, row]},
        ]
        with patch.object(self.vast, "_call", side_effect=pages):
            self.assertEqual(self.vast.find("ours"), ("9", True, 0.42))
            with self.assertRaises(CatalogError):
                self.vast.find("ours")

    def test_deadline_and_vram(self):
        from blender_provider import plan

        self.args["execution"].update(deadline="2026-12-17T00:20:30Z")
        doc = self.job.to_dict()
        doc.update(created="2026-12-17T00:19:00Z", execution=self.args["execution"])
        row = dict(
            self.vast.quotes(self.now)[0].offer,
            startup_s=20,
            load_s=5,
            transfer_s=3,
            idle_s=0,
            retry_fraction=0,
            seconds_per_frame=5,
            fixed_usd=0.01,
        )
        self.assertIsNone(plan(RenderJob(json.dumps(doc)), [row], now=self.now)["best"])
        self.assertIsNone(plan(self.job, [dict(row, vram_gib=8)], now=self.now)["best"])
        self.assertIsNone(plan(self.job, [dict(row, capacity=0)], now=self.now)["best"])

    def test_history_and_privacy(self):
        from blender_provider import inventory

        now = datetime.now(timezone.utc)
        offers = inventory([self.vast.quotes(now)[0].offer])
        history = {
            "picture_hash": self.job.picture_hash,
            "eligible_for_prediction": True,
            "backend": "CUDA",
            "gpu": "4090",
            "frames": [1],
            "runs": [
                {
                    "provider": "vast",
                    "elapsed_s": 10,
                    "frames": [{"frame": 1, "render_s": 5, "passes_numeric_gate": True}],
                }
            ],
            "ancillary": {"vast": {"fixed_usd": 0.01, "worker_usd": 0.02, "output_usd": 0.001}},
        }
        with patch("blender_discovery.discover", return_value={"offers": offers, "skipped": {}}):
            best = live_plan(self.job, history=history)["best"]
            self.assertEqual(best["timing_source"], "matched history")
            self.assertAlmostEqual(best["ancillary_usd"], 0.032)
            self.assertEqual(best["seconds"], 15)
            with self.assertRaises(ValueError):
                live_plan(self.job, history=dict(history, picture_hash="bad"))
        with (
            patch("blender_discovery.connect") as get,
            patch("blender_discovery.configured", return_value=True),
        ):
            self.assertFalse(discover(dict(self.args["execution"], sensitivity="private"))["offers"])
            get.assert_not_called()

    def test_inventory_lag(self):
        for api in (self.vast, self.salad):
            with (
                patch.object(api, "find", side_effect=[None, None, ("42", True, 0.4)] + [None] * 5),
                patch.object(api, "_delete") as delete,
            ):
                api.destroy("ours", "42", sleep=lambda _: None)
                delete.assert_called_once_with("ours", "42")
        with patch.object(self.salad, "find", return_value=None), self.assertRaises(CatalogError):
            self.salad.destroy("ours", "42", sleep=lambda _: None)

    def test_receipt_absent_or_renamed(self):
        with patch.object(self.vast, "find", return_value=None), patch.object(self.vast, "_delete") as delete:
            self.vast.destroy("ours", "42", sleep=lambda _: None)
            delete.assert_called_once_with("ours", "42")
        data = {"instances": [{"id": 42, "label": "renamed"}]}
        with patch.object(self.vast, "_call", return_value=data), self.assertRaises(CatalogError):
            self.vast.destroy("ours", "42", sleep=lambda _: None)

    def test_wait_for_missing_task(self):
        for code in ("NoSuchKey", "404", "AccessDenied"):
            error = OSError()
            error.response = {"Error": {"Code": code}}
            with patch.object(self.storage, "get_object", side_effect=error):
                if code == "AccessDenied":
                    with self.assertRaises(OSError):
                        self.channel._read("missing")
                else:
                    self.assertIsNone(self.channel._read("missing"))

    def test_queue_worker_package(self):
        import base64
        import zipfile
        from test_blender_plan import quote

        job = RenderJob.resolve(**self.args, frames=[1])
        key = self.db.submit(job)
        approval = Approval(key, job.picture_hash, "salad", "ANY", 2, "2026-12-17T01:00:00Z")
        worker = self.budget.reserve(key, quote(provider="salad", region="ANY", backend="CUDA", bounded_extras=True), approval)
        row = self.db.db.execute("SELECT * FROM workers WHERE id=?", (worker,)).fetchone()
        channel = Channel(job, self.root, self.root, PrivateStore(
            self.storage, "private", job, journal=self.db, clock=self.db.clock))
        with self.assertRaises(ValueError), channel.prepare(job, row, delivery_sha="wrong"):
            self.fail()
        with self.assertRaises(ValueError), channel.prepare(job, dict(row, provider="vast"), delivery_sha="a" * 64):
            self.fail()
        with self.assertRaises(ValueError), self.channel.prepare(
            self.job, dict(row, job=self.key), delivery_sha="a" * 64
        ):
            self.fail()
        private = RenderJob.resolve(**fixture(), frames=[1])
        private_key = self.db.submit(private)
        private_channel = Channel(private, self.root, self.root, PrivateStore(
            self.storage, "private", private, journal=self.db, clock=self.db.clock))
        with self.assertRaises(ValueError), private_channel.prepare(
            private, dict(row, job=private_key), delivery_sha="a" * 64
        ):
            self.fail()
        self.assertFalse(self.storage.items)
        with channel.prepare(job, row, delivery_sha="a" * 64):
            self.assertEqual(channel.env["CR_DELIVERY_SHA"], "a" * 64)
            code = next(data for name, data in self.storage.items.items() if name.endswith("/code"))
            self.assertEqual(hashlib.sha256(code).hexdigest(), channel.env["CR_SHA"])
            with zipfile.ZipFile(io.BytesIO(code)) as archive:
                self.assertIn("salad_delivery.py", archive.namelist())
            script = base64.b64decode(channel.command[-1].split("'")[1])
            self.assertIn(b"salad_delivery.run()", script)

    def test_queue_worker_returns_after_one_upload(self):
        self._exercise_bootstrap(single=True)

    def test_worker_bootstrap(self):
        self._exercise_bootstrap(single=False)

    def _exercise_bootstrap(self, single):
        import time
        import base64
        import os
        from contextlib import nullcontext

        with patch.object(
            sys,
            "path",
            [str(Path(__file__).resolve().parents[2] / "lib/blender"), *sys.path],
        ):
            import market_worker

        info = {
            "device": "CUDA configured: NVIDIA GeForce RTX 4090",
            "build": "test",
            "blender": "5.3.0",
        }
        source = b"scene"
        spec = {
            "blend": "scene.blend",
            "version": "5.3.0",
            "build": "test",
            "files": {
                "scene.blend": {
                    "url": "asset",
                    "sha": hashlib.sha256(source).hexdigest(),
                }
            },
        }
        env = {
            "CR_INPUTS": "inputs",
            "CR_SECONDS": "120",
            "CR_TASK": "task",
            "VAST_API_KEY": "private-key",
        }
        task = {"request": {"frame": 1}, "reply": "https://example.org/metadata", "token": "one"}
        reads = [
            io.BytesIO(json.dumps(spec).encode()),
            io.BytesIO(source),
            ConnectionResetError(),
            io.BytesIO(json.dumps(task).encode()),
            io.BytesIO(b'{"token":"one","output":"https://example.org/put"}'),
            TimeoutError(),
            TimeoutError(),
            TimeoutError(),
        ]
        proc = Mock()
        proc.stdout = iter(
            b"STUDIO " + json.dumps(msg).encode() + b"\n"
            for msg in (info, {"image": base64.b64encode(self.storage.png).decode()})
        )
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(market_worker.urllib.request, "urlopen", side_effect=reads),
            patch.object(market_worker.http.client, "HTTPSConnection") as https,
            patch.object(market_worker.time, "sleep"),
            patch.object(market_worker.subprocess, "Popen", return_value=nullcontext(proc)) as start,
            nullcontext() if single else self.assertRaises(TimeoutError),
        ):
            https.return_value.getresponse.return_value.status = 200
            market_worker.run(single_deadline=time.monotonic() + 30 if single else None)
        put = https.return_value.request
        self.assertNotIn("VAST_API_KEY", start.call_args.kwargs["env"])
        self.assertEqual(put.call_count, 2)
        self.assertEqual(put.call_args.args, ("PUT", "/put"))
        self.assertEqual(put.call_args.kwargs["body"], self.storage.png)
        self.assertEqual(json.loads(put.call_args_list[0].kwargs["body"])["frame"], 1)
        proc.kill.assert_called_once()

    def test_controller_pipe_loss(self):
        import subprocess

        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.vast)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        # A separate interpreter reopens the durable journal with no cloud credentials.
        code = """
import sys
from contextlib import nullcontext
from unittest.mock import Mock
from blender_watchdog import watch, Journal
db = Journal(sys.argv[1], lambda: float(sys.argv[3]))
api = Mock(provider="vast")
watch(db, sys.argv[2], sys.stdin, lambda: print("ready", flush=True),
      connector=lambda provider: nullcontext(api), sleep=lambda _: None)
assert api.destroy.call_args.args == (sys.argv[2], "42")
"""
        with subprocess.Popen(
            [sys.executable, "-c", code, str(self.root / "state"), row["id"], str(self.db.clock())],
            cwd=Path(__file__).resolve().parents[2] / "tools",
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        ) as child:
            self.assertEqual(child.stdout.readline(), b"ready\n")
            child.stdin.close()
            self.assertEqual(child.wait(timeout=10), 0)
        self.assertEqual(self.db.db.execute("SELECT state FROM workers").fetchone()[0], "CLOSED")

    def test_watchdog_deadline_with_controller_still_alive(self):
        import os
        from contextlib import nullcontext

        from blender_watchdog import watch

        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.salad)
        self.fail_delete = False
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        self.db.clock = lambda: row["deadline"] + 1
        read, write = os.pipe()
        with os.fdopen(read) as pipe, os.fdopen(write, "w"):
            watch(self.db, row["id"], pipe, lambda: None,
                  connector=lambda _: nullcontext(self.salad), sleep=lambda _: None)
        self.assertIsNone(self.active)
        self.assertEqual(self.db.db.execute("SELECT state FROM workers").fetchone()[0], "CLOSED")

    def test_unarmed_intent_never_adopts_a_rental(self):
        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.vast)
        self.db.db.execute("DELETE FROM market_submissions")
        self.db.db.execute("UPDATE workers SET handle=NULL")
        self.fail_delete = False
        with patch.object(self.vast, "find") as find, self.assertRaises(CatalogError):
            reconcile(self.vast, self.budget, self.active, sleep=lambda _: None)
        find.assert_not_called()
        self.assertIsNotNone(self.active)

    def cancel_cli(self, *, code=2, path=None, key=None):
        import subprocess

        command = Path(__file__).resolve().parents[2] / "tools/blender_render.py"
        run = subprocess.run([sys.executable, str(command), "batch", "cancel", key or self.key,
                              "--journal", str(path or self.root / "state")],
                             capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.assertNotIn("studio-", run.stdout)
        self.assertNotIn(str(self.root), run.stdout)
        return json.loads(run.stdout)

    def test_cancel_cli_requires_marketplace_journal(self):
        missing = self.root / "missing.sqlite"
        self.assertIn("error", self.cancel_cli(path=missing))
        self.assertFalse(missing.exists())
        self.assertIn("error", self.cancel_cli())
        self.assertIn("error", self.cancel_cli(key="unknown"))
        self.assertEqual(self.db.row(self.key)["state"], "QUEUED")

    def test_cancel_cli_during_transfer(self):
        def cancel(lease, *args, **kwargs):
            result = self.cancel_cli()
            self.assertEqual(result["state"], "CANCELLED")
            self.assertEqual(result["active_workers"], 1)
            self.assertGreater(result["held_micro_usd"], 0)
            self.db.renew([lease])

        with patch.object(self.channel, "render", side_effect=cancel):
            self.assertEqual(self.execute(self.vast)["state"], "CANCELLED")
        self.assertIsNone(self.active)
        self.assertFalse(self.storage.frames)
        self.assertTrue(self.cancel_cli(code=0)["ok"])

    def test_cancel_cli_preserves_valid_frames_and_reports_sweep(self):
        render = self.channel.render

        def cancel(*args, **kwargs):
            result = render(*args, **kwargs)
            self.assertEqual(self.cancel_cli()["active_workers"], 1)
            return result

        with patch.object(self.channel, "render", side_effect=cancel):
            self.assertEqual(self.execute(self.salad)["state"], "CANCELLED")
        self.assertIsNone(self.active)
        result = self.cancel_cli()
        self.assertEqual(result["active_workers"], 0)
        self.assertEqual(result["counts"], {"COMPLETED": 1, "CANCELLED": 1})
        self.assertEqual(result["pending_storage_buckets"], 1)
        self.assertEqual(self.db.db.execute(
            "SELECT count(*) FROM events WHERE kind='CANCELLED'").fetchone()[0], 1)

    def test_cancel_cli_failed_teardown(self):
        self.fail_delete = True
        with patch.object(self.channel, "render", side_effect=lambda *a, **k: self.cancel_cli()):
            with self.assertRaises(CatalogError):
                self.execute(self.vast)
        result = self.cancel_cli()
        self.assertEqual(result["active_workers"], 1)
        self.assertGreater(result["held_micro_usd"], 0)
        self.assertEqual(self.db.db.execute("SELECT state FROM workers").fetchone()[0], "CLEANUP_REQUIRED")

    def test_cancel_cli_preserves_completion(self):
        self.execute(self.salad)
        self.assertEqual(self.cancel_cli()["state"], "COMPLETED")

    def test_cancel_after_publish(self):
        render = self.channel.render

        def cancel(*args, **kwargs):
            result = render(*args, **kwargs)
            self.db.cancel(self.key)
            return result

        with patch.object(self.channel, "render", side_effect=cancel):
            result = self.execute(self.salad)
        self.assertEqual(result["state"], "CANCELLED")
        self.assertEqual(result["counts"], {"COMPLETED": 1, "CANCELLED": 1})
        self.assertIsNone(self.active)

    def test_cancel_during_transfer(self):
        def cancel(lease, *args, **kwargs):
            self.db.cancel(self.key)
            self.db.renew([lease])

        with patch.object(self.channel, "render", side_effect=cancel):
            result = self.execute(self.vast)
        self.assertEqual(result["state"], "CANCELLED")
        self.assertIsNone(self.active)

    def test_dead_watchdog_stops_next_frame(self):
        render = self.channel.render

        def lose_guard(*args, **kwargs):
            result = render(*args, **kwargs)
            self.channel.watchdog.poll.return_value = 1
            return result

        with patch.object(self.channel, "render", side_effect=lose_guard), self.assertRaisesRegex(
            RuntimeError, "watchdog exited"
        ):
            self.execute(self.vast)
        self.assertIsNone(self.active)
        self.assertEqual(self.db.status(self.key)["counts"], {"COMPLETED": 1, "PENDING": 1})

    def pair(self, provider="salad", *, budget=2, duplicate=False, fail_second=False, count=2, reject_at=None, real=False, spare=False, supervised=False, staggered=False, check=None, reduced=False):
        from contextlib import nullcontext
        from dataclasses import replace

        from blender_market import Quote
        from blender_pair import _run, run_four, run_pair, run_salad_wave

        self.args["execution"].update(max_workers=10 if reduced else count, batch_size=1)
        if count > 2:
            checks = self.args["checks"]
            checks.update(frames=30, alpha=False, shots=[{"id": "wide", "frames": [1, 30], "passed": True}])
            for n in range(1, 31):
                buf = io.BytesIO()
                Image.new("RGB", (64, 32), (n * 8, 24, 64)).save(buf, format="PNG")
                self.storage.images[n] = buf.getvalue()
        job = RenderJob.resolve(**self.args, frames=[1, 2001] if count == 2 else list(range(1, 31)))
        self.batch_job = job
        key = self.db.submit(job)
        channel = Channel(job, self.root, self.root, PrivateStore(
            self.storage, "private", job, journal=self.db, clock=self.db.clock
        ))
        approval = Approval(key, job.picture_hash, provider, "ANY", budget, "2026-12-17T01:00:00Z")
        terms = {
            "startup_s": 20, "load_s": 1, "transfer_s": 3, "idle_s": 0, "seconds_per_frame": 8,
            "retry_fraction": 0.1, "fixed_usd": 0.01, "bounded_extras": True,
        }
        quote = getattr(self, provider).quotes(self.now)[0]
        if provider == "salad":
            quote = Quote({**quote.offer, "capacity": count}, quote.address)
        offers = [
            quote if duplicate or provider == "salad" else replace(quote, address=str(123 + i))
            for i in range(count)
        ]
        connections = []
        self.connections = connections
        for i, offer in enumerate(offers):
            api = Mock(provider=provider)
            api.quotes.return_value = offers
            api._create.return_value = str(i + 1)
            api.find.side_effect = [None, (str(i + 1), True, offer.offer["gpu_usd_h"])]
            if (i and fail_second) or i == reject_at:
                api.quotes.return_value = []
            connections.append(api)
        with (
            patch("blender_pair.connect", side_effect=[nullcontext(api) for api in connections]),
            patch("blender_watchdog.guard") as guard,
            patch("blender_batch.preflight", side_effect=check),
        ):
            guard.return_value.__enter__.return_value.poll.return_value = None
            if reduced:
                return run_salad_wave(approval, job, offers, terms, channel, sleep=lambda _: None,
                                      staggered=staggered)
            if count == 2:
                return run_pair(approval, job, offers, terms, channel, sleep=lambda _: None)
            with self.assertRaisesRegex(ValueError, "exactly two"):
                run_pair(approval, job, offers, terms, channel)
            if count == 4:
                alternates = ()
                if spare:
                    alternates = (replace(quote, address="456"),)
                    expensive = replace(alternates[0], offer={**quote.offer, "gpu_usd_h": 100})
                    if spare == "unapproved":
                        alternates = (expensive,)
                    for api in connections[1:]:
                        remaining = offers[3:] if spare == "exhaust" else offers[2:]
                        live = expensive if spare == "changed" else alternates[0]
                        api.quotes.return_value = [offers[0], *remaining, live]
                return run_four(approval, job, offers, terms, channel, sleep=lambda _: None,
                                alternates=alternates)
            with self.assertRaisesRegex(ValueError, "exactly four"):
                run_four(approval, job, offers, terms, channel)
            if supervised:
                return run_salad_wave(approval, job, offers, terms, channel, sleep=lambda _: None,
                                     staggered=staggered)
            if real:
                connections[0] = self.salad
            offline = Mock(side_effect=[nullcontext(api) for api in connections])
            return _run(approval, job, offers, terms, channel, lambda _: None,
                        self.root / "state", connector=offline)

    def test_pair_salad(self):
        result = self.pair()
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(sorted(self.storage.frames), [1, 2001])
        for api in self.connections:
            api.destroy.assert_called_once()
        owners = self.db.db.execute("SELECT count(DISTINCT owner) FROM attempts").fetchone()[0]
        self.assertEqual(owners, 2)

    def test_pair_vast(self):
        self.assertEqual(self.pair("vast")["state"], "COMPLETED")

    def test_no_partial_budget_start(self):
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.pair(budget=0.25)
        for api in self.connections:
            api._create.assert_not_called()

    def test_unique_vast_placements(self):
        with self.assertRaisesRegex(ValueError, "Worker limit"):
            self.pair("vast", duplicate=True)
        for api in self.connections:
            api._create.assert_not_called()

    def test_second_offer_gone(self):
        with self.assertRaisesRegex(ValueError, "disappeared"):
            self.pair(fail_second=True)
        self.connections[0].destroy.assert_called_once()
        self.connections[1]._create.assert_not_called()
        self.assertEqual(self.storage.frames, [])
        self.assertFalse(self.db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone())

    def test_pair_lock_excludes_single(self):
        from blender_session import lock

        with lock(self.root / "state.market.lock"):
            with self.assertRaisesRegex(RuntimeError, "Already busy"):
                self.execute(self.salad)
            with self.assertRaisesRegex(RuntimeError, "Already busy"):
                self.pair()
        self.assertFalse(self.created)

    def test_pair_idle_expiry(self):

        with (
            patch.object(threading.Barrier, "wait", side_effect=threading.BrokenBarrierError),
            self.assertRaises((threading.BrokenBarrierError, RuntimeError, InterruptedError)),
        ):
            self.pair()
        self.assertFalse(self.storage.frames)
        self.assertFalse(self.db.db.execute("SELECT 1 FROM workers WHERE state!='CLOSED'").fetchone())

    def test_pair_cancellation(self):
        def cancel(channel, lease, waiting, **kwargs):
            channel.db.cancel(lease.job)
            channel.db.renew([lease])

        with patch.object(Channel, "render", cancel):
            result = self.pair()
        self.assertEqual(result["state"], "CANCELLED")
        for api in self.connections:
            api.destroy.assert_called_once()

    def test_pair_survivor_retries_without_rental(self):

        failed = threading.Event()
        render = Channel.render

        def lose_one(channel, lease, waiting, **kwargs):
            if lease.frame == 1 and not failed.is_set():
                channel.db.finish(lease, error="WORKER_LOST")
                failed.set()
                raise RuntimeError("Simulated interruption")
            self.assertTrue(failed.wait(timeout=5))
            return render(channel, lease, waiting, **kwargs)

        with patch.object(Channel, "render", lose_one), self.assertRaisesRegex(RuntimeError, "Simulated"):
            self.pair()
        for api in self.connections:
            api._create.assert_called_once()
            api.destroy.assert_called_once()
        job_id = self.db.db.execute("SELECT job FROM workers LIMIT 1").fetchone()[0]
        self.assertEqual(self.db.status(job_id)["state"], "COMPLETED")
        self.assertEqual(self.db.status(job_id)["retries"], 1)
        self.assertEqual(sorted(self.storage.frames), [1, 2001])

    def test_four_vast_alternate_before_reservation(self):
        self.assertEqual(self.pair("vast", count=4, spare=True)["state"], "COMPLETED")
        self.assertEqual([api._create.call_args.args[0].address for api in self.connections],
                         ["123", "456", "125", "126"])
        for api in self.connections:
            api._create.assert_called_once()

    def test_four_invalid_spare_blocks_first_create(self):
        with self.assertRaisesRegex(ValueError, "approval"):
            self.pair("vast", count=4, spare="unapproved")
        for api in self.connections:
            api._create.assert_not_called()

    def test_four_changed_spare(self):
        with self.assertRaisesRegex(ValueError, "disappeared"):
            self.pair("vast", count=4, spare="changed")
        self.connections[0].destroy.assert_called_once()
        for api in self.connections[1:]:
            api._create.assert_not_called()

    def test_four_cannot_reuse_spare(self):
        with self.assertRaisesRegex(ValueError, "disappeared"):
            self.pair("vast", count=4, spare="exhaust")
        for api in self.connections[:2]:
            api.destroy.assert_called_once()
        for api in self.connections[2:]:
            api._create.assert_not_called()

    def test_four_channels(self):
        self.assertEqual(self.pair(count=4)["state"], "COMPLETED")
        self.assertEqual(self.db.db.execute(
            "SELECT count(DISTINCT owner) FROM attempts WHERE outcome='COMPLETED'"
        ).fetchone()[0], 4)

    def test_four_channels_insufficient_budget(self):
        with self.assertRaisesRegex(ValueError, "Budget exhausted"):
            self.pair(count=4, budget=0.5)
        for api in self.connections:
            api._create.assert_not_called()

    def test_ten_channels_supervised_salad(self):
        self.assertEqual(self.pair(count=10, supervised=True)["state"], "COMPLETED")
        self.assertEqual(self.db.db.execute("SELECT COUNT(DISTINCT owner) FROM attempts").fetchone()[0], 10)
        for api in self.connections:
            api.destroy.assert_called_once()

    def test_ten_channels_smaller_staggered_wave(self):
        result = self.pair(count=4, reduced=True, staggered=True)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(self.batch_job.to_dict()["execution"]["max_workers"], 10)
        count = self.db.db.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
        self.assertIn(count, range(1, 5))
        self.assertEqual(count, sum(api._create.call_count for api in self.connections))

    def test_ten_channels_smaller_barrier_refused(self):
        with self.assertRaisesRegex(ValueError, "Expected ten"):
            self.pair(count=4, reduced=True)
        for api in self.connections:
            api._create.assert_not_called()

    def test_staggered_cutoff_releases_first_batch(self):
        from blender_market import _render_batches

        worker = Mock(name="late", end=self.db.clock() + 10)
        batch = self.db.claim(self.key, "late")
        self.assertTrue(batch)
        _render_batches(worker, self.budget, self.key, lambda _: None, first=batch, drain_seconds=10)
        worker.render.assert_not_called()
        self.assertEqual(self.db.status(self.key)["counts"], {"PENDING": 2})
        self.assertEqual(self.db.status(self.key)["retries"], 0)
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)

    def test_ten_channels_staggered(self):
        self.assertEqual(self.pair(count=10, supervised=True, staggered=True)["state"], "COMPLETED")
        self.assertEqual(sorted(self.storage.frames), list(range(1, 31)))
        for api in self.connections:
            self.assertEqual(api.destroy.call_count, api._create.call_count)
            self.assertLessEqual(api._create.call_count, 1)

    def test_staggered_last_claim_during_admission(self):
        from blender_market import _WavePreflight

        # Hold the first worker in CLEANUP_REQUIRED while the second checks work.
        cleaning = threading.Event()
        skipped = threading.Event()
        verify = _WavePreflight.verify
        reserve = Budget.reserve
        calls = 0

        def delay_teardown(*args, **kwargs):
            cleaning.set()
            self.assertTrue(skipped.wait(10))

        def delay_admission(wave, job, root):
            nonlocal calls
            calls += 1
            if calls == 1:
                self.connections[0].destroy.side_effect = delay_teardown
            else:
                self.assertTrue(cleaning.wait(10))
            verify(wave, job, root)

        def observe(budget, *args, **kwargs):
            try:
                return reserve(budget, *args, **kwargs)
            finally:
                if cleaning.is_set():
                    skipped.set()

        with patch.object(_WavePreflight, "verify", delay_admission), patch.object(Budget, "reserve", observe):
            result = self.pair(count=10, supervised=True, staggered=True)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(calls, 2)
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM workers").fetchone()[0], 1)
        for api in self.connections[1:]:
            api._create.assert_not_called()
            api.destroy.assert_not_called()

    def test_ten_channels_staggered_loss_before_last_receipt(self):
        # The second manifest check must not prevent the first group delivering a frame.
        delivered = threading.Event()
        render = Channel.render
        calls = 0

        def publish(channel, *args, **kwargs):
            result = render(channel, *args, **kwargs)
            delivered.set()
            return result

        from blender_market import _WavePreflight

        verify = _WavePreflight.verify

        def check(wave, job, root):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.assertTrue(delivered.wait(10))
                path = next(iter(job.to_dict()["inputs"]["files"]))
                (root / path).write_bytes(b"changed")
            verify(wave, job, root)

        inspection = Mock()
        with (
            patch.object(Channel, "render", publish),
            patch.object(_WavePreflight, "verify", check),
            self.assertRaisesRegex(ValueError, "changed asset"),
        ):
            self.pair(count=10, supervised=True, staggered=True, check=inspection)
        inspection.assert_called_once()
        self.connections[0].destroy.assert_called_once()
        for api in self.connections[1:]:
            api._create.assert_not_called()
        self.assertIn(1, self.storage.frames)
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM workers WHERE state!='CLOSED'").fetchone()[0], 0)

    def test_ten_channels_supervised_refuse_vast(self):
        with self.assertRaisesRegex(ValueError, "require Salad"):
            self.pair("vast", count=10, supervised=True)
        for api in self.connections:
            api._create.assert_not_called()

    def test_ten_channels(self):
        result = self.pair(count=10)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(result["retries"], 0)
        self.assertEqual(sorted(self.storage.frames), list(range(1, 31)))
        self.assertEqual(self.db.db.execute("SELECT COUNT(DISTINCT owner) FROM attempts").fetchone()[0], 10)
        for number, sha in self.db.db.execute("SELECT number,digest FROM frames WHERE job=?", (result["id"],)):
            self.assertEqual(sha, hashlib.sha256(self.storage.images[number]).hexdigest())
        self.assertFalse(self.storage.pending)
        self.assertTrue(all("/assets/" in k for k in self.storage.items))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_ten_channels_survive_loss_and_assemble(self):
        from blender_dispatch import assemble

        render = Channel.render
        overlap = threading.Barrier(10, timeout=10)
        failed = threading.Event()

        def lose_one(channel, lease, waiting, **kwargs):
            if lease.frame <= 10 and not failed.is_set():
                overlap.wait()
                if lease.frame == 1:
                    channel.db.finish(lease, error="WORKER_LOST")
                    failed.set()
                    raise RuntimeError("Simulated loss")
            return render(channel, lease, waiting, **kwargs)

        with patch.object(Channel, "render", lose_one), self.assertRaisesRegex(RuntimeError, "Simulated loss"):
            self.pair("vast", count=10)
        for api in self.connections:
            api._create.assert_called_once()
            api.destroy.assert_called_once()
        key = self.batch_job.to_dict()["id"]
        self.assertEqual(self.db.status(key)["retries"], 1)
        self.assertEqual(self.db.status(key)["counts"], {"COMPLETED": 30})
        self.assertEqual(sorted(self.storage.frames), list(range(1, 31)))
        (self.root / "checks.json").write_text(json.dumps(self.args["checks"]))
        (self.root / "events.json").write_text('{"events":[],"score":[]}')
        (self.root / "still_points.json").write_text("[]")
        self.assertTrue(assemble(self.db, self.batch_job, self.root).is_file())

    def test_ten_channels_insufficient_budget(self):
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.pair(count=10, budget=1.70)
        for api in self.connections:
            api._create.assert_not_called()

    def test_ten_channels_failed_fourth_start(self):
        with self.assertRaisesRegex(ValueError, "disappeared"):
            self.pair(count=10, reject_at=3)
        for api in self.connections[:3]:
            api.destroy.assert_called_once()
        for api in self.connections[3:]:
            api._create.assert_not_called()
        self.assertFalse(self.storage.frames)

    def test_ten_channels_refuse_marketplace_adapter(self):
        with self.assertRaisesRegex(ValueError, "simulated providers"):
            self.pair(count=10, real=True)
        self.assertFalse(self.created)
        self.assertFalse(self.db.db.execute("SELECT 1 FROM workers").fetchone())

    def test_isolated_recovery_after_host_loss(self):
        # Capture a consistent one-job snapshot after a failed provider DELETE.
        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.salad)
        name = self.active
        remote = self.root / "recovery.sqlite"
        report = self.snapshot(remote)
        self.assertEqual(report["open_workers"], 1)
        self.assertEqual(report["missing_receipts"], 0)
        self.assertEqual(report["sha256"], digest(remote))
        self.assertNotIn(name, json.dumps(report))
        self.db.close()

        # An independently opened copy can reconcile the exact receipt without
        # any local images, in-process lease objects or a new rental.
        recovery = Journal(remote, lambda: self.now.timestamp() + 7200)
        self.addCleanup(recovery.close)
        budget = Budget(recovery)
        self.fail_delete = False
        session = Mock()
        session.request.side_effect = self.api
        api = Salad(session, ["recovery-test-key", "org", "project"])
        reconcile(api, budget, name, sleep=lambda _: None, require_receipt=True)
        self.assertIsNone(self.active)
        self.assertEqual(len(self.created), 1)
        closed = recovery.db.execute("SELECT state,reserved FROM workers").fetchone()
        self.assertEqual(closed["state"], "CLOSED")
        self.assertGreater(closed["reserved"], 0)
        self.assertEqual(recovery.status(self.key)["outstanding"], 0)
        reconcile(api, budget, name, sleep=lambda _: None, require_receipt=True)
        self.assertEqual(sum(call.args[0] == "DELETE" for call in session.request.call_args_list), 1)

    def test_stale_recovery_snapshot_refuses_reused_name(self):
        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.salad)
        name = self.active
        recovery = Journal(self.root / "stale.sqlite")
        self.addCleanup(recovery.close)
        self.db.db.backup(recovery.db)
        self.db.close()
        self.fail_delete = False
        with (
            patch.object(self.salad, "find", return_value=("new-receipt", True, None)),
            patch.object(self.salad, "_delete") as delete,
            self.assertRaisesRegex(CatalogError, "identity changed"),
        ):
            reconcile(self.salad, Budget(recovery), name, sleep=lambda _: None, require_receipt=True)
        delete.assert_not_called()
        self.assertEqual(recovery.db.execute("SELECT state FROM workers").fetchone()[0], "CLEANUP_REQUIRED")

    def test_snapshot_without_receipt_never_adopts_by_name(self):
        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.vast)
        # Simulate the last snapshot preceding the successful create response.
        self.db.db.execute("UPDATE workers SET handle=NULL")
        path = self.root / "early.sqlite"
        self.assertEqual(self.snapshot(path)["missing_receipts"], 1)
        self.db.close()
        recovery = Journal(path)
        self.addCleanup(recovery.close)
        with (
            patch.object(self.vast, "find") as find,
            patch.object(self.vast, "_delete") as delete,
            self.assertRaisesRegex(CatalogError, "lacks a receipt"),
        ):
            reconcile(self.vast, Budget(recovery), self.active, sleep=lambda _: None, require_receipt=True)
        find.assert_not_called()
        delete.assert_not_called()
        self.assertEqual(recovery.db.execute("SELECT state FROM workers").fetchone()[0], "CLEANUP_REQUIRED")

    def snapshot(self, path, *, status=0, source=None):
        import argparse
        from contextlib import redirect_stdout

        from blender_batch import add_parser, main

        parser = argparse.ArgumentParser()
        add_parser(parser.add_subparsers())
        args = parser.parse_args([
            "batch", "snapshot", "--journal", str(source or self.root / "state"), "--out", str(path),
        ])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(args), status, out.getvalue())
        self.assertNotIn(str(self.root), out.getvalue())
        return json.loads(out.getvalue())

    def test_snapshot_live_wal_and_no_overwrite(self):
        import os

        self.db.db.execute("PRAGMA journal_mode=WAL")
        self.db.event(self.key, "COMMITTED")
        path = self.root / "live.sqlite"
        with self.db.transaction():
            self.db.event(self.key, "IN_FLIGHT")
            report = self.snapshot(path)
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(set(report), {"open_workers", "missing_receipts", "last_event", "sha256"})
        self.snapshot(path, status=2)
        self.assertEqual(digest(path), report["sha256"])
        copy = Journal(path, readonly=True)
        self.addCleanup(copy.close)
        seq, kind = copy.db.execute("SELECT seq,kind FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        self.assertEqual((seq, kind), (report["last_event"], "COMMITTED"))
        self.assertEqual(copy.db.execute("PRAGMA journal_mode").fetchone()[0], "delete")

    def test_snapshot_invalid_sources_and_stale_sidecars(self):
        path = self.root / "backup.sqlite"
        source = self.root / "other.sqlite"
        self.snapshot(path, source=source, status=2)
        self.assertFalse(source.exists())
        for data in (b"", b"corrupt"):
            source.write_bytes(data)
            self.snapshot(path, source=source, status=2)
            self.assertFalse(path.exists())
        for suffix in ("-wal", "-shm", "-journal"):
            target = self.root / (suffix + ".sqlite")
            Path(str(target) + suffix).touch()
            self.snapshot(target, status=2)
            self.assertFalse(target.exists())

    def test_snapshot_after_failed_deletion_marker_requires_manual_review(self):
        import sqlite3

        self.db.db.execute("""
            CREATE TRIGGER reject_marker BEFORE INSERT ON market_deletions
            BEGIN SELECT RAISE(ABORT, 'marker failed'); END
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "marker failed"):
            self.execute(self.salad)
        self.assertIsNone(self.active)
        row = self.db.db.execute("SELECT * FROM workers").fetchone()
        path = self.root / "interrupted.sqlite"
        self.assertEqual(self.snapshot(path)["open_workers"], 1)
        recovery = Journal(path)
        self.addCleanup(recovery.close)
        with patch.object(self.salad, "_delete") as delete, self.assertRaisesRegex(CatalogError, "unavailable"):
            reconcile(self.salad, Budget(recovery), row["id"], sleep=lambda _: None, require_receipt=True)
        delete.assert_not_called()
        after = recovery.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual((after["state"], after["reserved"]), ("CLEANUP_REQUIRED", row["reserved"]))
        self.assertGreater(after["reserved"], 0)

    def test_snapshot_rejects_missing_schema_and_foreign_key_damage(self):
        path = self.root / "backup.sqlite"
        self.db.db.execute("PRAGMA foreign_keys=OFF")
        self.db.db.execute("INSERT INTO market_submissions VALUES('unknown')")
        self.assertIn("Invalid controller", self.snapshot(path, status=2)["error"])
        self.assertFalse(path.exists())
        self.db.db.execute("DELETE FROM market_submissions")
        self.db.db.execute("DROP TABLE market_deletions")
        self.assertIn("Incomplete", self.snapshot(path, status=2)["error"])
        self.db.db.execute("CREATE TABLE market_deletions(worker TEXT)")
        self.assertIn("Incomplete", self.snapshot(path, status=2)["error"])
        self.assertFalse(path.exists())

    def test_snapshot_timeout_and_publication_failure(self):
        import sqlite3

        path = self.root / "backup.sqlite"

        def busy(copy, *, pages, progress):
            with patch("time.monotonic", return_value=float("inf")):
                progress(sqlite3.SQLITE_BUSY, 0, 0)

        with patch("blender_state.Journal") as reader:
            reader.return_value.db.backup.side_effect = busy
            self.assertIn("timed out", self.snapshot(path, status=2)["error"])
        self.assertFalse(path.exists())
        before = set(self.root.iterdir())
        with patch("os.link", side_effect=OSError("private failure")):
            self.assertNotIn("private failure", self.snapshot(path, status=2)["error"])
        self.assertEqual(set(self.root.iterdir()), before)

    def restart_channel(self, bucket="private"):
        self.db.close()
        self.db = Journal(self.root / "state", lambda: self.now.timestamp())
        self.addCleanup(self.db.close)
        self.budget = Budget(self.db)
        self.channel = Channel(
            self.job, self.root, self.root,
            PrivateStore(self.storage, bucket, self.job, journal=self.db, clock=self.db.clock),
        )

    def test_restart_retries_worker_files_and_late_uploads(self):
        from datetime import timedelta

        delete = self.storage.delete_object

        def interrupted(Key, **kwargs):
            if Key.endswith("/task"):
                raise OSError("private-key")
            delete(Key, **kwargs)

        with patch.object(self.storage, "delete_object", interrupted), self.assertRaisesRegex(
            OSError, "^Unconfirmed worker file cleanup$"
        ):
            self.execute(self.salad)
        self.assertIsNone(self.active)
        self.assertEqual(self.storage.frames, [1, 2001])
        files = [key for key in self.storage.items if "/workers/" in key]
        self.assertEqual(len(files), 1)
        self.assertTrue(files[0].endswith("/task"))
        self.restart_channel("other")
        with patch.object(self.storage, "delete_object") as wrong, self.assertRaisesRegex(ValueError, "bucket"):
            self.execute(self.salad)
        wrong.assert_not_called()
        self.restart_channel()
        with patch.object(self.storage, "delete_object", interrupted), self.assertRaisesRegex(OSError, "count=1"):
            self.execute(self.salad)
        keys = [params["Key"] for params in self.storage.links.values() if "/attempts/" in params["Key"]]
        self.assertEqual(len(keys), 4)
        for key in keys:
            self.storage.items[key] = b"late write"
        self.storage.items["unrelated"] = b"keep"
        self.now += timedelta(seconds=659)
        self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
        self.assertNotIn(files[0], self.storage.items)
        self.assertTrue(all(k in self.storage.items for k in keys))
        self.assertIsNone(self.db.db.execute("SELECT 1 FROM channel_cleanup").fetchone())
        self.now += timedelta(seconds=1)
        self.restart_channel()
        with patch.object(self.storage, "head_object", side_effect=OSError("private-key")), self.assertRaisesRegex(
            OSError, "transfer errors=4"
        ):
            self.execute(self.salad)
        self.storage.items[keys[0]] = b"delayed completion"
        self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
        self.assertEqual(self.channel.recover()["sweep"], {"pending": 0, "verified": 4})
        self.assertTrue(all(k not in self.storage.items for k in keys))
        self.assertEqual(self.storage.items["unrelated"], b"keep")
        self.assertTrue(any("/assets/" in k for k in self.storage.items))
        self.assertEqual(len(self.created), 1)
        self.assertEqual(self.storage.frames, [1, 2001])

    def test_partial_worker_setup_is_recorded_before_first_write(self):
        def fail(*args, **kwargs):
            self.assertIsNotNone(self.db.db.execute("SELECT 1 FROM channel_cleanup").fetchone())
            raise OSError("private-key")

        with patch.object(self.channel, "_write", fail), patch.object(
            self.channel, "clear", side_effect=OSError("interrupted")
        ), self.assertRaisesRegex(OSError, "interrupted"):
            self.execute(self.vast)
        self.restart_channel()
        with patch.object(self.storage, "head_object", return_value={}), self.assertRaisesRegex(OSError, "count=1"):
            self.execute(self.vast)
        self.assertFalse(self.created)
        self.assertEqual(self.channel.recover()["channels"], 1)
        self.assertEqual(self.channel.recover()["channels"], 0)

    def test_legacy_snapshot_without_channel_cleanup(self):
        self.db.db.execute("DROP TABLE channel_cleanup")
        path = self.root / "legacy.sqlite"
        self.assertEqual(self.snapshot(path)["sha256"], digest(path))
        self.restart_channel()
        self.assertEqual(self.channel.recover()["channels"], 0)

    def test_expired_input_signature_is_not_returned(self):
        from datetime import timedelta

        def late(*args, **kwargs):
            self.now += timedelta(seconds=600)
            return "https://private.invalid/expired"

        with patch.object(self.storage, "generate_presigned_url", late), self.assertRaises(TimeoutError):
            self.execute(self.vast)
        self.assertFalse(self.created)
        self.assertFalse(any("/workers/" in k for k in self.storage.items))

    def test_endpoint_binding_precedes_storage(self):
        storage, config = self.fake_r2()
        with patch.object(storage, "head_object", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.channel.store.stage(self.root)
        recorded = self.db.db.execute("SELECT endpoint_hash FROM storage_endpoints").fetchone()[0]
        self.assertEqual(recorded, hashlib.sha256(config["endpoint_url"].encode()).hexdigest())
        self.restart_channel()
        storage.meta.endpoint_url = "https://other.invalid"
        with patch.object(storage, "head_object") as head, self.assertRaisesRegex(ValueError, "endpoint mismatch"):
            self.channel.store.stage(self.root)
        head.assert_not_called()
        self.assertFalse(storage.items)

    def test_wrong_endpoint_after_restart(self):
        storage, config = self.fake_r2()
        self.execute(self.salad)
        self.restart_channel()
        self.assertTrue(self.recovery_cli()["endpoint_verified"])
        self.assertIn("error", self.recovery_cli(account="b" * 32, code=2))
        with patch.object(storage, "delete_object") as delete:
            for endpoint in ("https://other.invalid", None, "http://insecure.invalid"):
                storage.meta.endpoint_url = endpoint
                with self.assertRaises(ValueError):
                    self.channel.store.sweep_revoked()
                with self.assertRaises(ValueError):
                    self.execute(self.salad)
            delete.assert_not_called()
        storage.meta.endpoint_url = config["endpoint_url"]
        self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
        self.assertEqual(len(self.created), 1)

    def test_no_automatic_legacy_binding(self):
        self.execute(self.vast)
        self.db.db.execute("DROP TABLE storage_endpoints")
        self.assertFalse(self.recovery_cli()["endpoint_verified"])
        self.restart_channel()
        storage, _ = self.fake_r2()
        with patch.object(storage, "delete_object") as delete:
            with self.assertRaisesRegex(ValueError, "Legacy transfers"):
                self.execute(self.vast)
            delete.assert_not_called()
        self.assertFalse(self.db.db.execute("SELECT 1 FROM storage_endpoints").fetchone())
        self.assertFalse(self.recovery_cli()["endpoint_verified"])

    def test_binding_rollback_and_competing_controller(self):
        from blender_storage import check_endpoint

        _, config = self.fake_r2()
        with self.assertRaises(InterruptedError):
            with self.db.transaction():
                self.channel.store.check_placement(bind=True)
                raise InterruptedError()
        self.assertFalse(self.db.db.execute("SELECT 1 FROM storage_endpoints").fetchone())
        self.channel.store.stage(self.root)
        second = Journal(self.root / "state")
        self.addCleanup(second.close)
        with self.assertRaisesRegex(ValueError, "endpoint mismatch"), second.transaction():
            check_endpoint(second, self.key, self.channel.store.bucket_hash, "https://other.invalid", bind=True)
        self.assertTrue(check_endpoint(second, self.key, self.channel.store.bucket_hash, config["endpoint_url"]))

    def recovery_cli(self, approval=None, *, code=0, wait=0, sweep=False, account="a" * 32, bucket="private"):
        import argparse
        from blender_batch import add_parser, main

        parser = argparse.ArgumentParser()
        add_parser(parser.add_subparsers())
        scope = self.root / "scope.json"
        scope.write_text(json.dumps(dict(job=self.key, account_id=account, bucket_name=bucket)))
        scope.chmod(0o600)
        args = ["batch", "recover-transfers", self.key, "--journal", str(self.root / "state"),
                "--scope-file", str(scope), "--wait-seconds", str(wait)]
        if sweep:
            args.append("--sweep-only")
        if approval is not None:
            args += ["--approve-recovery", approval]
        with patch("builtins.print") as output:
            self.assertEqual(main(parser.parse_args(args)), code, output.call_args)
        printed = output.call_args.args[0]
        for field in ("private", self.key, str(self.root), account, "studio-"):
            self.assertNotIn(field, printed)
        return json.loads(printed)

    def fake_r2(self):
        account = "a" * 32
        endpoint = "https://" + account + ".r2.cloudflarestorage.com"
        self.storage.meta = Mock(endpoint_url=endpoint)
        self.storage.close = Mock()
        return self.storage, dict(account_id=account, endpoint_url=endpoint, bucket_name="private")

    def test_external_sweep_after_controller_exit(self):
        import subprocess

        self.fake_r2()
        self.execute(self.salad)
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=0")
        plan = self.recovery_cli(sweep=True)
        self.db.close()
        # Separate scheduler invocations share only the journal and private scope.
        runner = """
import sys
from unittest.mock import patch
from test_blender_market import MemoryStore
import blender_render

store = MemoryStore()
endpoint = "https://" + "a"*32 + ".r2.cloudflarestorage.com"
config = dict(account_id="a"*32, bucket_name="private", endpoint_url=endpoint)
from types import SimpleNamespace
store.meta = SimpleNamespace(endpoint_url=endpoint)
store.close = lambda: None
with patch("file_transfer.get_r2_client", return_value=(store, config)) as get_client:
    expected_calls = int(sys.argv.pop(1))
    try:
        blender_render.main()
    finally:
        if get_client.call_count != expected_calls:
            raise AssertionError("Unexpected client count")
"""
        for count in (1, 0):
            proc = subprocess.run(
                [sys.executable, "-c", runner, str(count), "batch", "recover-transfers",
                 self.key, "--journal", str(self.root / "state"), "--scope-file", str(self.root / "scope.json"),
                 "--sweep-only", "--approve-recovery", plan["approval"]],
                capture_output=True, text=True, timeout=30, cwd=Path(__file__).resolve().parent,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["sweep"], {"pending": 0, "verified": 4 * count})
        check = Journal(self.root / "state", readonly=True)
        self.addCleanup(check.close)
        self.assertEqual(check.outstanding_buckets(self.key), set())

    @patch("file_transfer.get_r2_client")
    def test_scheduled_sweep_waits_and_refuses_changed_work(self, client):
        self.fake_r2()
        self.execute(self.salad)
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=9999999999.2")
        plan = self.recovery_cli(sweep=True)
        self.assertEqual(plan["run_after_unix"], 10000000000)
        digest = plan["approval"]
        early = self.recovery_cli(digest, sweep=True, code=2)
        self.assertEqual(early["sweep"], {"pending": 4, "verified": 0})
        self.assertIn("error", self.recovery_cli(digest, code=2))
        self.assertIn("error", self.recovery_cli(self.recovery_cli()["approval"], sweep=True, code=2))
        self.assertIn("error", self.recovery_cli(sweep=True, wait=1, code=2))
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=0")
        self.assertIn("error", self.recovery_cli(digest, sweep=True, code=2))
        self.db.db.execute("DELETE FROM storage_endpoints")
        self.assertIn("error", self.recovery_cli(sweep=True, code=2))
        client.assert_not_called()

    @patch("file_transfer.get_r2_client")
    def test_scheduled_sweep_retries_only_failed_keys(self, client):
        client.return_value = self.fake_r2()
        self.execute(self.vast)
        self.session.reset_mock()
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=0")
        digest = self.recovery_cli(sweep=True)["approval"]
        with patch.object(self.storage, "delete_object", side_effect=[OSError(), None, None, None]):
            self.assertIn("error", self.recovery_cli(digest, sweep=True, code=2))
        with patch.object(self.storage, "delete_object", wraps=self.storage.delete_object) as delete:
            result = self.recovery_cli(digest, sweep=True)
            self.assertEqual(result["sweep"], {"pending": 0, "verified": 1})
            self.assertEqual(delete.call_count, 1)
        client.reset_mock()
        result = self.recovery_cli(digest, sweep=True)
        self.assertEqual(result["sweep"], {"pending": 0, "verified": 0})
        client.assert_not_called()
        self.session.request.assert_not_called()

    @patch("file_transfer.get_r2_client")
    def test_scheduled_sweep_refuses_uncollected_output(self, client):
        self.fake_r2()
        self.channel.store.stage(self.root)
        lease = self.db.claim(self.key, "interrupted")[0]
        self.channel.queue.issue(lease, hashlib.sha256(self.storage.png).hexdigest(), len(self.storage.png))
        self.assertIn("error", self.recovery_cli(sweep=True, code=2))
        client.assert_not_called()

    @patch("file_transfer.get_r2_client")
    def test_preview_and_recover_transfers(self, client):
        self.execute(self.salad)
        self.session.reset_mock()
        before = dict(self.storage.items)
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=0")
        plan = self.recovery_cli()
        self.assertEqual(plan["revoked"], 4)
        self.assertTrue(plan["preview"])
        client.assert_not_called()
        client.return_value = self.fake_r2()
        with patch.object(self.storage, "delete_object", wraps=self.storage.delete_object) as delete:
            result = self.recovery_cli(plan["approval"])
            self.assertEqual(result["sweep"], {"pending": 0, "verified": 4})
            self.assertTrue(result["ok"])
            self.assertEqual(delete.call_count, 4)
            self.assertTrue(all("/attempts/" in call.kwargs["Key"] for call in delete.call_args_list))
        self.assertEqual(self.storage.items, before)
        self.storage.close.assert_called_once()
        self.session.request.assert_not_called()

    @patch("file_transfer.get_r2_client")
    def test_recover_cli_accepts_interrupted_delivery(self, client):
        client.return_value = self.fake_r2()
        lease = self.db.claim(self.key, "interrupted")[0]
        self.channel.queue.issue(lease, hashlib.sha256(self.storage.png).hexdigest(), len(self.storage.png))
        self.db.db.execute("UPDATE attempts SET expires=9999999999 WHERE token=?", (lease.token,))
        key = self.channel.store._attempt_key(lease.token)
        self.storage.items[key] = self.storage.png
        plan = self.recovery_cli()
        self.assertEqual(plan["outputs"], 1)
        result = self.recovery_cli(plan["approval"], code=2)
        self.assertEqual(result["transfers"]["accepted"], 1)
        self.assertEqual(result["sweep"]["pending"], 1)
        self.assertEqual(self.db.status(self.key)["counts"]["COMPLETED"], 1)
        self.assertNotIn(key, self.storage.items)
        self.assertFalse(self.created)

    @patch("file_transfer.get_r2_client")
    def test_transfer_scope_and_changes(self, client):
        self.execute(self.vast)
        digest = self.recovery_cli()["approval"]
        self.recovery_cli(digest, account="b" * 32, code=2)
        self.recovery_cli(digest, wait=660, code=2)
        self.recovery_cli(bucket="other", code=2)
        self.recovery_cli(wait=661, code=2)
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=sweep_after+1")
        self.recovery_cli(digest, code=2)
        self.db.db.execute("UPDATE workers SET state='CLEANUP_REQUIRED'")
        self.recovery_cli(code=2)
        client.assert_not_called()

    @patch("file_transfer.get_r2_client")
    def test_transfer_rejects_wrong_endpoint_or_bucket(self, client):
        self.execute(self.vast)
        digest = self.recovery_cli()["approval"]
        with patch.object(self.storage, "delete_object") as delete:
            for field in ("bucket_name", "account_id", "endpoint_url", "client"):
                storage, config = self.fake_r2()
                if field == "client":
                    storage.meta.endpoint_url = "https://private.invalid"
                else:
                    config[field] = "private-wrong"
                client.return_value = storage, config
                self.assertIn("error", self.recovery_cli(digest, code=2))
            delete.assert_not_called()

    @patch("file_transfer.get_r2_client")
    def test_transfer_pending_and_restart(self, client):
        self.execute(self.salad)
        client.return_value = self.fake_r2()
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=9999999999")
        result = self.recovery_cli(self.recovery_cli()["approval"], code=2)
        self.assertEqual(result["sweep"]["pending"], 4)
        self.db.db.execute("UPDATE revoked_outputs SET sweep_after=0")
        digest = self.recovery_cli()["approval"]
        with patch.object(self.storage, "delete_object", side_effect=OSError("private")):
            self.assertIn("error", self.recovery_cli(digest, code=2))
        self.assertTrue(self.recovery_cli(digest)["ok"])

    def test_cleanup_only_wait_survives_interruption(self):
        from datetime import timedelta

        from blender_channel import recover_transfers

        self.execute(self.salad)
        self.session.reset_mock()
        with self.assertRaises(KeyboardInterrupt):
            recover_transfers(self.channel, wait_seconds=660, sleep=Mock(side_effect=KeyboardInterrupt))
        self.restart_channel()

        def advance(seconds):
            with self.assertRaisesRegex(RuntimeError, "Already busy"):
                recover_transfers(self.channel)
            self.assertFalse(self.db.db.in_transaction)
            self.now += timedelta(seconds=seconds)

        result = recover_transfers(self.channel, wait_seconds=60, sleep=advance)
        self.assertEqual(result["sweep"], {"pending": 4, "verified": 0})
        result = recover_transfers(self.channel, wait_seconds=660, sleep=advance)
        self.assertEqual(result["sweep"], {"pending": 0, "verified": 4})
        self.assertEqual(self.now.minute, 31)
        self.session.request.assert_not_called()
        for invalid in (-1, 661, True, 1.5):
            with self.assertRaises(ValueError):
                recover_transfers(self.channel, wait_seconds=invalid)

    def test_cleanup_only_refuses_unresolved_rental(self):
        from blender_channel import recover_transfers

        self.fail_delete = True
        with self.assertRaises(CatalogError):
            self.execute(self.vast)
        with patch.object(self.storage, "delete_object") as delete, self.assertRaisesRegex(ValueError, "open workers"):
            recover_transfers(self.channel)
        delete.assert_not_called()

    def test_scoped_cleanup_of_mixed_buckets_before_dispatch(self):
        from datetime import timedelta

        from blender_channel import recover_transfers

        self.execute(self.salad)
        self.now += timedelta(seconds=661)
        # A previous controller used another bucket for a second attempt.
        row = self.db.db.execute("SELECT token FROM revoked_outputs LIMIT 1").fetchone()
        other = MemoryStore()
        store = PrivateStore(other, "second", self.job, journal=self.db, clock=self.db.clock)
        self.db.db.execute("UPDATE revoked_outputs SET bucket_hash=? WHERE token=?", (store.bucket_hash, row[0]))
        other_key = store._attempt_key(row[0])
        other.items[other_key] = b"late"
        self.storage.items[other_key] = b"unrelated"
        with self.assertRaisesRegex(ValueError, "bucket"):
            self.execute(self.salad)
        unknown = Channel(self.job, self.root, self.root, PrivateStore(
            other, "unknown", self.job, journal=self.db, clock=self.db.clock,
        ))
        with self.assertRaisesRegex(ValueError, "bucket"):
            recover_transfers(unknown, bucket_only=True)
        result = recover_transfers(self.channel, bucket_only=True)
        self.assertEqual(result["other_buckets_pending"], 1)
        self.assertEqual(result["sweep"]["verified"], 3)
        self.assertIn(other_key, other.items)
        with self.assertRaisesRegex(ValueError, "bucket"):
            self.execute(self.salad)
        second = Channel(self.job, self.root, self.root, store)
        result = recover_transfers(second, bucket_only=True)
        self.assertEqual(result["other_buckets_pending"], 0)
        self.assertNotIn(other_key, other.items)
        self.assertEqual(self.storage.items[other_key], b"unrelated")
        self.restart_channel()
        with patch.object(self.storage, "delete_object") as delete:
            self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
            delete.assert_not_called()
        self.assertEqual(len(self.created), 1)

    def test_failed_repeat_audit_invalidates_only_unconfirmed_keys(self):
        from datetime import timedelta

        from blender_channel import recover_transfers

        self.execute(self.vast)
        self.now += timedelta(seconds=660)
        self.assertEqual(recover_transfers(self.channel)["sweep"]["verified"], 4)
        head = self.storage.head_object
        failed = []

        def error_once(Key, **kwargs):
            if not failed:
                failed.append(Key)
                raise OSError("private")
            return head(Key, **kwargs)

        with patch.object(self.storage, "head_object", error_once), self.assertRaisesRegex(OSError, "errors=1"):
            recover_transfers(self.channel)
        self.restart_channel()
        with patch.object(self.storage, "delete_object", wraps=self.storage.delete_object) as delete:
            self.execute(self.vast)
            self.execute(self.vast)
            delete.assert_called_once_with(Bucket="private", Key=failed[0])
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM revoked_outputs").fetchone()[0], 4)
        self.assertEqual(recover_transfers(self.channel)["sweep"]["verified"], 4)

    def test_scoped_cleanup_isolates_pending_uploads_and_staged_files(self):
        from datetime import timedelta

        from blender_channel import recover_transfers

        other = MemoryStore()
        second = Channel(self.job, self.root, self.root, PrivateStore(
            other, "second", self.job, journal=self.db, clock=self.db.clock,
        ))
        channels = (self.channel, second)
        leases = self.db.claim(self.key, "interrupted")
        groups = []
        for i, (channel, lease) in enumerate(zip(channels, leases, strict=True)):
            name = f"studio-{i:016x}"
            store = channel.store
            data = self.storage.png
            channel.queue.issue(lease, hashlib.sha256(data).hexdigest(), len(data))
            self.db.db.execute(
                "INSERT INTO workers(id,job,state,reserved) VALUES(?,?,'CLOSED',1)", (name, self.key)
            )
            self.db.db.execute("INSERT INTO channel_cleanup VALUES(?,?)", (name, store.bucket_hash))
            keys = [store._attempt_key(lease.token)]
            keys.extend(f"{store.prefix}/workers/{name}/{kind}" for kind in ("task", "inputs", "code"))
            groups.append(keys)
            for key in keys:
                channel.client.items[key] = data
                channels[1 - i].client.items[key] = b"unrelated"
        with patch.object(other, "delete_object") as delete, patch.object(other, "get_object") as fetch:
            first = recover_transfers(self.channel, bucket_only=True)
            self.assertEqual(first["transfers"]["accepted"], 1)
            self.assertEqual(first["channels"], 1)
            self.assertEqual(first["other_buckets_pending"], 1)
            self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM queue_outputs WHERE cleaned=0").fetchone()[0], 1)
            self.assertTrue(all(k in other.items for k in groups[1]))
            delete.assert_not_called()
            fetch.assert_not_called()
        result = recover_transfers(second, bucket_only=True)
        self.assertEqual(result["transfers"]["accepted"], 1)
        self.assertEqual(result["channels"], 1)
        self.assertEqual(self.db.status(self.key)["outstanding"], 0)
        self.now += timedelta(seconds=660)
        for i, channel in enumerate(channels):
            result = recover_transfers(channel, bucket_only=True)
            self.assertEqual(result["other_buckets_pending"], 1 - i)
            self.assertTrue(all(k not in channel.client.items for k in groups[i]))
            self.assertTrue(all(channel.client.items[k] == b"unrelated" for k in groups[1 - i]))
        self.assertEqual(self.execute(self.salad)["state"], "COMPLETED")
        self.assertFalse(self.created)
