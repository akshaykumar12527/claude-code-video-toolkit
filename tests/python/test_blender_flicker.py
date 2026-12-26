"""Test the flicker report with incomplete media. No Blender executable needed."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import blender_render as render


class FlickerInputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.clip = self.out / "test.mkv"
        self.clip.touch()
        self.path = self.out / "render_checks.json"
        self.tracks = self.out / "still_points.json"
        self.size = (40, 40)
        self.shots = {"portrait": (self.clip, 31)}
        self.rows = [[n, 0, *([0.5] * 6)] for n in range(32, 42)]
        self.plan = {"objects": ["wall"], "shots": {"portrait": {"frames": [31, 42], "points": self.rows}}}
        self.tracks.write_text(json.dumps(self.plan))

    def report(self, shots=None):
        output = io.StringIO()
        with redirect_stdout(output):
            value = render.report_flicker(self.out, self.shots if shots is None else shots, self.size)
        data = json.loads(self.path.read_text())
        self.assertIs(data["passed"], value)
        return data, output.getvalue()

    def frames(self, count):
        return mock.patch.object(render, "gray_frames", return_value=iter([np.full(self.size, 80)] * count))

    def test_bad_input_replaces_the_previous_clean_report(self):
        with self.frames(12):
            saved, _ = self.report()
        self.assertTrue(saved["passed"])
        self.assertEqual(
            saved["flicker_coverage"]["portrait"],
            {"frames": [31, 42], "measured_frames": 10, "samples": 10},
        )
        for shots in (
            {"portrait": (self.out / "missing.mp4", 31)},
            {"wrong": (self.clip, 31)},
            {},
            {"portrait": (self.clip, 32)},
        ):
            with self.subTest(shots=shots):
                bad, message = self.report(shots)
                self.assertFalse(bad["passed"])
                self.assertIn("flicker_error", bad)
                self.assertNotIn("No flicker", message)
        self.tracks.unlink()
        self.assertFalse(self.report()[0]["passed"])

    def test_check_absolute_last_frame_in_clip_and_film(self):
        for first in (1, 31):
            with self.subTest(first=first):
                clips = {"portrait": (self.clip, first)}
                with self.frames(42 - first):
                    data, _ = self.report(clips)
                    self.assertFalse(data["passed"])
                    self.assertIn("ended at 41", data["flicker_error"])
                with self.frames(50 - first):
                    data, _ = self.report(clips)
                    self.assertTrue(data["passed"])
                    self.assertEqual(data["flicker_coverage"]["portrait"]["samples"], 10)

    def test_coverage_counts_measured_frames_and_multiple_points(self):
        self.rows.extend(self.rows[:3])
        self.plan["light_changes"] = [[36, 36]]
        self.tracks.write_text(json.dumps(self.plan))
        with self.frames(12):
            data, _ = self.report()
        self.assertEqual(data["flicker_coverage"]["portrait"]["measured_frames"], 7)
        self.assertEqual(data["flicker_coverage"]["portrait"]["samples"], 10)
        self.rows.clear()
        self.tracks.write_text(json.dumps(self.plan))
        with self.frames(12):
            data, message = self.report()
        self.assertTrue(data["passed"])
        self.assertIn("Skipped", message)
        self.assertNotIn("No flicker", message)
        self.assertEqual(data["flicker_coverage"]["portrait"]["samples"], 0)

    def test_full_film_uses_the_rendered_shots(self):
        spec = self.out / "demo.json"
        spec.write_text("{}")
        (self.out / "events.json").write_text(json.dumps({"events": [], "score": []}))
        (self.out / "silent.mp4").write_bytes(b"test")
        args = SimpleNamespace(
            spec=spec,
            out=self.out,
            skip_check=True,
            res=None,
            engine=None,
            clips=False,
            shots=None,
            alpha=False,
            no_sound=True,
        )
        checks = {
            "frames": 42,
            "seconds": 1.75,
            "fps": 24,
            "resolution": self.size,
            "shots": [{"id": "earlier", "built_only": True}, {"id": "portrait"}],
        }
        (self.out / "checks.json").write_text(json.dumps(checks))
        with (
            mock.patch.object(render, "need_ffmpeg"),
            mock.patch.object(render, "run_compiler", return_value=checks),
        ):
            with self.frames(42), redirect_stdout(io.StringIO()):
                self.assertEqual(render.render(args), 0)
            report = json.loads(self.path.read_text())
            self.assertEqual(list(report["flicker_coverage"]), ["portrait"])
            checks["shots"][0]["built_only"] = False
            with self.frames(42), redirect_stdout(io.StringIO()):
                self.assertEqual(render.render(args), 1)
            self.assertIn("earlier", json.loads(self.path.read_text())["flicker_error"])

    def test_decoder_limit_includes_lead_in_and_final_neighbour(self):
        for first in (1, 31):
            count = 42 - first + 1
            with self.subTest(first=first):
                proc = mock.Mock(stdout=io.BytesIO(b"x" * (40 * 40 * count)))
                proc.wait.return_value = 0
                with mock.patch.object(render.subprocess, "Popen", return_value=proc) as start:
                    data, _ = self.report({"portrait": (self.clip, first)})
                command = start.call_args.args[0]
                self.assertEqual(command[command.index("-frames:v") + 1], str(count))
                self.assertTrue(data["passed"])
                self.assertEqual(data["flicker_coverage"]["portrait"]["samples"], 10)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_full_and_bounded_reads_of_a_longer_clip(self):
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=s=40x40:r=12",
                "-frames:v",
                "72",
                "-threads",
                "1",
                "-c:v",
                "ffv1",
                "-y",
                str(self.clip),
            ],
            check=True,
        )
        self.assertEqual(len(list(render.gray_frames(self.clip, self.size, limit=12))), 12)
        self.assertEqual(len(list(render.gray_frames(self.clip, self.size))), 72)
        for limit in (False, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                list(render.gray_frames(self.clip, self.size, limit=limit))

    def test_partial_frame_and_decoder_failure(self):
        for raw, code in ((b"x", 0), (b"x" * (40 * 40 * 12), 1)):
            with self.subTest(code=code):
                proc = mock.Mock(stdout=io.BytesIO(raw))
                proc.wait.return_value = code
                with mock.patch.object(render.subprocess, "Popen", return_value=proc):
                    data, _ = self.report()
                self.assertFalse(data["passed"])
                self.assertTrue(proc.stdout.closed)
                proc.wait.assert_called()

    def test_hit_read_error_preserves_the_flicker_failure(self):
        self.path.write_text(json.dumps({"passed": False, "flicker_error": "Incomplete footage"}))
        with mock.patch.object(render, "gray_frames", side_effect=OSError("Decode failure")):
            with redirect_stdout(io.StringIO()):
                ok = render.report_hits(
                    self.out, self.shots, [{"shot": "portrait", "hit": True, "frame": 32}], 24
                )
        self.assertFalse(ok)
        result = json.loads(self.path.read_text())
        self.assertFalse(result["passed"])
        self.assertIn("flicker_error", result)
        self.assertIn("hit_error", result)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_a_gap_in_the_video_cannot_pad_a_short_decode(self):
        # The last frame is at the expected time. The middle six are missing.
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=gray:s=40x40:r=12",
                "-frames:v",
                "6",
                "-vf",
                "setpts=if(lt(N\\,3)\\,PTS\\,PTS+6)",
                "-fps_mode",
                "passthrough",
                "-threads",
                "1",
                "-c:v",
                "ffv1",
                "-y",
                str(self.clip),
            ],
            check=True,
        )
        data, _ = self.report()
        self.assertFalse(data["passed"])
        self.assertIn("ended at 36", data["flicker_error"])


if __name__ == "__main__":
    unittest.main()
