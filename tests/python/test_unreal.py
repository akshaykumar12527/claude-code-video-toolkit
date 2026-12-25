"""Offline controller tests. No Epic or provider account required."""

import argparse
import json
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

from PIL import Image, ImageDraw, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_controller as studio
import unreal_experiment as experiment
import unreal_benchmark as benchmark
import unreal_snapshot as snapshot
import unreal_smoke as smoke


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.scene = studio.read(studio.EXAMPLE / "stage.json")

    def cmd(self, op, **kwargs):
        return studio.command(argparse.Namespace(project=self.root, op=op, **kwargs))

    def test_focus_sampling_requires_updated_editor(self):
        with patch.object(studio, "request", return_value={"samples": []}) as request:
            self.cmd("sample")
            request.assert_called_once_with(self.root, "sample")
            with self.assertRaisesRegex(RuntimeError, "focus-capable"):
                self.cmd("sample", focus=True)
            request.assert_called_with(self.root, "sample", focus=True)
            request.return_value = {"subdivisions": 8}
            self.assertEqual(self.cmd("sample", focus=True)["subdivisions"], 8)

    def test_missing_and_version(self):
        exe = self.root / "Engine/Binaries/Linux/UnrealEditor"
        with patch.dict(os.environ, UNREAL_EDITOR=str(exe)):
            with self.assertRaises(RuntimeError):
                studio.discover()
            exe.parent.mkdir(parents=True)
            exe.touch(mode=0o700)
            build = self.root / "Engine/Build"
            build.mkdir()
            studio.write(
                build / "Build.version",
                dict(MajorVersion=5, MinorVersion=9, PatchVersion=0, Changelist=12),
            )
            self.assertEqual(studio.discover()["version"], "5.9.0")

    def test_smoke_bundle_is_repeatable_and_private_inputs_stay_out(self):
        import zipfile

        first = self.root / "probe.zip"
        with patch.object(studio, "discover", side_effect=AssertionError):
            result = smoke.bundle(first)
            self.assertEqual(result, smoke.bundle(self.root / "again.zip"))
        with zipfile.ZipFile(first) as archive:
            self.assertEqual(len(archive.namelist()), 9)
            self.assertIn("examples/unreal-studio/stage.json", archive.namelist())
            self.assertTrue(
                all(
                    k.endswith((".py", ".uproject", "stage.json"))
                    for k in archive.namelist()
                )
            )
            self.assertIsNone(archive.testzip())
        with self.assertRaises(FileExistsError):
            smoke.bundle(first)

    def test_worker_bundle_runs_without_checkout(self):
        import subprocess
        import zipfile

        first = self.root / "worker.zip"
        result = smoke.bundle(first, worker=True)
        self.assertEqual(result, smoke.bundle(self.root / "second.zip", worker=True))
        with zipfile.ZipFile(first) as archive:
            self.assertEqual(len(archive.namelist()), 23)
            self.assertTrue(
                all(
                    k.endswith((".py", ".uproject", ".json"))
                    for k in archive.namelist()
                )
            )
            archive.extractall(self.root)
        for script in (
            "examples/unreal-studio/restore_engine.py",
            "tools/unreal_experiment.py",
            "tools/unreal_snapshot.py",
            "tools/unreal_smoke.py",
        ):
            with self.subTest(script=script):
                result = subprocess.run(
                    [sys.executable, "-E", script, "--help"],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_worker_bundle_rejects_linked_source_before_writing(self):
        link = self.root / "linked.py"
        link.symlink_to(Path(smoke.__file__))
        out = self.root / "worker.zip"
        with (
            patch.object(studio, "ROOT", self.root),
            patch.object(smoke, "WORKER_PAYLOAD", (link.name,)),
        ):
            with self.assertRaises(RuntimeError):
                smoke.bundle(out, worker=True)
        self.assertFalse(out.exists())

    def test_arc_requires_all_timestamps(self):
        movie = self.root / "movie.mp4"
        movie.touch()
        stream = dict(width=960, height=540, pix_fmt="yuv420p", time_base="1/15360")
        frames = [dict(best_effort_timestamp=i * 512) for i in range(150)]
        with patch.object(benchmark.subprocess, "run") as probe:
            probe.return_value = Mock(returncode=0, stderr=b"")
            for count, last in [(149, 148), (150, 150), (150, 149)]:
                frames[count - 1]["best_effort_timestamp"] = last * 512
                probe.return_value.stdout = json.dumps(
                    dict(streams=[stream], frames=frames[:count])
                )
                if last == 149:
                    self.assertEqual(benchmark.arc_timing(movie)["width"], 960)
                else:
                    with self.assertRaises(ValueError):
                        benchmark.arc_timing(movie)

    def test_arc_compares_each_frame(self):
        first, replay = self.root / "first", self.root / "replay"
        first.write_bytes(b"first")
        replay.write_bytes(b"second")
        with (
            patch.object(
                benchmark, "arc_timing", return_value={"width": 960}
            ) as timing,
            patch.object(benchmark.subprocess, "run") as ffmpeg,
        ):
            result = Mock(returncode=0, stdout="All:1.0\n" * 149)
            ffmpeg.return_value = result
            with self.assertRaises(ValueError):
                benchmark.compare_arc(first, replay)
            result.stdout += "All:0.25\n"
            score = benchmark.compare_arc(first, replay)
            self.assertEqual(score["worst_frame_zero_based"], 149)
            self.assertEqual(score["mean_ssim"], 0.995)
            self.assertNotEqual(score["reference_sha256"], score["replay_sha256"])
            timing.side_effect = [{"width": 960}, {"width": 640}]
            with self.assertRaises(ValueError):
                benchmark.compare_arc(first, replay)

    def test_stop_waits_for_supervisor_lock(self):
        box = self.root / "box"
        box.mkdir()
        with patch.object(studio, "session", return_value=box):
            with studio.lock(self.root / "session.lock"):
                self.assertEqual(self.cmd("stop"), {"stop_requested": True})
                self.assertTrue((box / "stop").exists())
                with self.assertRaisesRegex(RuntimeError, "Supervisor still busy"):
                    studio.wait_for_shutdown(self.root, timeout=0)
            self.assertTrue(self.cmd("stop", wait=True)["lock_released"])
            (self.root / "session.json").touch()
            with self.assertRaisesRegex(ValueError, "Unexpected session"):
                studio.wait_for_shutdown(self.root)

    def test_failed_select_leaves_label_available(self):
        report = self.root / "report.json"
        studio.write(
            report,
            dict(
                baseline=self.scene,
                takes=[
                    dict(
                        label="view2", png="view2.png", edits={"Key": {"intensity": 8}}
                    )
                ],
            ),
        )
        checkpoint = self.root / "checkpoints/view2.json"
        with (
            patch.object(
                sys,
                "argv",
                [
                    "experiment",
                    "select",
                    "--project",
                    str(self.root),
                    "--file",
                    str(report),
                    "--label",
                    "view2",
                ],
            ),
            patch.object(experiment, "session", return_value=self.root),
            patch.object(
                experiment, "request", side_effect=[RuntimeError("busy"), {"ok": True}]
            ) as apply,
        ):
            with self.assertRaisesRegex(RuntimeError, "busy"):
                experiment.main()
            self.assertFalse(checkpoint.exists())
            experiment.main()
            self.assertEqual(studio.read(checkpoint)["Key"]["intensity"], 8)
            with self.assertRaisesRegex(ValueError, "new checkpoint"):
                experiment.main()
            self.assertEqual(apply.call_count, 2)

    def test_missing_scene_reports_filename(self):
        with (
            patch.object(sys, "argv", ["controller", "load", "missing.json"]),
            patch.object(studio, "session", return_value=self.root),
            patch("builtins.print") as output,
        ):
            self.assertEqual(studio.main(), 1)
            self.assertIn("missing.json", json.loads(output.call_args.args[0])["error"])

    def test_smoke_preflight(self):
        with (
            patch.object(smoke.sys, "platform", "linux"),
            patch.object(smoke.os, "geteuid", return_value=0, create=True),
            self.assertRaisesRegex(RuntimeError, "unprivileged"),
        ):
            smoke.preflight()
        with (
            patch.object(smoke.sys, "platform", "darwin"),
            patch.object(studio, "discover", return_value={"version": "5.8.0"}),
            self.assertRaisesRegex(RuntimeError, "5.9.0"),
        ):
            smoke.preflight()

    def test_smoke_requires_fresh_output(self):
        with (
            patch.object(smoke, "preflight", return_value={}),
            patch.object(smoke.subprocess, "Popen") as launch,
            self.assertRaises(FileExistsError),
        ):
            smoke.run(self.root, 120)
        launch.assert_not_called()

    def test_smoke_stops_on_capture_error(self):
        out = self.root / "check"
        stage = out / "stage"
        box = stage / "Saved/Studio" / ("b" * 32)
        proc = Mock()
        proc.poll.return_value = None

        def launch(*args, **kwargs):
            box.mkdir(parents=True)
            (box / "heartbeat").touch()
            studio.write(stage / "session.json", {"run": box.name})
            return proc

        with (
            patch.object(smoke, "preflight", return_value={}),
            patch.object(smoke.subprocess, "Popen", side_effect=launch),
            patch.object(smoke, "exercise", side_effect=RuntimeError("capture failed")),
            self.assertRaisesRegex(RuntimeError, "capture failed"),
        ):
            smoke.run(out, 120)
        self.assertTrue((box / "stop").exists())
        proc.wait.assert_called_once_with(timeout=30)
        self.assertFalse((out / "report.json").exists())

    def test_smoke_rejects_unchanged_frame(self):
        img = self.root / "frame.png"
        Image.new("RGB", (640, 360), "grey").save(img)
        frame = {"png": str(img), "elapsed_s": 1, "sha256": studio.digest(img)}
        self.scene["Key"]["color"] = [0.1, 1, 0.2]
        state = {"actors": list(self.scene), "scene": self.scene, "pid": 42}
        with (
            patch.object(studio, "request", side_effect=[state, frame, frame, state]),
            self.assertRaisesRegex(RuntimeError, "visible change"),
        ):
            smoke.exercise(self.root / "stage")

    def test_generated_views_only_patch_camera_properties(self):
        for count, motion in [(6, False), (150, True)]:
            views = list(experiment.variants(count, motion))
            self.assertEqual(len(views), count)
            for _, edits in views:
                self.assertNotIn("type", edits["Camera"])
                scene = dict(
                    self.scene, Camera={**self.scene["Camera"], **edits["Camera"]}
                )
                studio.validate(scene)
            self.assertNotEqual(views[0][1], views[-1][1])

    def test_surfaces_are_closed_and_primitive_only(self):
        for label, surface in (("Floor", "walnut"), ("Body", "signal"), ("Dial", "bulb")):
            self.scene[label]["surface"] = surface
        studio.validate(self.scene)
        for label, value in (("Floor", "/Game/X"), ("Floor", []), ("Key", "jade"), ("Camera", "moon")):
            scene = self.scene.copy()
            scene[label] = dict(scene[label], surface=value)
            with self.assertRaisesRegex(ValueError, "surface"):
                studio.validate(scene)
        self.scene["Body"]["type"] = "product"
        with self.assertRaisesRegex(ValueError, "surface"):
            studio.validate(self.scene)

    def test_render_checks_actual_size_and_profile(self):
        frame = self.root / "shot_0000.png"
        Image.new("RGB", (960, 540)).save(frame)
        with (
            patch.object(
                studio, "request", return_value={"directory": str(self.root)}
            ) as request,
            patch("stage.ARC_FRAMES", 1),
            patch.object(studio.shutil, "which", return_value=None),
        ):
            with self.assertRaises(ValueError):
                self.cmd("render", sequence="Example", profile="unknown")
            request.assert_not_called()
            with self.assertRaisesRegex(RuntimeError, "dimensions"):
                self.cmd("render", sequence="Example", profile="hd")
            self.assertEqual(request.call_args.kwargs["profile"], "hd")
            self.assertEqual(self.cmd("render", sequence="Example")["profile"], "draft")
            Image.new("RGB", (1920, 1080)).save(frame)
            result = self.cmd("render", sequence="Example", profile="hd")
            self.assertEqual((result["profile"], result["fps"]), ("hd", 30))
            (self.root / "shot_0001.png").touch()
            with self.assertRaisesRegex(RuntimeError, "Incomplete shot"):
                self.cmd("render", sequence="Example", profile="hd")

    def test_edit_before_editor_start(self):
        from stage import check_edit

        hd = dict(width=1920, height=1080, fps=30, first=0, stop=150)
        cuts = [(0, "Wide"), (19, "Face"), (54, "Wide")]
        sources = dict(Wide=hd, Face=hd)
        check_edit("hd", cuts, sources)
        for key, value in dict(width=960, height=540, fps=24, first=1, stop=149).items():
            with self.assertRaises(ValueError):
                check_edit("hd", cuts, dict(sources, Face={**hd, key: value}))
        for invalid in ([], cuts[1:], cuts[::-1], cuts + [(150, "Wide")], [(0, "Lost")]):
            with self.assertRaises(ValueError):
                check_edit("hd", invalid, sources)
        with self.assertRaises(ValueError):
            check_edit("draft", cuts, sources)

    def test_closed_scene(self):
        for value in (True, float("inf"), float("nan"), -1, "secret", None):
            self.scene["Key"]["intensity"] = value
            with self.assertRaises(ValueError) as err:
                studio.validate(self.scene)
            self.assertNotIn("secret", str(err.exception))
        for bad in ("../a", "a/b", "", None):
            with self.assertRaises(ValueError):
                studio.name(bad)
        with self.assertRaises(ValueError):
            studio.validate({"Camera": dict(self.scene["Camera"], script="arbitrary")})

    def test_performance_locks_the_camera(self):
        with patch.object(studio,"request",return_value={}) as call:
            self.cmd("sequence",degrees=None,reading="pause")
            call.assert_called_once_with(self.root,"sequence",degrees=0,reading="pause")
            with self.assertRaisesRegex(ValueError,"locked"):
                self.cmd("sequence",degrees=15,reading="prompt")

    def test_controller_failure(self):
        with self.assertRaises(RuntimeError):
            studio.request(self.root, "inspect")
        with self.assertRaises(ValueError):
            self.cmd("start", cloud="runpod")
        (self.root / "untouched").touch()
        with self.assertRaises(ValueError):
            studio.prepare(self.root)

    def test_timeout_and_late_request(self):
        with patch.object(studio, "session", return_value=self.root):
            with self.assertRaises(RuntimeError):
                studio.request(self.root, "inspect", timeout=0)
            with self.assertRaisesRegex(RuntimeError, "pending"):
                studio.request(self.root, "inspect")

    def test_supervisor_deadline(self):
        proc = Mock()
        proc.poll.return_value = None
        with (
            patch.object(studio, "discover", return_value={"editor": "unreal"}),
            patch.object(studio.subprocess, "Popen", return_value=proc),
            patch.object(studio, "clock", side_effect=[0, 5, 6]),
        ):
            studio.supervise(self.root, 2, 4, 3)
        proc.terminate.assert_called_once()
        proc.wait.assert_called_once()
        self.assertFalse((self.root / "session.json").exists())

    def test_checkpoint(self):
        with patch.object(
            studio, "request", return_value={"scene": self.scene}
        ) as call:
            self.cmd("checkpoint", label="take1")
            with self.assertRaises(FileExistsError):
                self.cmd("checkpoint", label="take1")
            self.cmd("restore", label="take1")
            call.assert_called_with(self.root, "apply", scene=self.scene)

    def test_experiment_isolation(self):
        captures = []

        def fake(root, op, **data):
            if op == "inspect":
                return {"scene": self.scene}
            if op == "capture":
                captures.append(data["scene"])
                path = root / "test.png"
                image = Image.new("RGB", (32, 18))
                ImageDraw.Draw(image).point((2, 2), fill="white")
                image.save(path)
                return dict(png=str(path), elapsed_s=0.5)
            self.assertEqual(data["scene"], self.scene)

        with (
            patch.object(experiment, "session", return_value=self.root),
            patch.object(experiment, "request", side_effect=fake),
        ):
            r = experiment.run(
                self.root, [("dim", {"Key": {"intensity": 1}}), ("base", {})], "inspect"
            )
            self.assertTrue((Path(r["directory"]) / "sheet.png").exists())
            self.assertNotEqual(captures[0], captures[1])
            self.assertEqual(captures[1], self.scene)
            with self.assertRaises(ValueError):
                experiment.run(self.root, [("bad", {"Camera": {"lens": 0}})], "inspect")

    def test_cost(self):
        for rate in (-1, float("nan"), 999):
            with self.assertRaises(ValueError):
                benchmark.estimate(rate, 3600, 1, 0, 0)
        with self.assertRaises(ValueError):
            benchmark.estimate(1, 3600, 1, 0.1, 0.1)
        self.assertFalse(
            benchmark.estimate(1, 3600, 2, 0.1, 0.1)["provisioning_enabled"]
        )

    def test_delta(self):
        studio.prepare(self.root)
        (self.root / "Saved").mkdir()
        (self.root / "Saved/log").touch()
        first = benchmark.manifest(self.root, {})
        self.assertNotIn("Saved/log", first["files"])
        self.assertEqual(
            benchmark.manifest(self.root, first["files"])["upload_bytes"], 0
        )
        (self.root / "Content/bad").symlink_to(self.root / "Saved")
        with self.assertRaises(ValueError):
            benchmark.manifest(self.root, {})

    def saved_stage(self):
        stage = self.root / "source"
        studio.prepare(stage)
        studio.write(stage / "stage-state.json", self.scene)
        (stage / "Content/StudioStage.umap").write_bytes(b"map")
        (stage / "Config/DefaultEngine.ini").write_bytes(b"private-setting")
        return stage, self.root / "store", self.root / "copy"

    def test_snapshot_preserves_only_studio_mesh_setting(self):
        import json
        import zipfile
        import unreal_cloud as cloud

        stage, store, dest = self.saved_stage()
        setting = "[/Script/Engine.RendererSettings]\nr.GenerateMeshDistanceFields=True\n"
        (stage / "Config/DefaultEngine.ini").write_text(setting + "[Other]\nOther=omit-me\n")
        take = snapshot.save(stage, store)["snapshot"]
        self.assertEqual(studio.read(store / take)["format"], 2)
        (store / "unrelated").write_text("omit-me")
        archive = self.root / "trial.zip"
        with zipfile.ZipFile(archive, "w") as out:
            out.writestr("public", b"test")
        sha = cloud.add_take(archive, store, take)
        self.assertEqual(sha, studio.digest(archive))
        with zipfile.ZipFile(archive) as reader:
            for info in reader.infolist():
                if info.filename.startswith("private-take/"):
                    self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
            self.assertTrue(all(b"omit-me" not in reader.read(k) for k in reader.namelist()))
            reader.extractall(self.root / "worker")
        replica = self.root / "worker/private-take"
        snapshot.restore(dest, replica, take)
        self.assertEqual((dest / "Config/DefaultEngine.ini").read_text(), setting)
        self.assertEqual(snapshot.save(dest, store)["snapshot"], take)
        bad = studio.read(store / take)
        bad["distance_fields"] = "True"
        raw = json.dumps(bad).encode()
        key = snapshot.hashlib.sha256(raw).hexdigest()
        (store / key).write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "manifest"):
            snapshot.inventory(store, key)
        (store / bad["files"]["Content/StudioStage.umap"]).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "Corrupt"):
            cloud.add_take(self.root / "bad.zip", store, take)

    def test_snapshot_round_trip(self):
        stage, store, dest = self.saved_stage()
        first = snapshot.save(stage, store)
        again = snapshot.save(stage, store)
        self.assertEqual(first["snapshot"], again["snapshot"])
        self.assertEqual(again["new_asset_bytes"], 0)
        self.assertEqual(first["files"], 2)
        (stage / "Content/StudioStage.umap").write_bytes(b"take2")
        self.assertEqual(snapshot.save(stage, store)["new_asset_bytes"], 5)
        snapshot.restore(dest, store, first["snapshot"])
        self.assertFalse((dest / "Config/DefaultEngine.ini").exists())
        self.assertEqual((dest / "Content/StudioStage.umap").read_bytes(), b"map")
        self.assertEqual(studio.read(dest / "stage-state.json"), self.scene)
        with self.assertRaises(ValueError):
            snapshot.restore(dest, store, first["snapshot"])

    def test_image_cache_requires_pinned_index_and_all_blobs(self):
        import hashlib

        blobs = [b"configuration", b"compressed layer"]
        entries = [
            {"digest": "sha256:" + hashlib.sha256(b).hexdigest(), "size": len(b)}
            for b in blobs
        ]
        index = self.root / "manifest.json"
        studio.write(index, {"config": entries[0], "layers": entries[1:]})
        with self.assertRaises(ValueError):
            benchmark.image_cache(self.root)
        with patch.object(benchmark, "SLIM_DIGEST", studio.digest(index)):
            report = benchmark.image_cache(self.root)
            self.assertFalse(report["image_verified"])
            self.assertEqual(report["missing_bytes"], sum(map(len, blobs)))
            for data in blobs:
                path = self.root / hashlib.sha256(data).hexdigest()
                path.write_bytes(data)
            self.assertTrue(benchmark.image_cache(self.root)["image_verified"])
            path.write_bytes(b"X" * len(blobs[-1]))
            with self.assertRaises(ValueError):
                benchmark.image_cache(self.root)

    def test_replica_cross_store_and_delta(self):
        stage, store, dest = self.saved_stage()
        replica = self.root / "private"
        replica.mkdir()
        first = snapshot.save(stage, store)["snapshot"]
        with patch.object(Path, "hardlink_to", side_effect=AssertionError):
            result = snapshot.replicate(store, first, replica)
            self.assertEqual(result["copied"], 3)
            self.assertEqual(snapshot.replicate(store, first, replica)["new_bytes"], 0)
        (stage / "Content/StudioStage.umap").write_bytes(b"edited")
        second = snapshot.save(stage, store)["snapshot"]
        self.assertEqual(snapshot.replicate(store, second, replica)["copied"], 2)
        store.rename(self.root / "unavailable")
        snapshot.restore(dest, replica, first)
        self.assertEqual((dest / "Content/StudioStage.umap").read_bytes(), b"map")

    def test_replica_refuses_corruption_before_manifest(self):
        stage, store, dest = self.saved_stage()
        dest.mkdir()
        key = snapshot.save(stage, store)["snapshot"]
        sha = studio.read(store / key)["files"]["Content/StudioStage.umap"]
        (dest / sha).write_bytes(b"incomplete")
        with self.assertRaises(ValueError):
            snapshot.replicate(store, key, dest)
        self.assertFalse((dest / key).exists())
        self.assertEqual((dest / sha).read_bytes(), b"incomplete")
        with self.assertRaises(ValueError):
            snapshot.replicate(store, key, store)

    def test_interrupted_map_save_blocks_restart_and_backup(self):
        stage, store, dest = self.saved_stage()
        take = snapshot.save(stage, store)["snapshot"]
        (stage / ".save-pending").touch()
        (stage / "Content/StudioStage.umap").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            snapshot.save(stage, store)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            studio.prepare(stage)
        snapshot.restore(dest, store, take)
        self.assertEqual(snapshot.save(dest, store)["snapshot"], take)

    def test_snapshot_requires_selected_take(self):
        stage, store, dest = self.saved_stage()
        with self.assertRaises(ValueError):
            snapshot.save(stage, store, "Arc_abc123")
        self.assertFalse(store.exists())
        (stage / "Content/Arc_abc123.uasset").write_bytes(b"take")
        saved = snapshot.save(stage, store, "Arc_abc123")
        self.assertEqual(saved["sequences"], ["Arc_abc123"])
        self.assertEqual(
            snapshot.restore(dest, store, saved["snapshot"])["sequences"],
            saved["sequences"],
        )

    def test_snapshot_failure_leaves_no_project(self):
        stage, store, dest = self.saved_stage()
        with studio.lock(stage / "session.lock"), self.assertRaises(RuntimeError):
            snapshot.save(stage, store)
        key = snapshot.save(stage, store)["snapshot"]
        asset = store / studio.read(store / key)["files"]["Content/StudioStage.umap"]
        asset.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            snapshot.restore(dest, store, key)
        self.assertFalse(dest.exists())
        with self.assertRaises(ValueError):
            snapshot.save(stage, store)
        for key in (
            "Content/../bad.uasset",
            "/Content/Map.uasset",
            "Config/DefaultEngine.ini",
            "Content/Python/init_unreal.py",
        ):
            self.assertFalse(snapshot.included(key))

    def test_remote_envelope(self):
        import unreal_remote as remote

        for op in ("start", "shell", "script", "render", "import"):
            with self.assertRaises(ValueError):
                remote.dispatch({"op": op})
        with patch.object(remote.subprocess, "run") as call:
            for host in ("-oProxyCommand=x", "host;bad", ""):
                with self.assertRaises(ValueError):
                    remote.exchange(host, {"op": "inspect"})
            call.assert_not_called()
            call.return_value = Mock(returncode=1, stderr=b"private token")
            with self.assertRaises(RuntimeError) as error:
                remote.exchange("worker", {"op": "inspect"})
            self.assertNotIn("private", str(error.exception))
            self.assertIn("-oStrictHostKeyChecking=yes", call.call_args.args[0])
            self.assertNotIn("inspect", call.call_args.args[0][-1])

    def test_remote_pixels(self):
        import unreal_remote as remote
        import base64
        import hashlib
        import json

        png = self.root / "source.png"
        Image.new("RGB", (640, 360), "red").save(png)
        source = png.read_bytes()
        reply = dict(
            image=base64.b64encode(source).decode(),
            sha256=hashlib.sha256(source).hexdigest(),
        )
        with (
            patch.object(remote, "DEFAULT", self.root / "studio"),
            patch.object(remote.subprocess, "run") as proc,
        ):
            proc.return_value = Mock(returncode=0, stdout=json.dumps(reply).encode())
            msg = dict(op="capture", mode="inspect")
            result = remote.exchange("studio", msg)
            self.assertEqual(Path(result["png"]).read_bytes(), source)
            reply["sha256"] = "wrong"
            proc.return_value.stdout = json.dumps(reply).encode()
            with self.assertRaises(RuntimeError):
                remote.exchange("studio", msg)

    def test_idle_termination(self):
        proc = Mock(pid=14)
        proc.poll.return_value = None

        def fake_process(*args, **kwargs):
            box = self.root / "Saved/Studio" / kwargs["env"]["STUDIO_RUN"]
            studio.write(box / "ready.json", {})
            return proc

        with (
            patch.object(studio, "discover", return_value={"editor": "unreal"}),
            patch.object(studio.subprocess, "Popen", side_effect=fake_process),
            patch.object(studio, "clock", side_effect=[0, 1, 7, 8]),
        ):
            result = studio.supervise(self.root, 5, 100, 10)
        self.assertEqual(result["elapsed_s"], 8)
        proc.terminate.assert_called_once()

    @unittest.skipUnless(
        os.getenv("RUN_UNREAL_STAGE_TEST") == "1",
        "needs a disposable running Stage editor",
    )
    def test_live_stage(self):
        root = Path(os.environ["UNREAL_TEST_PROJECT"]).resolve()
        result = studio.request(root, "apply", scene=self.scene)
        self.assertEqual(len(result["actors"]), len(self.scene))
        ref = studio.request(
            root, "capture", scene=self.scene, camera="Camera", mode="inspect"
        )
        self.scene["Key"]["color"] = [0.1, 1, 0.2]
        changed = studio.request(
            root, "capture", scene=self.scene, camera="Camera", mode="inspect"
        )

        # Temporal noise can change a digest without a meaningful edit.
        def green_minus_red(result):
            with Image.open(result["png"]) as frame:
                red, green, _ = ImageStat.Stat(frame.convert("RGB")).mean
                return green - red

        self.assertGreater(green_minus_red(changed) - green_minus_red(ref), 10)
        state = studio.request(root, "inspect")
        self.assertEqual(result["pid"], state["pid"])
        self.assertEqual(self.scene, state["scene"])

    def test_measured_costs_do_not_extrapolate(self):
        run = "a" * 32
        box = self.root / "Saved/Studio" / run
        box.mkdir(parents=True)
        studio.write(box / "ready.json", {"version": "5.9"})
        file = self.root / "report.json"
        studio.write(
            file,
            dict(
                run=run,
                mode="draft",
                wall_s=1,
                takes=[dict(png="a.png", elapsed_s=0.5)],
            ),
        )
        result = benchmark.metrics(self.root, file, None, 10, 1, 0)
        self.assertIsNone(result["ten_minute_count"])
        self.assertIsNone(result["usd_per_useful"])
        result = benchmark.metrics(self.root, file, 2, 600, 1, 5)
        self.assertEqual(result["ten_minute_count"], 1)
        self.assertEqual(result["usd_per_finished_min"], 24)
        with self.assertRaises(ValueError):
            benchmark.metrics(self.root, file, 2, 600, 2, 5)

    def test_environment(self):
        with patch.dict(
            os.environ,
            RUNPOD_API_KEY="hidden",
            AWS_SESSION_TOKEN="secret",
            R2_SECRET="hidden",
        ):
            env = studio.editor_env("run")
        self.assertEqual(env["STUDIO_RUN"], "run")
        for key in ("RUNPOD_API_KEY", "AWS_SESSION_TOKEN", "R2_SECRET"):
            self.assertNotIn(key, env)

    def test_vulkan_evidence(self):
        import base64
        import hashlib
        import io

        image = Image.new("RGBA", (128, 128), (0, 0, 64, 255))
        for y in range(16, 112):
            half = (y - 15) // 2
            for x in range(64 - half, 64 + half):
                image.putpixel((x, y), (255, 127, 0, 255))

        def payload():
            buf = io.BytesIO()
            image.save(buf, format="PNG")
            return dict(
                device="NVIDIA GeForce RTX 4090",
                hardware=True,
                backend="Vulkan",
                sha256=hashlib.sha256(buf.getvalue()).hexdigest(),
                png=base64.b64encode(buf.getvalue()).decode(),
            )

        dest = self.root / "gpu.png"
        good = payload()
        self.assertEqual(benchmark.triangle_pixels(dict(good, hardware=False)),
                         base64.b64decode(good["png"]))
        for bad in [
            dict(good, hardware=False),
            dict(good, translated=True),
            dict(good, device="llvmpipe"),
            dict(good, backend="Metal"),
            dict(good, sha256="wrong"),
        ]:
            with self.assertRaises(ValueError):
                benchmark.verify_vulkan(bad, dest)
        image.putpixel((60, 60), (0, 0, 64, 255))
        with self.assertRaisesRegex(ValueError, "pixels"):
            benchmark.verify_vulkan(payload(), dest)
        result = benchmark.verify_vulkan(good, dest)
        self.assertTrue(result["graphics_verified"])
        self.assertFalse(result["unreal_verified"])
        with self.assertRaises(FileExistsError):
            benchmark.verify_vulkan(good, dest)
