"""No credential, provider, or editor required."""

import argparse
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_cloud as cloud


class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(cloud, "HOME", self.root))
        self.enterContext(patch("blender_session.ROOT", self.root))
        self.args = argparse.Namespace(
            op="start",
            volume="vol",
            take="a" * 64,
            authorize_spend=True,
            budget_usd=0.5,
            project_budget_usd=1,
            max_hourly_usd=0.89,
            max_seconds=1800,
            idle_timeout=300,
        )
        self.plan = dict(model="GPU", gpu_usd_h=0.89, stock="LOW", eligible=["EU-CZ-1"])
        self.enterContext(patch.object(cloud, "quote", return_value=self.plan))
        self.pods = self.enterContext(
            patch.object(cloud.provider, "pods", return_value=[])
        )
        self.api = self.enterContext(
            patch.object(cloud.provider, "api", side_effect=self.request)
        )
        self.terminate = self.enterContext(patch.object(cloud.provider, "terminate"))
        self.boot = self.enterContext(patch.object(cloud, "boot", return_value={}))
        self.entries = []
        self.pod = None

    def request(self, method, path, body=None):
        if path == "global-volumes/vol":
            return {"id": "vol"}
        if method == "POST":
            self.assertEqual(
                cloud.read(self.root / "pod-receipts.json")[0]["status"], "pending"
            )
            self.pod = dict(
                body, id="pod", cost=0.89, status="RUNNING", dataCenterId="EU-CZ-1"
            )
            self.pods.return_value = [self.pod]
            return {"id": "pod"}
        return self.pod

    def test_warm_bundle_requires_restore_and_table(self):
        import io
        import zipfile
        self.args.warm_tiles = bytes(300 * 3600 * 4)
        with self.assertRaisesRegex(ValueError, "Warm series"):
            cloud.allocate(self.args, [])
        self.args.local_store = self.root
        self.args.allow_upload = True
        self.args.warm_tiles = b"short"
        with self.assertRaisesRegex(ValueError, "Warm series"):
            cloud.allocate(self.args, [])
        self.boot.assert_not_called()
        self.args.warm_tiles = bytes(300 * 3600 * 4)
        with patch.object(cloud, "add_take", side_effect=lambda path, *_: cloud.digest(path)):
            cloud.allocate(self.args, self.entries)
        with zipfile.ZipFile(io.BytesIO(self.boot.call_args.args[1])) as archive:
            for name in ("pair_pixels.py", "warm_series.py"):
                self.assertEqual(archive.read("tools/" + name), (cloud.EXAMPLE / name).read_bytes())
            self.assertEqual(archive.read("tools/warm.tiles"), self.args.warm_tiles)

    def test_start_requires_exactly_one_source_before_provider(self):
        for blank, take in ((True, "a" * 64), (False, None), (False, "bad")):
            self.args.blank, self.args.take = blank, take
            with self.assertRaises(ValueError):
                cloud.start(self.args, [])
        self.api.assert_not_called()
        self.pods.assert_not_called()

    def test_local_take_requires_explicit_upload_and_digest(self):
        self.args.allow_upload = True
        with self.assertRaisesRegex(ValueError, "local-store"):
            cloud.start(self.args, self.entries)
        self.args.allow_upload = False
        self.args.local_store = self.root
        with self.assertRaisesRegex(ValueError, "allow-upload"):
            cloud.start(self.args, self.entries)
        self.args.allow_upload = True
        self.args.take, self.args.blank = None, True
        with self.assertRaisesRegex(ValueError, "take"):
            cloud.start(self.args, self.entries)
        self.api.assert_not_called()

    def test_blank_boot_has_no_snapshot(self):
        self.args.blank, self.args.take = True, None
        cloud.start(self.args, self.entries)
        self.assertIsNone(self.entries[0]["take"])
        self.assertEqual(self.pod["cmd"][3], "blank")

    def test_distance_fields_only_on_new_project(self):
        self.args.distance_fields = True
        with self.assertRaisesRegex(ValueError, "blank"):
            cloud.start(self.args, self.entries)
        self.api.assert_not_called()
        self.args.blank, self.args.take = True, None
        cloud.start(self.args, self.entries)
        self.assertEqual(self.pod["cmd"][-1], "yes")
        with self.assertRaisesRegex(ValueError, "Snapshots"):
            cloud.publish_take(self.entries[0], {})

    def test_deadline_and_cleanup(self):
        cloud.start(self.args, self.entries)
        self.assertEqual(self.pod["ports"], [])
        self.assertEqual(self.pod["disk"], 160)
        self.assertTrue(self.pod["restarts"]["terminateOnExit"])
        self.assertNotIn("RUNPOD_API_KEY", str(self.pod))
        self.assertAlmostEqual(self.entries[0]["reserved_usd"], 0.456905, places=5)
        self.terminate.side_effect = lambda path: setattr(self.pods, "return_value", [])
        cloud.close(self.entries[0], self.entries)
        self.terminate.assert_called_once_with("pods/pod")
        self.assertEqual(self.entries[0]["status"], "terminated")

    def test_deadlines_compare_instants_and_require_offsets(self):
        deadline = "2026-12-15T14:00:00.000Z"
        for stamp in ("2026-12-15T14:00:00+00:00", "2026-12-15T15:00:00+01:00"):
            self.assertTrue(cloud.same_deadline(stamp, deadline))
        for stamp in (None, "bad", "2026-12-15T14:00:00", "2026-12-15T14:00:01Z"):
            self.assertFalse(cloud.same_deadline(stamp, deadline))

    def test_both_engines_refuse_a_simultaneous_allocation(self):
        self.args.image = cloud.IMAGE
        with patch("blender_session.ROOT", self.root), cloud.provider.allocation_lock():
            with self.assertRaisesRegex(RuntimeError, "Already busy"):
                cloud.start(self.args, self.entries)
            with self.assertRaisesRegex(RuntimeError, "Already busy"):
                with cloud.provider.lease(self.args, self.root / "blender", {}, 1000):
                    self.fail("Concurrent lease")
        self.api.assert_not_called()
        self.pods.assert_not_called()

    def test_cancel_marker_removed_on_failure(self):
        def cancel(entry, data):
            (self.root / entry["name"]).touch()
            raise InterruptedError("Cancelled")

        self.boot.side_effect = cancel
        self.terminate.side_effect = lambda path: setattr(self.pods, "return_value", [])
        with self.assertRaises(InterruptedError):
            cloud.start(self.args, self.entries)
        self.assertFalse((self.root / self.entries[0]["name"]).exists())
        self.assertEqual(self.entries[0]["status"], "terminated")

    def test_worker_commands_match_bundle(self):
        import zipfile

        target = self.root / "worker.zip"
        cloud.bundle(target, worker=True)
        with zipfile.ZipFile(target) as archive:
            controller = cloud.STUDIO[1].removeprefix("/opt/toolkit/")
            self.assertIn(controller, archive.namelist())
            self.assertNotIn("tools/unreal.py", archive.namelist())
        script = (cloud.ROOT / "examples/unreal-studio/worker.sh").read_text()
        self.assertIn('"$t/' + Path(controller).name + '"', script)

    def test_cleanup_after_failure(self):
        self.boot.side_effect = TimeoutError()
        self.terminate.side_effect = lambda path: setattr(self.pods, "return_value", [])
        with self.assertRaises(TimeoutError):
            cloud.start(self.args, self.entries)
        self.terminate.assert_called_once()
        self.assertEqual(self.entries[0]["status"], "terminated")

    def test_no_deletion_on_identity_mismatch(self):
        cloud.start(self.args, self.entries)
        self.pod["name"] = "other"
        with self.assertRaises(RuntimeError):
            cloud.close(self.entries[0], self.entries)
        self.terminate.assert_not_called()

    def test_no_duplicate_after_lost_create(self):
        self.api.side_effect = [{"id": "vol"}, TimeoutError()]
        with self.assertRaises(TimeoutError):
            cloud.start(self.args, self.entries)
        with self.assertRaises(RuntimeError):
            cloud.start(self.args, self.entries)
        self.assertEqual(self.api.call_count, 2)

    def test_budget_and_stock(self):
        for key, value in (
            ("budget_usd", 0.45),
            ("authorize_spend", False),
            ("max_hourly_usd", 0.88),
            ("project_budget_usd", float("nan")),
        ):
            with patch.object(self.args, key, value), self.assertRaises(ValueError):
                cloud.start(self.args, [])
        self.plan["stock"] = "NONE"
        with self.assertRaises(ValueError):
            cloud.start(self.args, [])
        self.assertIsNone(self.pod)

    def test_bad_deadline_aborts_before_upload(self):
        def changed(method, path, body=None):
            data = self.request(method, path, body)
            if path == "pods/pod":
                data["stopAt"] = None
            return data

        self.api.side_effect = changed
        self.terminate.side_effect = lambda path: setattr(self.pods, "return_value", [])
        with self.assertRaises(RuntimeError):
            cloud.start(self.args, self.entries)
        self.boot.assert_not_called()
        self.terminate.assert_called_once()

    def test_bad_media_never_published(self):
        import json
        import time

        output = "/home/ue4/film/Saved/Studio/" + "a" * 32 + "/" + "b" * 32 + ".png"
        with (
            patch.object(
                cloud,
                "remote",
                side_effect=[
                    "",
                    json.dumps(dict(ok=True, png=output)),
                    "0" * 64,
                    "3",
                    "YWJj",
                ],
            ),
            patch.object(cloud.time, "sleep"),
        ):
            with self.assertRaisesRegex(ValueError, "digest"):
                cloud.media(dict(expires=time.time() + 1800))
        self.assertFalse(list(self.root.glob("*.png")))
        with self.assertRaises(ValueError):
            cloud.media({}, "../Movie")

    def test_incomplete_delete_remains_reserved(self):
        cloud.start(self.args, self.entries)
        with self.assertRaisesRegex(RuntimeError, "unconfirmed"):
            cloud.close(self.entries[0], self.entries)
        self.assertEqual(
            cloud.read(self.root / "pod-receipts.json")[0]["status"], "ready"
        )

    def test_lost_reply_can_match_only_exact_profile(self):
        cloud.start(self.args, self.entries)
        entry = self.entries[0]
        entry.pop("id")
        entry["status"] = "pending"
        self.pod["image"] = "other"
        with self.assertRaises(RuntimeError):
            cloud.recover(entry, self.entries)
        self.assertNotIn("id", entry)
        self.pod["image"] = cloud.IMAGE
        cloud.recover(entry, self.entries)
        self.assertEqual(entry["id"], "pod")

    def test_unconfirmed_secure_cloud_aborts_before_upload(self):
        for tier in ("COMMUNITY", None):
            with self.subTest(tier=tier):
                def changed(method, path, body=None):
                    data = self.request(method, path, body)
                    if path == "pods/pod":
                        if tier is None:
                            data.pop("cloud", None)
                        else:
                            data["cloud"] = tier
                    return data

                self.api.side_effect = changed
                self.terminate.side_effect = lambda path: setattr(self.pods, "return_value", [])
                self.terminate.reset_mock()
                entries = []
                with self.assertRaisesRegex(RuntimeError, "Worker limits"):
                    cloud.start(self.args, entries)
                self.boot.assert_not_called()
                self.terminate.assert_called_once()
                self.assertEqual(entries[0]["status"], "terminated")

    def test_placement_mismatch_aborts(self):
        def changed(method, path, body=None):
            data = self.request(method, path, body)
            if path == "pods/pod":
                data["dataCenterId"] = "other"
            return data

        self.api.side_effect = changed
        self.terminate.side_effect = lambda path: setattr(self.pods, "return_value", [])
        with self.assertRaises(RuntimeError):
            cloud.start(self.args, self.entries)
        self.boot.assert_not_called()
        self.terminate.assert_called_once()


