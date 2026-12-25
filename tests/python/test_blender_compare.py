"""Generate and decode a split review without Blender or a browser."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import blender_compare as review


class Frames(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a, self.b, self.out = [
            self.root / x for x in ("first private cut", "second private cut", "out")
        ]
        self.a.mkdir()
        self.b.mkdir()
        for i in range(3):
            Image.new("RGB", (48, 32), (50 + i * 80, 90, 50)).save(self.a / f"{31 + i:04}.png")
            Image.new("RGBA", (48, 32), (50, 90, 210 - i * 80, 255)).save(self.b / f"{31 + i}.PNG")

    def build(self, **kw):
        return review.compare(self.a, self.b, self.out, fps=24, **kw)


class ComparisonTests(Frames):
    def test_refuse_gaps_duplicates_and_different_ranges_before_encoding(self):
        with mock.patch.object(review, "encode") as encoder:
            for path in (self.a / "0032.png", self.b / "32.PNG"):
                path.unlink()
            with self.assertRaisesRegex(ValueError, "Missing"):
                self.build()
            Image.new("RGB", (48, 32)).save(self.a / "32.png")
            Image.new("RGB", (48, 32)).save(self.b / "32.png")
            Image.new("RGB", (48, 32)).save(self.a / "0032.png")
            with self.assertRaisesRegex(ValueError, "Two PNGs"):
                self.build()
            (self.a / "0032.png").unlink()
            (self.b / "33.PNG").unlink()
            with self.assertRaisesRegex(ValueError, "same frame"):
                self.build()
            with self.assertRaisesRegex(ValueError, "Missing"):
                self.build(first=30, last=32)
            encoder.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_refuse_ambiguous_settings(self):
        for fps in (0, -1, 23.976, True, 121):
            with self.assertRaises(ValueError):
                review.compare(self.a, self.b, self.out, fps=fps)
        for kw in [
            dict(first=31),
            dict(last=32),
            dict(first=32, last=31),
            dict(first=-1, last=1),
            dict(labels=("A", " ")),
            dict(labels="ab"),
            dict(labels=["A"]),
        ]:
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.build(**kw)
        self.assertFalse(self.out.exists())

    def test_preserve_even_an_empty_existing_output(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(list(self.out.iterdir()), [])

    def test_odd_dimensions_and_transparency(self):
        sample = self.a / "0031.png"
        Image.new("RGB", (47, 32)).save(sample)
        with self.assertRaisesRegex(ValueError, "even"):
            self.build()
        Image.new("RGBA", (48, 32), (10, 10, 10, 254)).save(sample)
        with self.assertRaisesRegex(ValueError, "transparency"):
            review.pixels(sample, (48, 32))
        Image.new("RGB", (48, 32)).save(sample, transparency=(0, 0, 0))
        with self.assertRaisesRegex(ValueError, "opaque"):
            review.pixels(sample, (48, 32))
        self.assertFalse(self.out.exists())

    def test_failure_after_writing_a_frame_leaves_no_output(self):
        before = set(self.root.iterdir())

        def incomplete(a, b, path, fps):
            path.write_bytes(b"partial")
            raise RuntimeError("interrupted")

        with (
            mock.patch.object(review, "encode", side_effect=incomplete),
            self.assertRaisesRegex(RuntimeError, "interrupted"),
        ):
            self.build()
        self.assertEqual(set(self.root.iterdir()), before)


@unittest.skipUnless(
    shutil.which("ffmpeg") and shutil.which("ffprobe"), "Install FFmpeg for the movie checks"
)
class MovieTests(Frames):
    def test_decode_top_bottom_order_labels_and_source_numbers(self):
        page = review.compare(
            self.a, self.b, self.out, fps=24, labels=("</b><img src=x>{{RIGHT}}", "A & B")
        )
        html = page.read_text(encoding="utf-8")
        self.assertIn("&lt;/b&gt;&lt;img src=x&gt;{{RIGHT}}", html)
        self.assertIn("A &amp; B", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("private cut", html)
        self.assertIn("[31, 3, 24, 48, 32]", html)
        self.assertEqual(sorted(x.name for x in self.out.iterdir()), ["index.html", "pair.mp4"])
        raw = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(self.out / "pair.mp4"),
                "-vf",
                "scale=in_color_matrix=bt709:in_range=tv,format=rgb24",
                "-f",
                "rawvideo",
                "pipe:1",
            ]
        )
        pixels = np.frombuffer(raw, dtype=np.uint8).reshape(3, 64, 48, 3)
        colours = pixels.reshape(3, 2, 32, 48, 3)[:, :, 4:-4, 4:-4].mean((2, 3))
        expected = [[[50 + i * 80, 90, 50], [50, 90, 210 - i * 80]] for i in range(3)]
        np.testing.assert_allclose(colours, expected, rtol=0, atol=5)

    def test_one_frame_through_cli_and_skip_unrelated_files(self):
        (self.a / "poster.png").write_bytes(b"ignore")
        (self.b / "0031.png").write_bytes(b"outside requested range")
        result = subprocess.run(
            [
                sys.executable,
                review.__file__,
                str(self.a),
                str(self.b),
                "--first",
                "32",
                "--last",
                "32",
                "--fps",
                "30",
                "--out",
                str(self.out),
            ],
            capture_output=True,
            check=True,
            text=True,
        )
        page = self.out / "index.html"
        self.assertEqual(result.stdout.strip(), str(page))
        self.assertIn("[32, 1, 30, 48, 32]", page.read_text(encoding="utf-8"))

    def test_mismatch_and_bad_frame_discard_staging_files(self):
        sample = self.b / "32.PNG"
        Image.new("RGB", (46, 32)).save(sample)
        with self.assertRaisesRegex(ValueError, "Expected 48"):
            review.compare(self.a, self.b, self.out, fps=24)
        sample.write_bytes(b"not a PNG")
        with self.assertRaises(OSError):
            review.compare(self.a, self.b, self.out, fps=24)
        self.assertEqual(set(self.root.iterdir()), {self.a, self.b})
