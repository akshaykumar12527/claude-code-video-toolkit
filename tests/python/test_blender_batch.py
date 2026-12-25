"""Small offline compiler and worker proof, no cloud key required."""

from contextlib import contextmanager
import json
import shutil
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from test_blender_job import fixture, RenderJob
from blender_batch import worker_session, request, prepare, PodRental
from blender_session import Local
import blender_render
from PIL import Image


def config():
    args = fixture()
    return dict(
        project="offline",
        execution=args["execution"],
        toolkit_revision="test",
        image_sha256="b" * 64,
        independence="independent",
    )


def tiny_spec():
    return dict(
        fps=24,
        resolution="96x64",
        engine="cycles",
        samples=80,
        cast=[dict(id="dev")],
        shots=[dict(id="wide", dur=0.125, type="wide"), dict(id="face", dur=0.125, type="closeup")],
    )


@unittest.skipUnless(blender_render.installed_blender(), "Blender required")
class LocalReferenceTests(unittest.TestCase):
    def test_prepare_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "spec.json"
            src.write_text(json.dumps({**tiny_spec(), "transparent": True}))
            root = Path(tmp) / "job"
            job = prepare(src, root, config())
            self.assertTrue((root / "still_points.json").is_file())
            self.assertFalse((root / "silent.mp4").exists())
            with worker_session(job, root, root, Local(), time.monotonic() + 120, reference=True) as worker:
                with self.assertRaisesRegex(ValueError, "CPU"):
                    worker.render(request(job, 1))
                for n, camera in [(5, "face"), (1, "wide"), (5, "face")]:
                    msg = request(job, n, local_reference=True)
                    data = worker.render(msg)
                    self.assertEqual((data["camera"], data["samples"], data["denoise"]), (camera, 80, True))
                    with Image.open(data["path"]) as img:
                        self.assertEqual((img.mode, img.size), ("RGBA", (96, 64)))
                        img.load()
                for key, value in (("seed", 7), ("expected_camera", "wide"), ("build", "bad")):
                    with self.assertRaises(ValueError):
                        worker.render({**msg, key: value})
                msg["settings"]["motion_blur"] = not msg["settings"]["motion_blur"]
                with self.assertRaises(ValueError):
                    worker.render(msg)


class RentalTests(unittest.TestCase):
    def test_lifecycle(self):
        args = fixture()
        args["execution"]["gpu"] = "4090"
        job = RenderJob.resolve(**args, frames=[1])
        options = SimpleNamespace(
            gpu="4090",
            authorize_spend=True,
            temporary_key=True,
            image="example@sha256:" + "b" * 64,
            **{
                k: args["execution"][k]
                for k in ("max_seconds", "max_hourly_usd", "budget_usd", "project_budget_usd")
            },
            provision_timeout=120,
        )
        events = []

        @contextmanager
        def lease(*args, batch):
            batch.allocated("pod")
            events.append("allocate")
            try:
                yield Mock()
            finally:
                events.append("delete")

        with (
            patch("blender_pod.lease", lease),
            patch("blender_batch.Worker") as worker,
            patch("blender_batch.preflight") as inspect_job,
            patch("blender_pod.pods", return_value=[]),
            patch(
                "blender_batch.read", return_value=[dict(name="studio-one", id="pod", status="terminated")]
            ),
        ):
            proc = worker.return_value
            proc.start.return_value = dict(
                blender="5.3.0", build="02f0899d78e3", device="OPTIX configured: 4090"
            )
            budget = Mock()
            budget.reserve.return_value = "studio-one"
            budget.journal.load.return_value = job
            budget.journal.clock.return_value = 0
            budget.journal.db.execute.return_value.fetchone.side_effect = [(600,), dict(handle="pod")] * 3
            approval = SimpleNamespace(provider="runpod", region="EU")
            offer = dict(gpu="4090", backend="OPTIX", extra_usd_h=0.01)
            rental = PodRental(options, Path("."), Path("."), budget, approval, offer)
            inspect_job.side_effect = ValueError("settings changed")
            with self.assertRaisesRegex(ValueError, "settings changed"), rental.open(job):
                pass
            budget.reserve.assert_not_called()
            inspect_job.side_effect = None
            with rental.open(job) as handle:
                handle.render(request(job, 1))
            self.assertEqual(events, ["allocate", "delete"])
            proc.render.assert_called_once()
            proc.close.assert_called_once()
            proc.start.return_value["device"] = "CPU"
            with self.assertRaises(ValueError), rental.open(job):
                pass
            proc.start.side_effect = TimeoutError
            with self.assertRaises(TimeoutError), rental.open(job):
                pass
            self.assertEqual(events, ["allocate", "delete"] * 3)
            budget.journal.db.execute.return_value.fetchone.side_effect = [(600,), dict(handle=None)] * 2
            with patch("blender_pod.lease", side_effect=RuntimeError("quote")):
                with self.assertRaisesRegex(RuntimeError, "quote"), rental.open(job):
                    pass
            budget._release_unallocated.assert_called_once_with("studio-one", "NOT_SUBMITTED")

            def lost(*args, batch):
                batch.submitted = True
                raise TimeoutError()

            with patch("blender_pod.lease", lost):
                with self.assertRaises(TimeoutError), rental.open(job):
                    pass
            budget._release_unallocated.assert_called_once()
            budget.record.assert_called_with("studio-one", "CLEANUP_REQUIRED")
            options.max_seconds += 1
            with self.assertRaises(ValueError), rental.open(job):
                pass
            self.assertEqual(len(events), 6)