class Retake(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name)
        self.enterContext(patch.object(cloud, "HOME", self.store))
        self.arc = "Arc_a012345678"
        self.key = f"Content/{self.arc}.uasset"
        self.payload = b"new sequence"
        self.sha = cloud.hashlib.sha256(self.payload).hexdigest()
        self.parent = dict(format=2, distance_fields=True, files={})
        for name in cloud.snapshot.REQUIRED | {"Content/Beacon/mesh.uasset"}:
            data = name.encode()
            sha = cloud.hashlib.sha256(data).hexdigest()
            (self.store / sha).write_bytes(data)
            self.parent["files"][name] = sha

    def receive(self, changes=None, **fields):
        record = dict(self.parent, files={**self.parent["files"], self.key: self.sha})
        record["files"].update(changes or {})
        record.update(fields)
        index = cloud.json.dumps(record, sort_keys=True).encode()
        take = cloud.hashlib.sha256(index).hexdigest()
        self.index = self.store / take
        with patch.object(cloud, "download", side_effect=[index, self.payload]) as get:
            result = cloud.accept_sequence(
                {"take": "a" * 64}, self.store, self.parent, self.arc, take
            )
            self.assertEqual(get.call_count, 2)
        return result

    def test_lost_reply_cannot_append_second_take(self):
        args = argparse.Namespace(changes='{"push_percent":5}', clip_start=0, degrees=4)
        entry = dict(take="a" * 64, name="studio-ue-0123456789abcdef")
        with patch.object(cloud, "job_result", side_effect=TimeoutError) as job:
            with self.assertRaises(TimeoutError):
                cloud.create_retake(entry, args)
            with self.assertRaisesRegex(ValueError, "already attempted"):
                cloud.create_retake(entry, args)
            job.assert_called_once()

    def test_chunked_download_installs_new_index_and_package(self):
        import base64

        data = b"sequence" * 64000
        digest = cloud.hashlib.sha256(data).hexdigest()
        record = dict(self.parent, files={**self.parent["files"], self.key: digest})
        index = cloud.json.dumps(record).encode()
        take = cloud.hashlib.sha256(index).hexdigest()
        replies = [str(len(index)), base64.b64encode(index).decode(), str(len(data)),
                   base64.b64encode(data[:480000]).decode(),
                   base64.b64encode(data[480000:]).decode()]
        with patch.object(cloud, "remote", side_effect=replies):
            cloud.accept_sequence({"take": "a" * 64}, self.store, self.parent, self.arc, take)
        self.assertEqual((self.store / digest).read_bytes(), data)
        self.assertEqual(cloud.snapshot.snapshot_record(self.store, take), record)

    def test_return_checks_parent_and_inventory_before_stopping(self):
        raw = cloud.json.dumps(self.parent).encode()
        take = cloud.hashlib.sha256(raw).hexdigest()
        (self.store / take).write_bytes(raw)
        entry = {"take": take}
        with patch.object(cloud, "remote", return_value="") as remote:
            with self.assertRaisesRegex(ValueError, "parent"):
                cloud.return_sequence(entry, self.store, self.arc, "a" * 64)
            remote.assert_not_called()
            state = {"assets": [f"/Game/{self.arc}.{self.arc}", "/Game/Arc_other.Arc_other"]}
            with patch.object(cloud, "job_result", return_value=state):
                with self.assertRaisesRegex(ValueError, "exactly one"):
                    cloud.return_sequence(entry, self.store, self.arc, take)
            remote.assert_called_once()
            self.assertNotIn("stop", remote.call_args.args[1])

    def test_recover_after_stop_does_not_repeat_stop(self):
        raw = cloud.json.dumps(self.parent).encode()
        take = cloud.hashlib.sha256(raw).hexdigest()
        (self.store / take).write_bytes(raw)
        with (
            patch.object(cloud, "remote", return_value=self.arc) as remote,
            patch.object(cloud, "job_result") as job,
            patch.object(cloud, "publication_result", return_value="b" * 64),
            patch.object(cloud, "accept_sequence", return_value={"ok": True}),
        ):
            self.assertEqual(cloud.return_sequence(
                {"take": take}, self.store, self.arc, take
            ), {"ok": True})
            remote.assert_called_once()
            job.assert_not_called()

    def test_only_one_new_package(self):
        result = self.receive()
        files = cloud.snapshot.inventory(self.store, result["snapshot"])
        self.assertEqual(files, {**self.parent["files"], self.key: self.sha})
        self.assertEqual((self.store / self.sha).read_bytes(), self.payload)

    def test_reject_other_changes_before_index_publication(self):
        for changes in ({"Content/StudioStage.umap": self.sha},
                        {"Content/Arc_b012345678.uasset": self.sha}):
            with self.assertRaisesRegex(ValueError, "only one"):
                self.receive(changes)
            self.assertFalse(self.index.exists())
        with self.assertRaisesRegex(ValueError, "only one"):
            self.receive(format=1)
        self.assertFalse(self.index.exists())
        (self.store / next(iter(self.parent["files"].values()))).unlink()
        with self.assertRaises(ValueError):
            self.receive()
        self.assertFalse(self.index.exists())

    def test_changes_do_not_mutate_saved_camera(self):
        start = cloud.camera(0)
        changed = cloud.retake_camera(start, {"head_y": [[0, 0], [25, 4]]})
        self.assertNotIn("head_y", start)
        self.assertIn("head_y", changed)
        for changes in ({}, {"lens": 35}, {"head_y": [[0, 50], [24, 0]]}):
            with self.assertRaises(ValueError):
                cloud.retake_camera(start, changes)


