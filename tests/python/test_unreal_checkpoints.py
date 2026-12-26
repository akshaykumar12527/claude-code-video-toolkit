"""Offline rehearsal with real controller locks, snapshots and chunk assembly."""

import argparse
import base64
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_cloud as cloud
import unreal_controller as studio
import unreal_snapshot as snapshot


class Checkpoints(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.enterContext(patch.object(cloud, "HOME", home))
        self.stage = home / "worker/film"
        self.worker = self.stage.parent / "store"
        self.local = home / "laptop"
        studio.prepare(self.stage)
        studio.write(
            self.stage / "stage-state.json", studio.read(studio.EXAMPLE / "stage.json")
        )
        (self.stage / "Content/StudioStage.umap").write_bytes(b"map")
        self.base = snapshot.save(self.stage, self.local)["snapshot"]
        self.entry = dict(
            status="allocated",
            id="test",
            name="studio-ue-0123456789abcdef",
            take=self.base,
        )
        run = "a" * 32
        self.box = self.stage / "Saved/Studio" / run
        self.box.mkdir(parents=True)
        studio.write(self.stage / "session.json", dict(run=run))
        self.first, self.second = "Arc_a012345678", "Arc_b012345678"
        self.jobs, self.downloads = [], []
        self.interrupt = False
        self.enterContext(patch.object(cloud, "remote", self.remote))
        self.enterContext(patch.object(cloud, "job_result", self.job))

    def remote(self, entry, command):
        self.assertEqual(entry, self.entry)
        args = command[len(cloud.USER) :]
        if args[0] == "stat":
            self.downloads.append(args[-1])
            return str((self.worker / Path(args[-1]).name).stat().st_size)
        self.assertIn("dd ", args[2])
        if self.interrupt and args[-1] == "1":
            raise TimeoutError("second chunk")
        with (self.worker / Path(args[-2]).name).open("rb") as stream:
            stream.seek(480000 * int(args[-1]))
            return base64.b64encode(stream.read(480000)).decode()

    def job(self, entry, args):
        self.jobs.append(args[0])
        if args[0] == "retake":
            return dict(
                sequence=f"/Game/{self.arc}.{self.arc}",
                clip_start=0,
                degrees=4,
                first={"push_percent": 5},
            )
        self.assertEqual(args, ["checkpoint-sequence", self.arc])
        (self.box / "heartbeat").touch()
        state = dict(assets=[f"/Game/{self.arc}.{self.arc}"])
        with patch.object(studio, "request", return_value=state):
            return studio.execute(
                argparse.Namespace(project=self.stage, op=args[0], sequence=args[1])
            )

    def edit(self, arc, parent, data):
        self.arc = arc
        cloud.create_retake(
            self.entry,
            argparse.Namespace(
                changes='{"push_percent":5}', clip_start=0, degrees=4, parent=parent
            ),
        )
        (self.stage / f"Content/{arc}.uasset").write_bytes(data)

    def receive(self, arc, parent):
        return cloud.checkpoint_sequence(self.entry, self.local, arc, parent)[
            "snapshot"
        ]

    def roundtrip(self, take, label):
        dest = cloud.HOME / label
        snapshot.restore(dest, self.local, take)
        self.assertEqual(
            snapshot.save(dest, cloud.HOME / "independent")["snapshot"], take
        )

    def test_two_edits_interrupt_retry_and_restore(self):
        self.edit(self.first, None, b"one")
        first = self.receive(self.first, self.base)
        self.assertEqual(self.receive(self.first, self.base), first)
        self.assertEqual(len(self.downloads), 2)
        with self.assertRaisesRegex(ValueError, "latest checkpoint"):
            self.edit(self.second, self.base, b"bad")
        self.edit(self.second, first, b"second" * 90000)
        for arc, parent in [(self.first, first), (self.second, self.base)]:
            with self.assertRaisesRegex(ValueError, "Wrong checkpoint"):
                self.receive(arc, parent)
        before = set(self.local.iterdir())
        self.interrupt = True
        with self.assertRaisesRegex(TimeoutError, "second chunk"):
            self.receive(self.second, first)
        self.assertEqual(before, set(self.local.iterdir()))
        self.roundtrip(first, "after-interrupt")
        with self.assertRaisesRegex(ValueError, "already attempted"):
            self.edit(self.second, first, b"bad")
        self.interrupt = False
        second = self.receive(self.second, first)
        self.assertEqual(self.jobs, ["retake", "checkpoint-sequence"] * 2)
        self.assertEqual(self.downloads[2:4], self.downloads[4:6])
        self.assertEqual(len(set(self.downloads)), 4)
        self.assertEqual(len(set(self.local.iterdir()) - before), 2)
        self.assertEqual(
            snapshot.sequences(snapshot.inventory(self.local, second)),
            [self.first, self.second],
        )
        for take in (self.base, first, second):
            self.roundtrip(take, take)
        self.assertFalse((self.box / "stop").exists())
        self.assertTrue((self.stage / "session.json").exists())

    def test_failure_after_package_before_index(self):
        self.edit(self.first, None, b"one")
        publish = snapshot.publish

        def interrupted(store, source, digest):
            if store == self.local and source != b"one":
                raise OSError("index interrupted")
            return publish(store, source, digest)

        with patch.object(snapshot, "publish", interrupted):
            with self.assertRaisesRegex(OSError, "index interrupted"):
                self.receive(self.first, self.base)
        candidate = studio.read(cloud.retake_marker(self.entry))["candidate"]
        self.assertFalse((self.local / candidate).exists())
        self.roundtrip(self.base, "prior")
        self.assertEqual(self.receive(self.first, self.base), candidate)
        self.roundtrip(candidate, "retry")

    def test_busy_or_incomplete_stage(self):
        self.edit(self.first, None, b"one")
        for path, error, message in (
            (self.box / "request.json", RuntimeError, "busy or stopping"),
            (self.box / "stop", RuntimeError, "busy or stopping"),
            (self.stage / ".save-pending", ValueError, "Incomplete level save"),
        ):
            path.touch()
            with self.assertRaisesRegex(error, message):
                self.receive(self.first, self.base)
            path.unlink()
        self.assertFalse(self.downloads)
        with self.assertRaisesRegex(ValueError, "Stop the studio"):
            snapshot.save(self.stage, self.worker)
        self.roundtrip(self.receive(self.first, self.base), "unblocked")

    def test_rejected_delta_can_rescan_without_reauthoring(self):
        self.edit(self.first, None, b"one")
        extra = self.stage / "Content/unexpected.uasset"
        extra.write_bytes(b"unexpected")
        with self.assertRaisesRegex(cloud.RejectedDelta, "only one"):
            self.receive(self.first, self.base)
        receipt = studio.read(cloud.retake_marker(self.entry))
        self.assertNotIn("candidate", receipt)
        self.assertFalse((self.local / receipt["rejected"][0]).exists())
        with self.assertRaisesRegex(ValueError, "already attempted"):
            self.edit(self.first, None, b"duplicate")
        extra.unlink()
        self.roundtrip(self.receive(self.first, self.base), "corrected")
        self.assertEqual(
            self.jobs, ["retake", "checkpoint-sequence", "checkpoint-sequence"]
        )

    def test_cli_advances_only_with_explicit_parent(self):
        self.edit(self.first, None, b"one")
        studio.write(
            cloud.HOME / "pod-receipts.json",
            [self.entry],
        )
        self.enterContext(patch.object(cloud, "check"))
        with patch.object(
            sys,
            "argv",
            [
                "cloud",
                "checkpoint-sequence",
                self.first,
                "--parent",
                self.base,
                "--store",
                str(self.local),
            ],
        ):
            first = cloud.main()["snapshot"]
        self.arc = self.second
        args = [
            "cloud",
            "retake",
            '{"push_percent":5}',
            "--degrees",
            "4",
            "--clip-start",
            "0",
            "--allow-upload",
        ]
        with (
            patch.object(sys, "argv", args),
            self.assertRaisesRegex(ValueError, "latest checkpoint"),
        ):
            cloud.main()
        with patch.object(sys, "argv", args + ["--parent", first]):
            self.assertEqual(
                cloud.main()["sequence"], f"/Game/{self.second}.{self.second}"
            )
        self.assertEqual(studio.read(cloud.retake_marker(self.entry))["parent"], first)

    def test_lost_author_reply_then_stopped_final_return(self):
        with patch.object(cloud, "job_result", side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.edit(self.first, None, b"one")
        (self.stage / f"Content/{self.first}.uasset").write_bytes(b"one")
        first = self.receive(self.first, self.base)
        self.edit(self.second, first, b"two")
        stopped = []
        assets = [f"/Game/{arc}.{arc}" for arc in (self.first, self.second)]
        transfer = self.remote

        def remote(entry, command):
            if "return-request" in command[-1]:
                return ""
            if command[-1] == "stop":
                self.assertIn(self.second, command)
                (self.stage / "session.json").unlink()
                stopped.append(snapshot.save(self.stage, self.worker)["snapshot"])
                return ""
            return transfer(entry, command)

        with (
            patch.object(cloud, "remote", remote),
            patch.object(
                cloud, "job_result", return_value=dict(assets=assets)
            ) as inspect,
            patch.object(
                cloud, "publication_result", side_effect=lambda entry: stopped[0]
            ),
        ):
            receipt = cloud.return_sequence(self.entry, self.local, self.second, first)
        inspect.assert_called_once_with(self.entry, ["inspect"])
        self.assertEqual(stopped, [receipt["snapshot"]])
        self.assertEqual(receipt["parent"], first)
        self.roundtrip(receipt["snapshot"], "final")