class DistributedTests(unittest.TestCase):
    def setUp(self):
        from blender_state import Journal
        from blender_storage import Outputs

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        args = fixture()
        args["settings"]["depth"] = 8
        args["checks"]["resolution"] = [64, 32]
        args["execution"].update(batch_size=2, max_retries=2, max_workers=10)
        self.job = RenderJob.resolve(**args, frames=list(range(1, 31)))
        self.db = Journal(self.root / "state.db")
        self.addCleanup(self.db.close)
        self.key = self.db.submit(self.job)
        self.outputs = Outputs(self.root, self.job)
        self.calls = []

    def frame(self, msg):
        n = msg["frame"]
        self.calls.append(n)
        path = self.root / f"{n}.png"
        Image.new("RGBA", (64, 32), (n, 0, 0, 255)).save(path)
        return dict(path=str(path), frame=n)

    def test_cancelled_reference_exit_codes(self):
        from blender_batch import main
        from blender_state import Journal

        path = self.root / "job.json"
        path.write_text(self.job.json_text)
        db = Journal(self.root / "reference.sqlite")
        self.addCleanup(db.close)
        db.submit(self.job)
        with patch("blender_dispatch.verify_tree"), patch("blender_dispatch.worker_session") as worker:
            for action, code in (("cancel", 0), ("resume", 2), ("reference", 2), ("status", 0), ("report", 0)):
                with self.subTest(action=action), patch("builtins.print") as output:
                    self.assertEqual(main(SimpleNamespace(action=action, job=path)), code)
                    self.assertEqual(json.loads(output.call_args.args[0])["state"], "CANCELLED")
            worker.assert_not_called()

    def test_ten_workers_with_failure(self):
        from blender_dispatch import dispatch
        import threading

        first = threading.Barrier(10, timeout=10)

        def run(msg):
            n = msg["frame"]
            if n <= 19 and n % 2 and n not in self.calls:
                first.wait()
                if n == 1:
                    self.calls.append(n)
                    raise BrokenPipeError()
                if n == 3:
                    self.calls.append(n)
                    raise MemoryError()
            return self.frame(msg)

        result = dispatch(self.db, self.job, self.outputs, [SimpleNamespace(render=run) for i in range(10)])
        self.assertEqual(result["state"], "FINALISING")
        self.assertEqual(result["counts"], {"COMPLETED": 30})
        self.assertEqual(result["retries"], 2)
        self.assertEqual(len(self.calls), 32)
        self.assertEqual(set(self.calls), set(range(1, 31)))

    def test_resume_after_worker_loss(self):
        from blender_dispatch import dispatch

        def crash(msg):
            if msg["frame"] == 2:
                raise BrokenPipeError()
            return self.frame(msg)

        with self.assertRaises(RuntimeError):
            dispatch(self.db, self.job, self.outputs, [SimpleNamespace(render=crash)])
        from blender_state import Journal
        from contextlib import closing

        with closing(Journal(self.root / "state.db")) as db:
            result = dispatch(db, self.job, self.outputs, [SimpleNamespace(render=self.frame)])
            self.assertEqual(result["outstanding"], 0)
            self.assertEqual(self.calls.count(1), 1)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class ControllerPlaybackTests(unittest.TestCase):
    def test_controller_hold_playback(self):
        self.check_playback([1, 3, 4, 6], [1, 1, 3, 4, 4, 6])

    def test_controller_variable_playback(self):
        self.check_playback([1, 2, 4], [1, 2, 2, 4, 4, 4], lengths=[1, 2, 3])

    def check_playback(self, poses, expected, lengths=None):
        import argparse
        from contextlib import closing, redirect_stdout
        import io
        import subprocess

        from blender_batch import add_parser, main
        from blender_dispatch import dispatch
        from blender_state import Journal
        from blender_storage import Outputs

        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "controller"
            store.mkdir()
            journal = store / "state.db"
            root = Path(tmp) / "job"
            root.mkdir()
            data = fixture()
            checks = data["checks"]
            checks.update(resolution=[96, 64], frames=6, alpha=False)
            checks["shots"][0]["frames"] = [1, 3]
            checks["shots"][1]["frames"] = [4, 6]
            data["settings"]["depth"] = 8
            job = RenderJob.resolve(**data, frames=poses)
            score = [{"from": 0, "to": 0.25, "mood": "calm"}]
            (root / "job.json").write_text(json.dumps(job.to_dict()))
            (root / "checks.json").write_text(json.dumps(checks))
            (root / "events.json").write_text(json.dumps(dict(events=[], score=score, duration=0.25)))
            (root / "still_points.json").write_text(json.dumps(dict(objects=[], shots={})))

            # Distinct grey levels make one misplaced frame visible even after lossy encoding.
            def swatch(msg):
                n = msg["frame"]
                path = store / f"{n}.png"
                Image.new("RGB", (96, 64), (36 * n,) * 3).save(path)
                return dict(path=str(path), frame=n)

            with closing(Journal(journal)) as db:
                key = db.submit(job)
                status = dispatch(db, job, Outputs(store, job), [SimpleNamespace(render=swatch)])
                self.assertEqual(status["state"], "FINALISING")
                db.complete(key)

            parser = argparse.ArgumentParser()
            add_parser(parser.add_subparsers())
            timing = ["--hold", "2"]
            if lengths is not None:
                path = store / "lengths.json"
                path.write_text(json.dumps(lengths))
                timing = ["--hold-lengths", str(path)]
            args = parser.parse_args(["batch", "assemble", str(root / "job.json"),
                                      "--journal", str(journal), *timing])
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(args), 0)
            film = Path(json.loads(output.getvalue())["output"])
            if lengths is not None:
                self.assertTrue(film.name.startswith("film-variable-"))
                for bad in (None, {}, [1, 3, 2]):
                    path.write_text(json.dumps(bad))
                    with redirect_stdout(io.StringIO()) as failure:
                        self.assertEqual(main(args), 2)
                    self.assertIn("error", json.loads(failure.getvalue()))
                self.assertEqual(list(root.resolve().glob("film*.mp4")), [film])
            raw = subprocess.check_output([
                "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", film, "-pix_fmt", "gray", "-f", "rawvideo", "-"
            ])
            size = 96 * 64
            self.assertEqual(len(raw), 6 * size)
            for i, pose in enumerate(expected):
                frame = raw[i * size:(i + 1) * size]
                self.assertAlmostEqual(sum(frame) / size, 36 * pose, delta=4, msg=f"frame {i + 1}")
            streams = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_streams", "-of", "json", film
            ]))["streams"]
            self.assertCountEqual([s["codec_type"] for s in streams], ["video", "audio"])
            for stream in streams:
                self.assertAlmostEqual(float(stream["duration"]), 0.25, delta=0.02)