class Quote(unittest.TestCase):
    def test_no_credentials_or_fallback(self):
        args = argparse.Namespace(op="quote", gpu="4090", max_seconds=1800, data_center=None)
        with patch.object(cloud.provider, "get_runpod_api_key", return_value=None) as key:
            with self.assertRaisesRegex(RuntimeError, "RUNPOD_API_KEY"):
                cloud.quote(args)
            key.assert_called_once()

    def test_stock_without_sites_cannot_reserve(self):
        args = argparse.Namespace(
            op="quote", gpu="4090", max_seconds=1800, data_center=None,
            authorize_spend=True, budget_usd=1, project_budget_usd=1, max_hourly_usd=1,
        )
        response = dict(id="NVIDIA GeForce RTX 4090", price={"secure": .89, "community": .34},
                        availability="LOW", dataCenters=[])
        with patch.object(cloud.provider, "api", return_value=response) as api:
            plan = cloud.quote(args)
            api.assert_called_once()
            self.assertIn("cloud=SECURE", api.call_args.args[1])
            with self.assertRaisesRegex(ValueError, "Insufficient stock"):
                cloud.provider.reserve(args, plan, 0, storage=cloud.STORAGE)

    def test_location_filter(self):
        args = argparse.Namespace(max_seconds=1800, data_center=["EUR-IS-1"])
        plan = dict(
            stock="LOW",
            gpu_usd_h=0.89,
            locations=[dict(id="EU-CZ-1", availability="LOW")],
        )
        with patch.object(cloud.provider, "inspect_cloud", return_value=plan):
            result = cloud.quote(args)
        self.assertEqual(result["stock"], "NONE")
        self.assertEqual(result["eligible"], [])


