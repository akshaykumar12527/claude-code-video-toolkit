"""Decode a tiny lossless clip whose grey levels identify its frames."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools.contact_sheet import frame_numbers, settled_times

SCRIPT = Path(__file__).resolve().parents[2] / "tools/contact_sheet.py"


class SelectionTest(unittest.TestCase):
    def test_short_scene(self):
        self.assertEqual(settled_times([], .4, .1, .2), [0])

    def test_validate(self):
        self.assertEqual(frame_numbers("0, 3, 10"), [0, 3, 10])
        for raw in ("", "1,", "-1", "2,1", "3,3", "1.5", "4+1", "2147483648",
                    ",".join(map(str, range(65)))):
            with self.subTest(raw=raw):
                self.assertRaises(argparse.ArgumentTypeError, frame_numbers, raw)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class ExactFrameTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.clip = Path(tmp.name) / "clip.mkv"
        self.out = self.clip.with_suffix(".sheet.png")
        data = b"".join(bytes([n * 25]) * 256 for n in range(9))
        subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pixel_format", "gray",
                        "-video_size", "16x16", "-framerate", "8", "-i", "-", "-c:v",
                        "ffv1", str(self.clip)], input=data, check=True)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.clip), "--width", "16",
                               "--json", *args], capture_output=True, text=True, timeout=30)

    def test_first_adjacent_and_last(self):
        result = self.cli("--frames", "0,3,4,8", "--cols", "2", "--keep-frames")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["frameNumbers"], [0, 3, 4, 8])
        self.assertEqual(report["times"], [])
        self.assertEqual(len(report["frames"]), 4)
        for f in report["frames"]:
            self.assertTrue(Path(f).is_file())
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(self.out),
                                       "-pix_fmt", "gray", "-f", "rawvideo", "-"])
        self.assertEqual(len(raw), 32 * 32)
        for offset, expected in zip((0, 16, 512, 528), (0, 75, 100, 200)):
            self.assertAlmostEqual(raw[offset], expected, delta=2)

    def test_invalid_selection(self):
        for args in (("0,9",), ("9",), ("0", "--at", "0"), ("0", "--count", "1")):
            result = self.cli("--frames", *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.out.exists())

    def test_seconds_and_even_spacing(self):
        for flag, value in (("--at", "0,.2"), ("--count", "2")):
            result = self.cli(flag, value)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(len(report["times"]), 2)
            self.assertNotIn("frameNumbers", report)
            if flag == "--at":
                self.assertEqual(report["times"], [0, .2])