@unittest.skipUnless(
    blender_render.installed_blender()
    and __import__("shutil").which("ffmpeg")
    and __import__("shutil").which("ffprobe"),
    "Blender and FFmpeg required",
)
class AssemblyTests(unittest.TestCase):
    def test_held_poses_across_cut(self):
        from contextlib import closing
        from blender_dispatch import assemble, reference_run
        from blender_state import Journal

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "spec.json"
            spec = tiny_spec()
            spec["score"] = [{"from": 0, "to": 0.25, "mood": "calm"}]
            src.write_text(json.dumps(spec))
            root = Path(tmp) / "job"
            local = config()
            local["frames"] = [1, 3, 4, 6]
            local["execution"].update(providers=[], regions=[], max_hourly_usd=0, budget_usd=0,
                                      project_budget_usd=0)
            job = prepare(src, root, local)
            with closing(Journal(root / "reference.sqlite")) as db:
                self.assertEqual(reference_run(job, root, db)["valid"], 4)
                with self.assertRaisesRegex(ValueError, "complete timeline"):
                    assemble(db, job, root)
                with self.assertRaisesRegex(ValueError, "film assembly"):
                    assemble(db, job, root, clips=True, hold=2)
                film = assemble(db, job, root, hold=2)
                self.assertEqual(film.name, "film-hold-2.mp4")
                with self.assertRaisesRegex(ValueError, "film assembly"):
                    assemble(db, job, root, clips=True, lengths=[2, 1, 2, 1])
                variable = assemble(db, job, root, lengths=[2, 1, 2, 1])
                self.assertEqual(variable.name, "film-variable.mp4")
                self.assertTrue(variable.is_file())
                import subprocess
                streams = json.loads(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-of", "json", film]
                ))["streams"]
                self.assertEqual({s["codec_type"] for s in streams}, {"audio", "video"})
                video = next(s for s in streams if s["codec_type"] == "video")
                self.assertEqual((video["nb_frames"], video["r_frame_rate"]), ("6", "24/1"))
                self.assertFalse((root / "film.mp4").exists())


    def test_real_animation_repair_and_audio(self):
        import subprocess
        from contextlib import closing
        from blender_dispatch import assemble, reference_run
        from blender_state import Journal

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "spec.json"
            spec = tiny_spec()
            spec["score"] = [{"from": 0, "to": 0.25, "mood": "calm"}]
            src.write_text(json.dumps(spec))
            root = Path(tmp) / "job"
            local = config()
            local["execution"].update(
                providers=[], regions=[], max_hourly_usd=0, budget_usd=0, project_budget_usd=0
            )
            job = prepare(src, root, local)
            with closing(Journal(root / "reference.sqlite")) as db:
                report = reference_run(job, root, db)
                self.assertEqual(report["valid"], 6)
                victim = db.db.execute("SELECT digest FROM frames WHERE number=2").fetchone()[0]
                (root / "blobs" / victim).unlink()
                report = reference_run(job, root, db)
                self.assertEqual(report["valid"], 6)
                self.assertGreaterEqual(report["retries"], 1)
                film = assemble(db, job, root)
                info = json.loads(
                    subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", film])
                )
                self.assertEqual({s["codec_type"] for s in info["streams"]}, {"video", "audio"})
                self.assertEqual(info["streams"][0]["r_frame_rate"], "24/1")
                clips = assemble(db, job, root, clips=True)
                self.assertTrue((clips / "clips.json").is_file())
                # Controller blobs live beside the shared journal, separate from job metadata.
                import argparse
                import io
                from contextlib import redirect_stdout
                from blender_batch import add_parser, main

                controller = Path(tmp) / "controller"
                controller.mkdir()
                journal = controller / "state.db"
                with closing(Journal(journal)) as saved:
                    db.db.backup(saved.db)
                (root / "blobs").rename(controller / "blobs")
                parser = argparse.ArgumentParser()
                add_parser(parser.add_subparsers())
                args = parser.parse_args(["batch", "assemble", str(root / "job.json"),
                                          "--journal", str(journal)])
                with closing(Journal(journal)) as saved, redirect_stdout(io.StringIO()):
                    saved.db.execute("UPDATE jobs SET state='RENDERING'")
                    self.assertEqual(main(args), 2)
                    saved.db.execute("UPDATE jobs SET state='COMPLETED'")
                    saved.db.execute(
                        "INSERT INTO workers(id,job,state,reserved) VALUES('open',?,'CLEANUP_REQUIRED',1)",
                        (job.to_dict()["id"],),
                    )
                    self.assertEqual(main(args), 2)
                    saved.db.execute("UPDATE workers SET state='CLOSED'")
                before = journal.read_bytes()

                def check_writer(*params, **kwargs):
                    import sqlite3

                    with closing(sqlite3.connect(journal, timeout=0)) as writer:
                        writer.execute("BEGIN EXCLUSIVE")
                        writer.rollback()
                    return assemble(*params, **kwargs)

                with (
                    redirect_stdout(io.StringIO()) as output,
                    patch("blender_dispatch.assemble", side_effect=check_writer),
                ):
                    self.assertEqual(main(args), 0)
                export = Path(json.loads(output.getvalue())["output"])
                self.assertNotEqual(export, film)
                streams = json.loads(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-of", "json", export]
                ))["streams"]
                self.assertEqual({s["codec_type"] for s in streams}, {"video", "audio"})
                self.assertEqual(next(s for s in streams if s["codec_type"] == "video")["nb_frames"], "6")
                with redirect_stdout(io.StringIO()):
                    altered = job.to_dict()
                    altered["project"] = "other"
                    (root / "job.json").write_text(json.dumps(altered))
                    self.assertEqual(main(args), 2)
                    (root / "job.json").write_text(job.json_text)
                    current = db.db.execute("SELECT digest FROM frames WHERE number=2").fetchone()[0]
                    (controller / "blobs" / current).write_bytes(b"partial")
                    self.assertEqual(main(args), 2)
                self.assertEqual(before, journal.read_bytes())
                self.assertEqual((controller / "blobs" / current).read_bytes(), b"partial")


