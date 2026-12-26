"""Private reference controls and timing checks without an editor or rental."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import argparse

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "examples/unreal-studio"))
import reference as ref
import unreal_cloud as cloud


class Reference(unittest.TestCase):
    def test_edit_matches_recipe(self):
        plan = ref.studio.read(ref.HERE / "shot-plan.json")
        self.assertEqual(ref.CUTS, plan["cuts"])
        for label in ref.VIEWS:
            self.assertEqual(ref.STARTS[label], plan["setups"][label]["start"])
            self.assertEqual(ref.scene(label)["Camera"]["exposure_bias"], 0)
        self.assertEqual(ref.CUES, [frame for frame, _ in ref.CUTS[1:]])

    def test_sound(self):
        signal = ref.cue()
        self.assertEqual(len(signal), 480000)
        self.assertEqual(len(ref.check_sound(signal)), 3)
        for incorrect in (np.roll(signal, 3200), np.zeros_like(signal), signal[:-3200]):
            with self.assertRaises(ValueError):
                ref.check_sound(incorrect)

    def test_no_lease_without_blank(self):
        with patch.object(cloud.provider, "api") as api:
            with self.assertRaisesRegex(ValueError, "blank"):
                cloud.allocate(argparse.Namespace(reference=True, blank=False), [])
            api.assert_not_called()

    def test_reference_preserves_termination(self):
        args = argparse.Namespace(
            take=None, idle_timeout=600, max_seconds=3600, reference=True
        )
        entry = dict(
            name="test",
            locations=["EUR-IS-1"],
            model="model",
            deadline="fixed",
            volume="vol",
        )
        body = cloud.body(args, entry, "hash")
        self.assertEqual(body["cmd"][-1], "reference")
        self.assertEqual(body["stopAt"], "fixed")
        self.assertEqual(body["entrypoint"][:2], ["/usr/bin/timeout", "3510"])
        self.assertTrue(body["restarts"]["terminateOnExit"])
        self.assertEqual(body["ports"], [])

    def test_reference_client_guards(self):
        import reference_client as client

        entry = dict(
            status="ready", take=None, name="one", expires=2000, reference=True
        )
        with (
            patch.object(client.time, "time", return_value=100),
            patch.object(cloud, "read", return_value=[entry]),
            patch.object(cloud, "check", return_value="RUNNING"),
            patch.object(cloud, "remote", return_value="started") as remote,
        ):
            with self.assertRaises(ValueError):
                client.worker("wrong")
            with self.assertRaises(ValueError):
                client.launch(entry, "unknown")
            remote.assert_not_called()
            self.assertEqual(client.worker("one"), entry)
            self.assertEqual(client.launch(entry, "prepare"), "started")
            self.assertIn("reference.py prepare", remote.call_args.args[1][-1])
            entry["expires"] = 150
            with self.assertRaises(RuntimeError):
                client.worker("one")

    def test_scoped_destination_and_resume(self):
        import tempfile
        import reference_client as client

        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "private"
            client.destination(folder, "one")
            client.destination(folder, "one")
            with self.assertRaises(ValueError):
                client.destination(folder, "two")
            (folder / "store").rmdir()
            (folder / "store").symlink_to(work, target_is_directory=True)
            with self.assertRaises(ValueError):
                client.destination(folder, "one")

    def test_rate_limit_and_expiry(self):
        from unittest.mock import Mock
        import reference_client as client

        read = Mock(side_effect=[cloud.provider.ProviderError("POST", 429), b"ok"])
        with (
            patch.object(client.time, "sleep") as pause,
            patch.object(client.time, "time", return_value=30),
        ):
            self.assertEqual(client.checked_read({"expires": 300}, read), b"ok")
            pause.assert_called_once_with(1)
            with self.assertRaises(TimeoutError):
                client.checked_read({"expires": 149}, read)
            self.assertEqual(read.call_count, 2)

    def test_chart_failure_blocks_setup(self):
        with (
            patch.object(ref, "sequence", return_value="arc"),
            patch.object(ref, "render", return_value={"directory": "test"}),
            patch.object(ref.check_linear, "read_rgb", return_value=None),
            patch.object(
                ref.check_linear, "measure", return_value={"chip": {"passed": False}}
            ),
        ):
            with self.assertRaisesRegex(ValueError, "chart failed"):
                ref.chart(Path("project"))

    def test_preview_keeps_verified_snapshot_and_rejects_changes(self):
        import tempfile
        import hashlib
        import json
        import reference_client as client

        def digest(data):
            return hashlib.sha256(data).hexdigest()

        asset = b"fixture"
        sha = digest(asset)
        index = json.dumps(
            {
                "format": 1,
                "files": {"Content/StudioStage.umap": sha, "stage-state.json": sha},
            }
        ).encode()
        take = digest(index)
        objects = {
            "take.json": json.dumps({"snapshot": take}).encode(),
            "chart.json": b"[]",
            "arcs.json": b"{}",
            "pilot.mp4": b"pilot",
            "store/" + take: index,
            "store/" + sha: asset,
        }

        def output(path):
            return objects[path.removeprefix("/home/ue4/reference/")]

        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(client, "shell"),
            patch.object(
                cloud, "remote", side_effect=lambda e, cmd: digest(output(cmd[-1]))
            ),
            patch.object(
                cloud, "download", side_effect=lambda e, path, expected: output(path)
            ) as download,
        ):
            dest = Path(work) / "reference"
            entry = {"name": "one", "expires": float("inf")}
            client.retrieve(entry, dest, preview=True)
            self.assertEqual(download.call_count, len(objects))
            client.retrieve(entry, dest, preview=True)
            self.assertEqual(download.call_count, len(objects))
            (dest / "store" / sha).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "changed"):
                client.retrieve(entry, dest, preview=True)

    def test_reference_status_survives_editor_stop(self):
        import tempfile

        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(cloud, "HOME", Path(work)),
            patch.object(cloud.provider, "pods", return_value=[dict(id="p")]),
            patch.object(cloud, "check", return_value="RUNNING"),
            patch.object(cloud, "remote", side_effect=AssertionError),
            patch.object(sys, "argv", ["unreal_cloud.py", "status"]),
        ):
            cloud.write(
                Path(work) / "pod-receipts.json",
                [
                    dict(
                        id="p",
                        name="one",
                        status="ready",
                        deadline="fixed",
                        region="EU",
                        reference=True,
                    )
                ],
            )
            self.assertEqual(cloud.main()["status"], "RUNNING")

    def test_native_error_gate(self):
        import verify_reference as verify

        values = [[0, 0] for _ in range(300)]
        values[92] = [0.00015, 120]
        self.assertEqual(verify.errors_at_cuts(values), [0.00015, 0, 0])
        for bad in ([0.002, 1], [0.00015, 129], [float("nan"), 1]):
            with self.assertRaises(ValueError):
                verify.errors_at_cuts([bad] + values[1:])
        with self.assertRaises(ValueError):
            verify.errors_at_cuts(values[1:])

    def test_second_host_requires_distinct_region_and_frozen_take(self):
        import qualification_client as q

        evidence = cloud.read(q.BASELINE)
        for region in ("", evidence["region"]):
            with self.assertRaisesRegex(ValueError, "data centre"):
                q.package(None, None, region)
        with patch.object(q.verifier, "verify", return_value={"render_id": "other"}):
            with self.assertRaisesRegex(ValueError, "frozen"):
                q.package(None, None, "new")

    def test_unmatched_host_never_reaches_pixel_comparison(self):
        import qualification_client as q

        with (
            patch.object(q.verifier, "verify", return_value={"render_id": "other"}),
            patch.object(ref, "match", side_effect=AssertionError),
            self.assertRaisesRegex(ValueError, "identities"),
        ):
            q.compare(None, None)

    def test_second_host_compares_native_frames_and_cut_windows(self):
        import qualification_client as q

        values = [[0, 0] for _ in range(300)]
        values[151] = [0.0004, 123]
        with (
            patch.object(q.verifier, "verify", return_value=cloud.read(q.BASELINE)),
            patch.object(ref, "match", return_value=values),
        ):
            result = q.compare(Path("a"), Path("b"))
            self.assertEqual(result["seams"], [0, 0, 0.0004])
            self.assertEqual(result["peak"], 123)
            values[299] = [0.0001, 150]
            with self.assertRaises(ValueError):
                q.compare(Path("a"), Path("b"))

    def test_rehearsal_requires_incomplete_save_error(self):
        import qualify

        from unittest.mock import Mock
        qualify.refused(Mock(side_effect=ValueError("Incomplete level save")))
        with self.assertRaisesRegex(RuntimeError, "Accepted"):
            qualify.refused(lambda: None)
        with self.assertRaisesRegex(ValueError, "unrelated"):
            qualify.refused(lambda: int("unrelated"))

    def test_partial_transfer_and_missing_drill_receipt_block_repeat(self):
        import subprocess
        import tempfile
        import reference_client as client

        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "prepare.exit").write_text("0")

            def run_guard(entry, script):
                if "nohup" in script:
                    return "launched"
                subprocess.run(["bash", "-c", script], cwd=folder, check=True,
                               stderr=subprocess.DEVNULL)

            with patch.object(client, "shell", side_effect=run_guard):
                self.assertEqual(client.launch({}, "repeat"), "launched")
                (folder / "frozen").mkdir()
                with self.assertRaises(subprocess.CalledProcessError):
                    client.launch({}, "repeat")
                (folder / "frozen").rename(folder / "pilot")
                (folder / "drills.exit").write_text("1")
                with self.assertRaises(subprocess.CalledProcessError):
                    client.launch({}, "repeat")
                (folder / "drills.exit").write_text("0")
                self.assertEqual(client.launch({}, "repeat"), "launched")

    def test_bad_upload_digest_preserves_pilot_and_never_runs_drills(self):
        import shutil
        import subprocess
        import tempfile
        import qualification_client as q

        if not shutil.which("sha256sum"):
            self.skipTest("requires sha256sum")
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "prepare.exit").write_text("0")
            (folder / "reference").mkdir()

            def package(source, target, region):
                target.write_bytes(b"bad")
                return "0" * 64

            def shell(entry, script):
                subprocess.run(["bash", "-c", script], cwd=folder, check=True,
                               capture_output=True)

            with patch.object(q, "package", package), patch.object(q.client, "shell", shell):
                with self.assertRaises(subprocess.CalledProcessError) as caught:
                    q.stage({"region": "other"}, folder)
            self.assertIn(b"FAILED", caught.exception.stdout)
            self.assertTrue((folder / "reference").is_dir())
            self.assertFalse((folder / "drills.log").exists())
