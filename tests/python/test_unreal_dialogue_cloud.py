"""Offline checks for approved HD dialogue intervals."""

import argparse
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_cloud as cloud


class DialogueCloud(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        home = patch.object(cloud, "HOME", root)
        home.start()
        self.addCleanup(home.stop)
        self.entry = dict(name="studio-ue-" + "0" * 16, id="example")
        self.receipt = root / (self.entry["name"] + ".cast.json")
        file = root / "Beacon.fbx"
        file.write_bytes(b"Kaydara FBX Binary  " + bytes(2**21))
        stage = root / "shot.json"
        self.camera = dict(
            type="camera", position=[-90, 0, 50], target=[0, 0, 50], lens=40
        )
        cloud.write(stage, dict(Camera=self.camera))
        self.args = argparse.Namespace(
            stage=stage,
            stage_sha256=cloud.digest(stage),
            cast=file,
            sha256=cloud.digest(file),
            bounds=[4, 54],
            clip_start=185,
            degrees=-6,
        )
        self.rig = dict(seconds=30, joints=["Head"], slots=["Ice"])
        self.motion = dict(
            first=self.camera,
            frames=150,
            clip_start=185,
            degrees=-6,
            sequence="/Game/Arc_123456789a.Arc_123456789a",
        )

    def test_isolated_limits(self):
        a = self.args
        with self.assertRaises(ValueError):
            cloud.performer_source(a.cast, a.sha256)
        self.assertEqual(cloud.dialogue_inputs(a)[1], a.cast.read_bytes())
        for field, value in [
            ("sha256", "0" * 64),
            ("stage_sha256", "1" * 64),
            ("degrees", 46),
            ("bounds", [9, 9]),
            ("clip_start", -1),
        ]:
            with self.subTest(field), self.assertRaises(ValueError):
                cloud.dialogue_inputs(argparse.Namespace(**{**vars(a), field: value}))
        with a.cast.open("ab") as f:
            f.truncate(8 * 1024 * 1024 + 1)
        a.sha256 = cloud.digest(a.cast)
        with self.assertRaises(ValueError):
            cloud.dialogue_inputs(a)

    def test_upload_once_and_check_reuse(self):
        a = self.args
        scene, data = cloud.dialogue_inputs(a)
        with (
            patch.object(cloud, "job_result") as job,
            patch.object(cloud, "send_performer") as send,
            patch.object(cloud, "media") as movie,
            patch.object(cloud, "remote") as remote,
        ):
            job.side_effect = [
                dict(scene={}),
                dict(scene=scene),
                self.rig,
                {},
                self.motion,
            ]
            result = cloud.dialogue_shot(self.entry, a, scene, data)
            self.assertEqual(result["rig"]["seconds"], 30)
            movie.assert_called_once_with(self.entry, "Arc_123456789a", hd_bounds=[4, 54])
            a.cast = None
            remote.return_value = a.sha256 + "  file"
            job.side_effect = [dict(scene=scene), {}, self.motion]
            cloud.dialogue_shot(self.entry, a, *cloud.dialogue_inputs(a))
            send.assert_called_once_with(self.entry, data, a.sha256)
            remote.return_value = "bad  file"
            with self.assertRaisesRegex(ValueError, "worker FBX"):
                cloud.dialogue_shot(self.entry, a, scene, None)
            self.receipt.unlink()
            job.side_effect = [dict(scene=scene)]
            with self.assertRaisesRegex(ValueError, "empty stage"):
                cloud.dialogue_shot(self.entry, a, scene, data)
            self.assertEqual(send.call_count, 1)

    def test_preserve_cast_after_failed_sequence(self):
        a = self.args
        scene, data = cloud.dialogue_inputs(a)
        rig = self.rig
        with (
            patch.object(cloud, "job_result") as job,
            patch.object(cloud, "send_performer") as send,
            patch.object(cloud, "media"),
            patch.object(cloud, "remote", return_value=a.sha256 + "  file"),
        ):
            job.side_effect = [
                dict(scene={}), dict(scene=scene), rig, {}, TimeoutError()
            ]
            with self.assertRaises(TimeoutError):
                cloud.dialogue_shot(self.entry, a, scene, data)
            saved = cloud.read(self.receipt)
            self.assertEqual(saved["rig"], rig)
            self.assertEqual(saved["state"], "saved")
            job.side_effect = [dict(scene=scene), {}, self.motion]
            cloud.dialogue_shot(self.entry, a, scene, None)
            send.assert_called_once()
            self.assertEqual(cloud.read(self.receipt), saved)
        with patch.object(cloud, "remote") as remote:
            for field in ("pod", "lease", "fbx_sha256", "rig"):
                cloud.write(self.receipt, {**saved, field: None})
                with self.assertRaisesRegex(ValueError, "receipt"):
                    cloud.dialogue_shot(self.entry, a, scene, None)
            remote.assert_not_called()

    def test_cast_needs_evidence(self):
        for bad in (dict(ok=True), dict(self.rig, slots=[]), dict(self.rig, seconds=0)):
            self.assertFalse(cloud.complete_cast(bad))

    def test_partial_cast_cannot_be_reused(self):
        a = self.args
        scene, data = cloud.dialogue_inputs(a)
        with (
            patch.object(cloud, "job_result") as job,
            patch.object(cloud, "send_performer") as send,
            patch.object(cloud, "remote") as remote,
        ):
            with self.assertRaisesRegex(ValueError, "receipt"):
                cloud.dialogue_shot(self.entry, a, scene, None)
            for state, results in (("pending", []), ("imported", [self.rig])):
                self.receipt.unlink(missing_ok=True)
                job.side_effect = [
                    dict(scene={}), dict(scene=scene), *results, TimeoutError()
                ]
                with self.assertRaises(TimeoutError):
                    cloud.dialogue_shot(self.entry, a, scene, data)
                self.assertEqual(cloud.read(self.receipt)["state"], state)
                with self.assertRaisesRegex(ValueError, "receipt"):
                    cloud.dialogue_shot(self.entry, a, scene, None)
                with self.assertRaisesRegex(ValueError, "empty stage"):
                    cloud.dialogue_shot(self.entry, a, scene, data)
            remote.assert_not_called()
            self.assertEqual(send.call_count, 2)

    def test_reject_wrong_render_before_download(self):
        with patch.object(
            cloud,
            "job_result",
            return_value=dict(profile="hd", fps=30, first=5, stop=55, frames=50),
        ) as job:
            with self.assertRaisesRegex(RuntimeError, "interval"):
                cloud.media({}, "Arc_123456789a", hd_bounds=[4, 54])
            job.assert_called_once_with(
                {},
                ["render", "Arc_123456789a", "--profile", "hd", "--bounds", "4", "54"],
            )