class FrameQualityTests(unittest.TestCase):
    @unittest.skipUnless(__import__("shutil").which("ffmpeg"), "FFmpeg required")
    def test_numeric_gate(self):
        from blender_benchmark import compare_png

        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.png", Path(tmp) / "b.png"
            Image.new("RGB", (64, 32), "red").save(a)
            Image.new("RGB", (64, 32), "green").save(b)
            self.assertTrue(compare_png(a, a)["passes_numeric_gate"])
            self.assertFalse(compare_png(a, b)["passes_numeric_gate"])

    def test_economics(self):
        from blender_benchmark import economics

        failed = dict(provider="p", estimated_usd=0.1)
        good = dict(provider="p", posted_usd=0.2, frames=[dict(frame=1, passes_numeric_gate=True)])
        self.assertIsNone(economics([failed])["p"]["usd_per_valid"])
        result = economics([failed, good, good])["p"]
        self.assertAlmostEqual(result["usd_per_valid"], 0.5)
        self.assertTrue(result["provisional"])
        self.assertIsNone(economics([good, dict(provider="p")])["p"]["usd"])

    def test_repeated_economics(self):
        from blender_benchmark import economics

        trial = {
            "provider": "p",
            "repetition": 1,
            "estimated_usd": 0.1,
            "frames": [{"frame": 1, "passes_numeric_gate": True}],
        }
        failed = dict(trial, repetition=2, frames=[])
        runs = [trial, trial, failed, dict(trial, repetition=3)]
        self.assertEqual(economics(runs)["p"]["valid"], 1)
        summary = economics(runs, repeated=True)["p"]
        self.assertEqual(summary["valid"], 2)
        self.assertAlmostEqual(summary["usd_per_valid"], 0.2)
        for invalid in (None, True, 0, -1, "1"):
            with self.assertRaises(ValueError):
                economics([dict(trial, repetition=invalid)], repeated=True)

    def test_marketplace_finalists(self):
        import hashlib
        from statistics import median

        from blender_benchmark import economics

        folder = Path(__file__).resolve().parents[2] / "docs/projects/cloud-rendering/benchmarks/results"
        report = json.loads((folder / "finalists-1080.json").read_text())
        pilot = json.loads((folder / report["reference"]).read_text())
        self.assertFalse(report["eligible_for_prediction"])
        self.assertEqual(len(set(report["frames"])), 30)
        self.assertEqual([r["frame"] for r in report["references"]], report["frames"])
        self.assertEqual(report["picture_hash"], pilot["picture_hash"])
        args = RenderJob.resolve(**fixture(), frames=[2001]).to_dict()
        args.update(inputs=report["inputs"], picture=report["picture"], frames=report["frames"])
        job = RenderJob(json.dumps(args))
        self.assertEqual(job.picture_hash, report["picture_hash"])
        requests = [request(job, n) for n in report["frames"]]
        for msg in requests:
            key = str(msg["frame"])
            if key in report["exposure_by_frame"]:
                msg["settings"]["exposure"] = report["exposure_by_frame"][key]
        raw = json.dumps(requests, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), report["requests_sha256"])
        runs = report["runs"]
        self.assertEqual(len(runs), 6)
        for run in runs:
            self.assertTrue(run["removed"])
            self.assertAlmostEqual(run["compute_usd"], run["estimated_charge_s"] * run["usd_h"] / 3600)
            self.assertAlmostEqual(
                run["estimated_usd"], run["compute_usd"] + run.get("transfer_usd", 0) + run["r2_usd"]
            )
            frames = run["frames"]
            if frames:
                self.assertEqual(run["requests_sha256"], report["requests_sha256"])
            self.assertEqual([f["frame"] for f in frames], report["frames"][:len(frames)])
            if run["outcome"] == "completed":
                self.assertEqual(len(frames), 30)
            self.assertEqual(run["valid"], sum(f["passes_numeric_gate"] for f in frames))
            for f in frames:
                self.assertEqual(f["passes_numeric_gate"], f["ssim"] >= 0.999 and max(f["mae"]) <= 1)
        comparison = economics(runs, repeated=True)
        self.assertEqual(set(comparison), {"salad", "vast"})
        for provider, summary in comparison.items():
            group = [r for r in runs if r["provider"] == provider]
            self.assertEqual([r["repetition"] for r in group], [1, 2, 3])
            published = report["comparison"][provider]
            self.assertAlmostEqual(published["attempt_seconds"], sum(r["elapsed_s"] for r in group))
            durations = [r["elapsed_s"] for r in group if r["valid"] == len(report["frames"])]
            self.assertEqual(len(durations), 2)
            self.assertAlmostEqual(published["median_complete_s"], median(durations))
            for key, value in summary.items():
                self.assertEqual(published[key], value)

    def test_marketplace_pilot(self):
        from blender_benchmark import economics

        folder = Path(__file__).resolve().parents[2] / "docs/projects/cloud-rendering/benchmarks/results"
        pilot = json.loads((folder / "marketplace-1080.json").read_text())
        reference = json.loads((folder / "fireside-1080.json").read_text())
        for key in ("picture_hash", "scene_sha256", "image_sha256", "frames", "blender", "build"):
            self.assertEqual(pilot[key], reference[key])
        self.assertFalse(pilot["eligible_for_prediction"])
        for attempt in pilot["runs"]:
            self.assertTrue(attempt["removed"])
            self.assertEqual(attempt["valid"], sum(f["passes_numeric_gate"] for f in attempt["frames"]))
            self.assertAlmostEqual(
                attempt["estimated_usd"],
                attempt.get("compute_usd", 0) + attempt.get("transfer_usd", 0) + attempt["r2_usd"],
            )
            for frame in attempt["frames"]:
                self.assertIn(frame["frame"], reference["frames"])
                self.assertRegex(frame["sha256"], "^[0-9a-f]{64}$")
                self.assertEqual(
                    frame["passes_numeric_gate"], frame["ssim"] >= 0.999 and max(frame["mae"]) <= 1
                )
        comparison = economics(pilot["runs"])
        self.assertEqual(set(comparison), {"salad", "vast"})
        for provider, summary in comparison.items():
            published = pilot["comparison"][provider]
            self.assertEqual(summary["valid"], len(reference["frames"]))
            for key, value in summary.items():
                self.assertEqual(published[key], value)
            self.assertAlmostEqual(
                published["attempt_seconds"],
                sum(r["elapsed_s"] for r in pilot["runs"] if r["provider"] == provider),
            )