class Authoring(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(cloud, "HOME", self.root))
        self.base = cloud.read(cloud.EXAMPLE / "stage.json")
        self.scenes = cloud.stage_plan(self.base)
        self.entry = dict(name="fresh", take=None)

    def test_bad_stage_before_provider(self):
        del self.base["Key"]["color"]
        stage = self.root / "stage.json"
        cloud.write(stage, self.base)
        with (
            patch.object(sys, "argv", ["cloud", "review", str(stage)]),
            patch.object(cloud.provider, "api") as api,
        ):
            with self.assertRaises(ValueError):
                cloud.main()
            api.assert_not_called()

    def test_replay_is_read_only(self):
        cloud.write(
            self.root / "pod-receipts.json",
            [dict(status="ready", id="pod", take="a" * 64)],
        )
        with (
            patch.object(
                sys, "argv", ["cloud", "review", str(cloud.EXAMPLE / "stage.json")]
            ),
            patch.object(cloud.provider, "api") as api,
        ):
            with self.assertRaisesRegex(ValueError, "blank lease"):
                cloud.main()
            api.assert_not_called()

    def test_baseline_restored_after_capture_error(self):
        with (
            patch.object(cloud, "apply_stage") as apply,
            patch.object(cloud, "media", side_effect=[{}, RuntimeError()]),
        ):
            with self.assertRaises(RuntimeError):
                cloud.review(self.entry, self.scenes)
            self.assertEqual(apply.call_args.args[1], self.base)

    def test_review_selection_and_motion(self):
        from PIL import Image
        import math
        import stage

        png = self.root / "frame.png"
        Image.new("RGB", (32, 18)).save(png)
        image = dict(file=str(png), sha256=cloud.digest(png))
        with (
            patch.object(
                cloud, "apply_stage", return_value={"version": "5.9"}
            ) as apply,
            patch.object(cloud, "media", return_value=dict(image, elapsed_s=0.01)),
        ):
            result = cloud.review(self.entry, self.scenes)
            self.assertEqual(apply.call_count, 10)
            self.assertTrue(Path(result["sheet"]).exists())
        self.assertEqual(self.scenes["reference"], self.base)
        self.assertEqual(self.scenes["view4"]["Key"], self.base["Key"])
        args = argparse.Namespace(
            report=Path(result["report"]),
            light="gold",
            view="view4",
            degrees=27,
            reason="Dial visible",
        )
        import unreal_benchmark

        summary = unreal_benchmark.metrics(self.root, args.report, None, 30, 3, 0)
        self.assertEqual(summary["completed"], 9)
        self.assertEqual(summary["engine"], "5.9")
        self.assertIsNone(summary["ten_minute_count"])
        self.assertIn("round_trips", summary)
        decision = cloud.choice(args)
        self.assertEqual(decision["scene"]["Key"]["intensity"], 42)
        camera = decision["scene"]["Camera"]
        self.assertEqual(camera, self.scenes["view4"]["Camera"])
        self.assertEqual(stage.selected_view(camera, 0, 27), camera)
        end = stage.selected_view(camera, 149, 27)
        self.assertNotEqual(camera, end)
        self.assertAlmostEqual(
            math.dist(end["position"], end["target"]),
            math.dist(camera["position"], camera["target"]),
        )
        with self.assertRaises(ValueError):
            stage.selected_view(camera, 0, 46)
        png.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changed"):
            cloud.choice(args)

    def test_verified_local_store(self):
        arc = "Arc_1234567890"
        project = self.root / "project"
        cloud.snapshot.prepare(project)
        cloud.write(project / "stage-state.json", self.base)
        (project / "Content/StudioStage.umap").write_bytes(b"level")
        (project / "Content" / (arc + ".uasset")).write_bytes(b"sequence")
        source = self.root / "worker"
        take = cloud.snapshot.save(project, source, arc)["snapshot"]

        def fetch(entry, file, sha):
            return (source / sha).read_bytes()

        with patch.object(cloud, "download", side_effect=fetch):
            with self.assertRaisesRegex(ValueError, "differs"):
                cloud.backup(self.entry, take, dict(arc=arc, scene={}))
            self.assertFalse((self.root / "store" / take).exists())
            dest = cloud.backup(self.entry, take, dict(arc=arc, scene=self.base))
        restored = cloud.snapshot.restore(self.root / "restore", Path(dest), take)
        self.assertEqual(restored["sequences"], [arc])

    def test_verify_rejects_drift(self):
        decision = dict(
            actors=[{"label": "A"}, {"label": "B"}],
            assets=["one", "two"],
            scene=self.base,
        )
        cloud.verify_state(dict(decision, actors=decision["actors"][::-1]), decision)
        for key in ("actors", "scene", "assets"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                cloud.verify_state(dict(decision, **{key: []}), decision)

    def test_retry_download_without_second_publication(self):
        import json
        import time

        decision = dict(arc="Arc_1234567890", actors=[], assets=[], scene=self.base)
        entry = dict(self.entry, expires=time.time() + 1800)
        take = "a" * 64
        with (
            patch.object(cloud, "job_result", return_value=decision) as job,
            patch.object(
                cloud, "remote", side_effect=["", json.dumps(dict(snapshot=take))]
            ) as remote,
            patch.object(cloud.time, "sleep"),
            patch.object(
                cloud, "backup", side_effect=[TimeoutError(), "local"]
            ) as backup,
        ):
            with self.assertRaises(TimeoutError):
                cloud.publish_take(entry, decision)
            result = cloud.publish_take(entry, decision)
            self.assertEqual(result["snapshot"], take)
            self.assertEqual(result["store"], "local")
            with self.assertRaisesRegex(ValueError, "different selection"):
                cloud.publish_take(entry, dict(decision, arc="Arc_0000000000"))
            self.assertEqual(backup.call_count, 2)
            self.assertEqual(remote.call_count, 2)
            job.assert_called_once()

    def test_radio_stage_transport(self):
        import json

        scene = cloud.read(cloud.EXAMPLE / "radio.json")
        self.assertEqual(len(cloud.stage_plan(scene)), 9)
        with patch.object(cloud, "job_result", return_value={"scene": scene}) as job:
            cloud.apply_stage(self.entry, scene)
            parts = job.call_args.args[1]
            self.assertEqual(parts[:2], ["apply", "--"])
            self.assertTrue(all(len(x) <= 3500 for x in parts))
            self.assertEqual(json.loads("".join(parts[2:])), scene)

    def test_select_requires_matching_first_frame_and_asset(self):
        arc = "Arc_0123456789"
        asset = f"/Game/{arc}.{arc}"
        scene = self.scenes["view2"]
        decision = dict(scene=scene, degrees=-16, lease="fresh")
        motion = dict(sequence=asset, frames=150, first=scene["Camera"], degrees=-16)
        state = dict(scene=scene, assets=[asset], actors=[])
        with (
            patch.object(cloud, "apply_stage"),
            patch.object(cloud, "media", return_value={}),
            patch.object(cloud, "job_result") as job,
        ):
            job.side_effect = [{}, dict(motion, first=self.base["Camera"])]
            with self.assertRaises(RuntimeError):
                cloud.select(self.entry, decision)
            job.side_effect = [{}, motion, dict(state, assets=[])]
            with self.assertRaises(RuntimeError):
                cloud.select(self.entry, decision)
            self.assertFalse(list(self.root.glob("*.json")))
            job.side_effect = [{}, motion, state]
            result = cloud.select(self.entry, decision)
            self.assertEqual(cloud.read(Path(result["journal"]))["arc"], arc)

    def test_blank_boot_ignores_non_snapshot_records(self):
        import json
        import time

        entry = dict(self.entry, started=time.time(), expires=time.time() + 1800)
        lines = [dict(launched=False, elapsed_s=350), dict(ready_for_test=True)]
        with (
            patch.object(cloud, "upload") as upload,
            patch.object(cloud.time, "sleep"),
            patch.object(
                cloud,
                "remote",
                side_effect=[
                    cloud.provider.HostNotReady(),
                    cloud.provider.HostNotReady(),
                    "",
                    cloud.provider.HostNotReady(),
                    "ready",
                    json.dumps(dict(build=61469031, startup_s=20)),
                    "\n".join(map(json.dumps, lines)),
                ],
            ),
        ):
            result = cloud.boot(entry, b"bundle")
        upload.assert_called_once()
        self.assertEqual(result["project_s"], 0)
        self.assertEqual(result["engine_s"], 350)

    def test_startup_reconnect_does_not_repeat_upload(self):
        import time

        entry = dict(self.entry, started=time.time(), expires=time.time() + 1800)
        with (
            patch.object(cloud, "upload") as upload,
            patch.object(cloud.time, "sleep"),
            patch.object(cloud, "remote", side_effect=[
                cloud.provider.HostNotReady(), cloud.provider.HostNotReady(),
                "", cloud.provider.HostNotReady(), "failed-snapshot"
            ]),
            self.assertRaisesRegex(RuntimeError, "startup failed"),
        ):
            cloud.boot(entry, b"bundle")
        upload.assert_called_once()

    def test_partial_upload_is_never_retried(self):
        import time

        entry = dict(self.entry, started=time.time(), expires=time.time() + 1800)
        with (
            patch.object(cloud, "upload", side_effect=cloud.provider.HostNotReady()) as upload,
            patch.object(cloud, "remote", return_value=""),
            self.assertRaisesRegex(RuntimeError, "Interrupted upload"),
        ):
            cloud.boot(entry, b"bundle")
        upload.assert_called_once()

    def test_disconnect_before_publication_receipt(self):
        import json
        import time

        decision = dict(arc="Arc_1234567890", actors=[], assets=[], scene=self.base)
        entry = dict(self.entry, expires=time.time() + 1800)
        take = "a" * 64
        with (
            patch.object(cloud, "job_result", return_value=decision) as job,
            patch.object(
                cloud,
                "remote",
                side_effect=[
                    TimeoutError(),
                    decision["arc"],
                    json.dumps(dict(snapshot=take)),
                ],
            ) as remote,
            patch.object(cloud.time, "sleep"),
            patch.object(cloud, "backup", return_value="local"),
        ):
            with self.assertRaises(TimeoutError):
                cloud.publish_take(entry, decision)
            self.assertFalse((self.root / "fresh.json").exists())
            with self.assertRaisesRegex(ValueError, "pending"):
                cloud.publish_take(entry, dict(decision, arc="Arc_0000000000"))
            result = cloud.publish_take(entry, decision)
            self.assertEqual(result["snapshot"], take)
            self.assertFalse((self.root / "fresh.pending.json").exists())
            self.assertEqual(
                sum(call.args[1][-1] == "stop" for call in remote.call_args_list), 1
            )
            job.assert_called_once()

    def test_interrupted_local_snapshot_keeps_earlier_take(self):
        project = self.root / "film"
        store = self.root / "store"
        cloud.snapshot.prepare(project)
        cloud.write(project / "stage-state.json", self.base)
        level = project / "Content/StudioStage.umap"
        level.write_bytes(b"first")
        first = cloud.snapshot.save(project, store)["snapshot"]
        level.write_bytes(b"second")
        real_publish = cloud.snapshot.publish

        def fail_index(folder, source, sha):
            if isinstance(source, bytes):
                raise InterruptedError()
            return real_publish(folder, source, sha)

        with patch.object(cloud.snapshot, "publish", side_effect=fail_index):
            with self.assertRaises(InterruptedError):
                cloud.snapshot.save(project, store)
        restored = self.root / "restored"
        cloud.snapshot.restore(restored, store, first)
        self.assertEqual((restored / "Content/StudioStage.umap").read_bytes(), b"first")
        second = cloud.snapshot.save(project, store)["snapshot"]
        self.assertNotEqual(first, second)
        self.assertEqual(cloud.snapshot.save(restored, store)["snapshot"], first)

    def test_journal_cannot_substitute_another_sequence(self):
        arc = "Arc_1234567890"
        asset = f"/Game/{arc}.{arc}"
        motion = dict(sequence=asset, frames=150, first=self.base["Camera"], degrees=20)
        decision = dict(
            scene=self.base, arc=arc, motion=motion, assets=[asset], degrees=20
        )
        cloud.validate_decision(decision)
        for key, value in (("arc", "Arc_0000000000"), ("degrees", 19), ("assets", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                cloud.validate_decision(dict(decision, **{key: value}))

    def test_performer_requires_named_export_hash_and_permission(self):
        path = self.root / "Beacon.fbx"
        data = b"Kaydara FBX Binary  " + b"ab" * 20000
        path.write_bytes(data)
        expected = cloud.digest(path)
        self.assertEqual(cloud.performer_source(path, expected), data)
        linked = self.root / "link"
        linked.mkdir()
        (linked / path.name).symlink_to(path)
        for file, sha in (
            (linked / path.name, expected),
            (path, "0" * 64),
            (self.root / "studio.blend", expected),
        ):
            with self.assertRaises(ValueError):
                cloud.performer_source(file, sha)
        with patch.object(cloud, "remote", return_value="bad  file") as remote:
            with self.assertRaisesRegex(ValueError, "digest"):
                cloud.send_performer(self.entry, data, expected)
            self.assertFalse(
                any("ln" in call.args[1] for call in remote.call_args_list)
            )
            self.assertLessEqual(
                max(len(arg) for call in remote.call_args_list for arg in call.args[1]),
                3800,
            )
        with (
            patch.object(cloud.provider, "api") as api,
            patch("sys.stderr"),
            patch.object(
                sys, "argv", ["cloud", "perform", str(path), "--sha256", expected]
            ),
        ):
            with self.assertRaises(SystemExit):
                cloud.main()
            api.assert_not_called()

    def test_step_source_checked_before_provider(self):
        path = self.root / "Beacon.fbx"
        path.write_bytes(b"Kaydara FBX Binary  step")
        cloud.write(self.root / "source.json", dict(samples=[]))
        args = [
            "cloud",
            "perform",
            str(path),
            "--step",
            "--sha256",
            cloud.digest(path),
            "--allow-upload",
        ]
        with (
            patch.object(sys, "argv", args),
            patch.object(cloud.provider, "api") as api,
            patch.object(cloud, "send_performer") as send,
        ):
            with self.assertRaisesRegex(ValueError, "301"):
                cloud.main()
            api.assert_not_called()
            send.assert_not_called()

    def test_step_contact_before_sequences(self):
        from step_motion import stride

        scene = cloud.read(cloud.EXAMPLE / "step.json")
        plane = scene["Sensor"]["position"][1] - scene["Sensor"]["scale"][1] * 50
        samples, source = [], []
        for i in range(300):
            x, feet = stride(i % 150)
            hold = 92 <= i < 112 or 254 <= i < 274
            pose = dict(
                Anchor=[0, x, 0],
                Pad=[0, plane if hold else plane - 1, 49],
                Wrist=[0, 90, 49],
            )
            for side, (a, z) in feet.items():
                pose["Foot" + side] = [0, a, z]
            samples.append(pose)
            source.append({k: [b, a, c] for k, (a, b, c) in pose.items()})
            source[-1]["Furthest"] = source[-1]["Pad"]
        source.append(source[-1])
        cloud.check_step.preflight(source, scene["Sensor"])
        rig = dict(
            joints="Anchor Chest Head Eyes Smile Shoulder Elbow Wrist Pad LeftArm FootL LegL FootR LegR".split(),
            slots="Marigold Graphite Lagoon Porcelain Ice".split(),
            seconds=10,
            bounds=[25, 35, 52],
        )
        assets = ["/Game/Arc_" + c * 10 + ".Arc_" + c * 10 for c in "ab"]
        keys = [
            dict(
                sequence=asset,
                frames=150,
                first=scene["Camera"],
                last=scene["Camera"],
                degrees=0,
            )
            for asset in assets
        ]
        final = dict(scene=scene, actors=[dict(label="Beacon")], assets=assets)
        responses = [{"scene": {}}, rig, {}, dict(samples=samples), *keys, final]
        with (
            patch.object(cloud, "send_performer") as send,
            patch.object(cloud, "apply_stage"),
            patch.object(cloud, "job_result", side_effect=responses) as job,
        ):
            result = cloud.perform(self.entry, b"fbx", "sha", scene, step_source=source)
            send.assert_called_once_with(self.entry, b"fbx", "sha")
            self.assertEqual(job.call_args_list[3].args[1], ["sample"])
            self.assertEqual(result["contact"]["contact_samples"], 40)
            folder = Path(result["evidence"])
            self.assertEqual(cloud.read(folder / "imported.json")["samples"], samples)
            self.assertFalse((folder / "source.json").exists())
            for label in ("prompt", "pause"):
                self.assertEqual(
                    cloud.read(Path(result[label]["journal"]))["contact"],
                    result["contact"],
                )
        samples[254]["Pad"][1] -= 0.01
        with (
            patch.object(cloud, "send_performer"),
            patch.object(cloud, "apply_stage"),
            patch.object(cloud, "job_result", side_effect=responses) as job,
        ):
            with self.assertRaisesRegex(ValueError, "timing at frame 254") as failed:
                cloud.perform(self.entry, b"fbx", "sha", scene, step_source=source)
            self.assertEqual(job.call_count, 4)
            saved = Path(str(failed.exception).split("step evidence in ")[1])
            self.assertEqual(cloud.read(saved / "imported.json")["samples"], samples)
            self.assertEqual(cloud.read(saved / "stage.json")["fbx_sha256"], "sha")
            self.assertFalse((saved / "contact.json").exists())

    def test_performer_does_not_replace_an_existing_stage(self):
        with (
            patch.object(cloud, "job_result", return_value={"scene": self.base}),
            patch.object(cloud, "send_performer") as send,
        ):
            with self.assertRaisesRegex(ValueError, "empty"):
                cloud.perform(self.entry, b"", "", self.base)
            send.assert_not_called()

    def test_performer_choices_share_camera_and_rig(self):
        scene = cloud.read(cloud.EXAMPLE / "beacon.json")
        rig = dict(
            joints="Anchor Chest Head Eyes Smile Shoulder Elbow Wrist".split(),
            slots="Marigold Graphite Lagoon Porcelain Ice".split(),
            seconds=10,
            bounds=[25, 38, 52],
        )
        assets = ["/Game/Arc_" + c * 10 + ".Arc_" + c * 10 for c in "ab"]
        keys = [
            dict(sequence=asset, frames=150, first=scene["Camera"], degrees=0)
            for asset in assets
        ]
        final = dict(scene=scene, actors=[dict(label="Beacon")], assets=assets)
        with (
            patch.object(cloud, "send_performer"),
            patch.object(cloud, "apply_stage"),
            patch.object(
                cloud, "job_result", side_effect=[{"scene": {}}, rig, {}, *keys, final]
            ) as job,
        ):
            result = cloud.perform(self.entry, b"", "x", scene)
            self.assertEqual(
                [x.args[1][-1] for x in job.call_args_list[3:5]], ["prompt", "pause"]
            )
            for name in ("prompt", "pause"):
                record = cloud.read(Path(result[name]["journal"]))
                self.assertEqual(record["reading"], name)
                self.assertEqual(record["scene"], scene)
                self.assertEqual(record["assets"], assets)
                self.assertEqual(record["rig"], rig)


class BeaconChecks(unittest.TestCase):
    def test_motion_checks_discriminate_ear_and_hand(self):
        import importlib.util
        import numpy as np

        spec = importlib.util.spec_from_file_location(
            "check_beacon", cloud.EXAMPLE / "check_beacon.py"
        )
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)

        def frames(delay):
            for i in range(150):
                frame = np.full((270, 480, 3), 120, dtype=np.uint8)
                frame[239:242, 205:268] = 0
                frame[104:118, 280:291] = [255, 120, 0]
                if i != 23:
                    frame[80:90, 215:229] = 255
                if 41 + delay <= i <= 105 + delay:
                    frame[120:135, 309:318] = [255, 120, 0]
                yield frame

        for offset in (0, 20):
            row = check.measure(frames(offset))
            self.assertTrue(check.matches(row, offset))
            self.assertFalse(check.matches(row, 20 - offset))
            self.assertFalse(check.matches(dict(row, feet_max=[244, 241]), offset))
            self.assertFalse(check.matches(dict(row, closed=[]), offset))
