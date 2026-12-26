"""Release evidence for the public Blender trials. No accounts or network required."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))

import blender_render
from blender_batch import prepare
from blender_dispatch import assemble, reference_run
from blender_session import Worker
from blender_state import Journal
from test_blender_batch import config, tiny_spec

RESULTS = Path(__file__).resolve().parents[2] / "docs/projects/cloud-rendering/benchmarks/results"


def write_scene(spec):
    # Keep six frames but allow a full second for integrated loudness QC.
    scene = tiny_spec()
    scene["fps"] = 6
    for shot in scene["shots"]:
        shot["dur"] = 0.5
    scene["score"] = [{"from": 0, "to": 1, "mood": "calm"}]
    spec.write_text(json.dumps(scene))


class ScaleEvidenceTests(unittest.TestCase):
    def test_hosted_queue_failures_keep_cost_without_a_frame_rate(self):
        data = json.loads((RESULTS / "hosted-salad.json").read_text())
        prior = json.loads((RESULTS / "supervised-salad.json").read_text())
        for key in ("blend_sha256", "image_sha256"):
            self.assertEqual(data[key], prior[key])
        self.assertEqual(data["valid_frames"], 0)
        self.assertFalse(data["prediction_eligible"])
        self.assertIsNone(data["effective_cost_per_valid_frame_usd"])
        self.assertIsNone(data["settled_usd"])
        first, second = data["runs"]
        self.assertEqual([first["state"], second["state"]], ["CANCELLED", "FAILED"])
        self.assertFalse(first["group_delete_ack"])
        self.assertTrue(second["group_delete_ack"])
        self.assertEqual(second["job_events"], ["created", "cancelled"])
        estimate = 0
        for run in data["runs"]:
            self.assertLessEqual(run["hourly_usd"], data["rate_cap_usd_h"])
            self.assertLessEqual(run["reserved_to_close_s"], data["worker_limit_s"])
            cost = run["reserved_to_close_s"] * run["hourly_usd"] / 3600
            self.assertAlmostEqual(run["estimated_compute_usd"], cost, places=7)
            estimate += cost
        self.assertAlmostEqual(data["estimated_compute_usd"], estimate, places=7)
        self.assertAlmostEqual(data["reserved_usd"], first["reserved_usd"] + second["reserved_usd"])

    def test_sdk_readiness_alone_is_not_delivery(self):
        data = json.loads((RESULTS / "hosted-diagnostics.json").read_text())
        previous = json.loads((RESULTS / "hosted-salad.json").read_text())
        for key in ("blend_sha256", "image_sha256", "sdk_binary_sha256", "frame"):
            self.assertEqual(data[key], previous[key])
        self.assertIn("salad_sdk ready", data["stages"])
        run, = data["runs"]
        self.assertTrue(run["group_connection_matched"])
        self.assertEqual(run["queue_detail_group_counts"], [0, 0, 0])
        self.assertEqual(run["queue_list_group_count"], 0)
        self.assertEqual(run["job_events"], ["created", "cancelled"])
        self.assertTrue(run["group_delete_ack"])
        self.assertEqual(run["state"], "FAILED")
        self.assertFalse(run["replay_confirmed"])
        self.assertEqual(data["valid_frames"], 0)
        self.assertFalse(data["prediction_eligible"])
        self.assertIsNone(data["effective_cost_per_valid_frame_usd"])
        self.assertIsNone(data["settled_usd"])
        cost = run["reserved_to_close_s"] * run["hourly_usd"] / 3600
        self.assertAlmostEqual(data["estimated_compute_usd"], cost, places=7)
        self.assertAlmostEqual(data["reserved_usd"] + previous["reserved_usd"], 0.36)

    def test_supervised_salad_evidence(self):
        data = json.loads((RESULTS / "supervised-salad.json").read_text())
        prior = json.loads((RESULTS / "scale-ten.json").read_text())
        self.assertEqual(data["picture_hash"], prior["picture_hash"])
        inputs = prior["inputs"]
        self.assertEqual(data["scene_sha256"], inputs["source_sha256"])
        self.assertEqual(data["blend_sha256"], inputs["files"]["scene.blend"])
        self.assertEqual(data["image_sha256"], inputs["image_sha256"])
        self.assertEqual(data["blender_build"], inputs["blender_build"])
        self.assertEqual([frame["frame"] for frame in data["frames"]], [49, 181, 334])
        self.assertEqual(data["workers_closed"], 1)
        self.assertEqual(data["retries"], 0)
        self.assertFalse(data["prediction_eligible"])
        self.assertIsNone(data["settled_usd"])
        self.assertIsNone(data["effective_cost_per_valid_frame_usd"])
        for frame in data["frames"]:
            self.assertRegex(frame["sha256"], "^[a-f0-9]{64}$")
            for source in ("metal", "prior_salad"):
                self.assertTrue(frame[source]["passes_numeric_gate"])
                self.assertGreaterEqual(frame[source]["ssim"], 0.999)
                self.assertLessEqual(max(frame[source]["mae"]), 1)
        minimum = data["startup_to_lease_s"] + sum(f["delivery_s"] for f in data["frames"]) + data["teardown_s"]
        self.assertLessEqual(minimum, data["cli_to_job_complete_s"])
        self.assertLessEqual(data["hourly_usd"], data["rate_cap_usd_h"])
        estimate = data["reserved_to_close_s"] * data["hourly_usd"] / 3600
        self.assertAlmostEqual(data["estimated_compute_usd"], estimate, places=7)
        self.assertAlmostEqual(data["estimated_compute_per_valid_frame_usd"], estimate / 3, places=7)
        hold = data["worker_limit_s"] * data["rate_cap_usd_h"] / 3600 + data["ancillary_hold_usd"]
        self.assertAlmostEqual(data["reserved_usd"], hold)
        self.assertLessEqual(hold, data["approval_usd"])

    def test_modal_cost_includes_failed_attempt(self):
        from decimal import Decimal

        pilot = json.loads((RESULTS / "fireside-1080.json").read_text(), parse_float=Decimal)
        runs = [r for r in pilot["runs"] if r["provider"] == "modal"]
        self.assertEqual([r["valid"] for r in runs], [0, 3])
        for run in runs:
            report = run["metered_report"]
            amounts = report["resource_usd"]
            self.assertEqual(set(amounts), {"CPU", "Memory", run["gpu"]})
            self.assertFalse(report["separate_transfer_line"])
            self.assertEqual(sum(map(Decimal, amounts.values())), run["posted_usd"])
        comparison = pilot["comparison"]["modal"]
        total = sum(r["posted_usd"] for r in runs)
        self.assertEqual(total, comparison["usd"])
        self.assertAlmostEqual(total / 3, comparison["usd_per_valid"], places=15)

    def test_scale_coverage_cost_and_overlap(self):
        sparse = json.loads((RESULTS / "finalists-1080.json").read_text())["frames"]
        self.assertEqual(len(set(sparse)), 30)
        for name, count in (("scale-ten", 10), ("scale-vast", 4), ("scale-film", 14)):
            with self.subTest(name=name):
                run = json.loads((RESULTS / f"{name}.json").read_text())
                workers, frames, stats = run["workers"], run["frames"], run["stats"]
                self.assertFalse(run["prediction_eligible"])
                self.assertEqual(len(workers), count)
                self.assertEqual(stats["attempts"], len(frames) + len(run["failed_attempts"]))
                self.assertEqual(sorted(f["frame"] for f in frames),
                                 list(range(1, 349)) if name == "scale-film" else sorted(sparse))
                compared = [f for f in frames if "ssim" in f]
                self.assertEqual(sorted(f["frame"] for f in compared), sorted(sparse))
                for f in compared:
                    self.assertTrue(f["passes_numeric_gate"])
                    self.assertGreaterEqual(f["ssim"], 0.999)
                    self.assertLessEqual(max(f["mae"]), 1)
                counts = Counter(f["worker"] for f in frames)
                self.assertEqual(set(counts), set(range(count)))
                self.assertEqual([counts[i] for i in range(count)], stats["frames_per_worker"])
                total = 0
                for worker in workers:
                    quote = worker["quote"]
                    self.assertEqual(quote["currency"], "USD")
                    self.assertTrue(quote["retrieved"] and quote["source"])
                    total += (quote["gpu_usd_h"] + quote["extra_usd_h"]) * worker["through_closure_s"] / 3600
                self.assertAlmostEqual(total, stats["compute_model_usd"])
                self.assertAlmostEqual(total / len(frames), stats["usd_per_frame"])
                if name == "scale-film":
                    self.assertEqual(sum(counts[i] for i in range(10)), 281)
                    self.assertEqual(len(run["failed_attempts"]), 10)
                else:
                    first = [min((f for f in frames if f["worker"] == i), key=lambda f: f["start"])
                             for i in range(count)]
                    overlap = min(f["end"] for f in first) - max(f["start"] for f in first)
                    self.assertGreater(overlap, 0)
                    if name == "scale-ten":
                        self.assertAlmostEqual(overlap, 8.78, places=2)


@unittest.skipUnless(blender_render.installed_blender() and shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "Local Blender and FFmpeg required")
class ReleaseRecoveryTests(unittest.TestCase):
    def test_local_restarts_repair_and_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "job"
            spec = Path(tmp) / "spec.json"
            write_scene(spec)
            cfg = config()
            cfg["execution"].update(providers=[], regions=[], max_hourly_usd=0, budget_usd=0,
                                    project_budget_usd=0, batch_size=1, max_retries=3)
            job = prepare(spec, root, cfg)
            state = root / "state.db"
            render = Worker.render
            faults = {2: BrokenPipeError, 3: MemoryError, 4: TimeoutError, 5: ConnectionResetError}
            calls = Counter()

            def interrupted(worker, msg):
                n = msg["frame"]
                calls[n] += 1
                if n in faults:
                    raise faults.pop(n)()
                return render(worker, msg)

            with patch.object(Worker, "render", interrupted):
                # Worker loss, OOM and timeout retire the last worker. A transfer
                # error retries in the fourth session without retiring that worker.
                for _ in range(3):
                    with closing(Journal(state)) as db, self.assertRaisesRegex(RuntimeError, "No healthy workers"):
                        reference_run(job, root, db)
                with closing(Journal(state)) as db:
                    self.assertEqual(reference_run(job, root, db)["valid"], 6)
                    self.assertFalse(faults)
                    outcomes = {r[0] for r in db.db.execute("SELECT outcome FROM attempts")}
                    self.assertEqual(outcomes, {"WORKER_LOST", "TIMEOUT", "OOM", "TRANSFER", "COMPLETED"})
                    before = dict(db.db.execute("SELECT number,digest FROM frames"))
                    prior = calls.copy()
                    original = root / "before-loss.png"
                    (root / "blobs" / before[2]).rename(original)
                with closing(Journal(state)) as db:
                    status = reference_run(job, root, db)
                    self.assertEqual((status["state"], status["valid"], status["active_workers"]),
                                     ("COMPLETED", 6, 0))
                    self.assertEqual(calls - prior, Counter(n for n, sha in before.items() if sha == before[2]))
                    after = dict(db.db.execute("SELECT number,digest FROM frames"))
                    for n, sha in before.items():
                        if sha != before[2]:
                            self.assertEqual(after[n], sha)
                    # PNG metadata can change between Blender sessions. Compare decoded pixels.
                    def pixels(path):
                        return subprocess.check_output([
                            "ffmpeg", "-nostdin", "-v", "error", "-i", path, "-pix_fmt", "rgb48le",
                            "-f", "rawvideo", "-",
                        ])

                    expected = pixels(original)
                    self.assertEqual(len(expected), 96 * 64 * 6)
                    self.assertTrue(expected == pixels(root / "blobs" / after[2]))
                    self.assertEqual(db.db.execute("SELECT count(*) FROM attempts WHERE ended IS NULL").fetchone()[0], 0)
                    film = assemble(db, job, root)
            with closing(Journal(root / "cancelled.db")) as db:
                key = db.submit(job)
                lease = db.claim(key, "cancelled")[0]
                db.cancel(key)
                with patch.object(Worker, "render") as stopped:
                    self.assertEqual(reference_run(job, root, db)["state"], "CANCELLED")
                    stopped.assert_not_called()
                with self.assertRaises(ValueError):
                    db.finish(lease, digest=before[1])
            info = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", film,
            ]))
            streams = {s["codec_type"]: s for s in info["streams"]}
            self.assertEqual(streams["video"]["nb_read_frames"], "6")
            self.assertEqual(streams["video"]["r_frame_rate"], "6/1")
            self.assertGreater(int(streams["audio"]["nb_read_frames"]), 0)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", film,
                            "-map", "0:v", "-map", "0:a", "-f", "null", "-"], check=True)

            qc = subprocess.run(
                [sys.executable, Path(blender_render.__file__).with_name("qc.py"),
                 "--project", tmp, "--render", film, "--json"],
                check=False, capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(qc.returncode, 0, qc.stdout + qc.stderr)
            report = json.loads(qc.stdout)
            self.assertEqual(report["errors"], 0)
            self.assertIsNotNone(report["render"]["lufs"])
            self.assertGreater(report["frames"]["sampled"], 0)


@unittest.skipUnless(blender_render.installed_blender() and shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "Local Blender and FFmpeg required")
class OperatorWorkflowTests(unittest.TestCase):
    """Use a fresh CLI process at each step. No provider configuration is needed."""

    def batch(self, *args, code=0):
        proc = subprocess.run(
            [sys.executable, str(Path(blender_render.__file__).resolve()), "batch", *args],
            text=True, capture_output=True, timeout=180,
        )
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def test_operator_workflow(self):
        from datetime import datetime, timedelta, timezone
        from test_blender_plan import quote

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "public job"
            spec, config_file = Path(tmp) / "spec.json", Path(tmp) / "config.json"
            write_scene(spec)
            cfg = config()
            cfg["execution"].update(providers=["salad", "vast"], sensitivity="public", regions=["ANY"],
                                    backends=["CUDA"], max_retries=1)
            config_file.write_text(json.dumps(cfg))
            prepared = self.batch("prepare", spec, "--config", config_file, "--out", root)
            job = Path(prepared["job"])
            original = job.read_bytes()
            now = datetime.now(timezone.utc)
            expires = (now + timedelta(minutes=15)).isoformat().replace("+00:00", "Z")
            offers = [quote(provider=p, backend="CUDA", region="ANY", bounded_extras=True,
                            retrieved=now.isoformat().replace("+00:00", "Z"), expires=expires)
                      for p in ("salad", "vast")]
            path = Path(tmp) / "offers.json"
            path.write_text(json.dumps(offers))
            plan = self.batch("plan", job, "--offers", path)
            self.assertTrue(plan["dry_run"])
            self.assertEqual(plan["picture_hash"], prepared["picture_hash"])
            self.assertEqual({plan["best"]["provider"], plan["fallback"]["provider"]}, {"salad", "vast"})
            for offer, scenario in zip(offers, ("recover", "cancel"), strict=True):
                path.write_text(json.dumps(offer))
                args = ("rehearse", job, "--offer", path, "--expires", expires,
                        "--ceiling-usd", "1", "--scenario", scenario)
                preview = self.batch(*args)
                result = self.batch(*args, "--approve-simulation", preview["request_sha256"])
                self.assertEqual(result["state"], "COMPLETED" if scenario == "recover" else "CANCELLED")
                self.assertEqual(result["active_workers"], 0)
            self.assertFalse((root / "reference.sqlite").exists())
            self.assertEqual(self.batch("reference", job)["valid"], 6)
            status = self.batch("status", job)
            self.assertEqual(status["state"], "COMPLETED")
            self.assertEqual(status["committed_usd"], 0)
            snapshot = Path(tmp) / "backup.sqlite"
            self.assertEqual(self.batch("snapshot", "--journal", root / "reference.sqlite",
                                        "--out", snapshot)["open_workers"], 0)
            self.assertEqual(self.batch("report", status["id"], "--journal", snapshot)["valid"], 6)

            # Remove one blob in this disposable fixture. Assembly must refuse before repair.
            next((root / "blobs").iterdir()).rename(Path(tmp) / "missing.png")
            self.assertIn("error", self.batch("assemble", job, code=2))
            self.assertFalse((root / "film.mp4").exists())
            self.assertEqual(self.batch("resume", job)["valid"], 6)
            self.assertIn("CORRUPT", [row["kind"] for row in self.batch("logs", job)])
            self.assertEqual(self.batch("report", job)["outstanding"], 0)
            film = self.batch("assemble", job)["output"]
            info = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", film,
            ]))
            streams = {s["codec_type"]: int(s["nb_read_frames"]) for s in info["streams"]}
            self.assertEqual(streams["video"], 6)
            self.assertGreater(streams["audio"], 0)
            self.assertEqual(job.read_bytes(), original)

            # Expire the original window before a second repair. Inspection still works.
            with closing(Journal(root / "reference.sqlite")) as db:
                db.db.execute("UPDATE jobs SET started=1")
                sha = db.db.execute("SELECT digest FROM frames WHERE number=1").fetchone()[0]
            (root / "blobs" / sha).rename(Path(tmp) / "expired.png")
            self.assertEqual(self.batch("resume", job, code=2)["state"], "FAILED")
            self.assertEqual(self.batch("reference", job, code=2)["state"], "FAILED")
            self.assertEqual(self.batch("status", job)["state"], "FAILED")