class HeldPoseTests(unittest.TestCase):
    def test_cut_and_partial_last_pose(self):
        from blender_dispatch import film_sources

        pic = dict(alpha=False, shots=[dict(frames=[1, 3]), dict(frames=[4, 7])])
        self.assertEqual(film_sources(pic, [1, 3, 4, 6], 7, 2), [1, 1, 3, 4, 4, 6, 6])
        self.assertEqual(film_sources(pic, [1, 4, 7], 7, 3), [1, 1, 1, 4, 4, 4, 7])
        for poses in ([1, 3, 5, 7], [1, 3, 4], [1, 2, 3, 4, 6]):
            with self.assertRaises(ValueError):
                film_sources(pic, poses, 7, 2)
        for hold in (0, 4, True, 2.0):
            with self.assertRaises(ValueError):
                film_sources(pic, [1, 3, 4, 6], 7, hold)

    def test_variable_holds(self):
        from blender_dispatch import film_sources

        pic = dict(alpha=False, shots=[dict(frames=[1, 5]), dict(frames=[6, 8])])
        poses = [1, 5, 6]
        self.assertEqual(film_sources(pic, poses, 8, 1, lengths=[4, 1, 3]), [1, 1, 1, 1, 5, 6, 6, 6])
        with self.assertRaisesRegex(ValueError, "boundary"):
            film_sources(pic, [1, 5, 7], 8, 1, lengths=[4, 2, 2])
        for bad in ([], [5, 3], [4, 1, 2], [4, 2, 3], [4, True, 3], [4, 1.0, 3],
                    [4, 0, 4], [-1, 6, 3], [3, 2, 3], [4, "1", 3], {"a": 8}):
            with self.subTest(lengths=bad), self.assertRaises(ValueError):
                film_sources(pic, poses, 8, 1, lengths=bad)
        with self.assertRaises(ValueError):
            film_sources(pic, poses, 8, 2, lengths=[4, 1, 3])
