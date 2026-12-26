"""Test the pixel search, input contract and independent output of the still loupe."""

import base64
import io
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

import numpy as np
from PIL import Image, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import blender_loupe as loupe


class Squares(unittest.TestCase):
    def test_all_positions_against_integer_sums(self):
        rng = np.random.default_rng(42)
        for h, w in [(1, 1), (12, 6), (7, 13), (8, 8)]:
            pixels = rng.integers(0, 256, (2, h, w, 3), dtype=np.uint8)
            diff = np.abs(pixels[0].astype(int) - pixels[1])
            a, b = map(Image.fromarray, pixels)
            for size in range(1, min(h, w) + 1):
                expected = max(
                    (diff[y : y + size, x : x + size].sum(), -y, -x)
                    for y in range(h - size + 1)
                    for x in range(w - size + 1)
                )
                total, row, col = expected
                self.assertEqual(loupe.strongest(a, b, size), (-col, -row, total / (3 * size**2)))

    def test_edges_and_ties(self):
        a = Image.new("RGB", (410, 320))
        b = a.copy()
        self.assertEqual(loupe.strongest(a, b, 128), (0, 0, 0))
        b.paste("white", (282, 192, 410, 320))
        self.assertEqual(loupe.strongest(a, b, 128), (282, 192, 255))
        b.paste("white", (0, 1, 128, 129))
        self.assertEqual(loupe.strongest(a, b, 128), (0, 1, 255))

    def test_bad_pair_or_size(self):
        a = Image.new("RGB", (7, 5))
        for size in (True, -3, 0, 6, 2.5):
            with self.assertRaises(ValueError):
                loupe.strongest(a, a, size)
        for b in (a.convert("L"), a.resize((5, 7))):
            with self.assertRaises(ValueError):
                loupe.strongest(a, b, 3)


class Page(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        self.a = root / "private-a.png"
        self.b = root / "private-b.png"
        self.dest = root / "review" / "index.html"
        self.pic = Image.new("RGB", (10, 7), (15, 60, 99))
        note = PngImagePlugin.PngInfo()
        note.add_text("Comment", "private note")
        self.pic.save(self.a, pnginfo=note)
        self.pic.convert("RGBA").save(self.b, icc_profile=b"private profile")

    def test_only_pixels_and_safe_labels(self):
        original = self.a.read_bytes(), self.b.read_bytes()
        labels = ('<script>alert("Hi")</script>', "A&B $w")
        self.assertEqual(loupe.build(self.a, self.b, self.dest, labels=labels), (0, 0, 0))
        page = self.dest.read_text(encoding="utf-8")
        self.assertNotIn(labels[0], page)
        self.assertIn("&lt;script&gt;alert(&quot;Hi&quot;)&lt;/script&gt;", page)
        self.assertIn("A&amp;B $w", page)
        self.assertIn("7 × 7 px", page)
        self.assertNotIn("private", page)
        images = re.findall(r'data:image/png;base64,([^"]+)', page)
        self.assertEqual(len(images), 2)
        for item in images:
            with Image.open(io.BytesIO(base64.b64decode(item, validate=True))) as im:
                self.assertEqual(im.info, {})
                self.assertEqual(
                    (im.size, im.mode, im.tobytes()), (self.pic.size, "RGB", self.pic.tobytes())
                )
        with self.assertRaises(FileExistsError):
            loupe.build(self.b, self.a, self.dest, size=1)
        self.assertEqual(page, self.dest.read_text(encoding="utf-8"))
        self.assertEqual(original, (self.a.read_bytes(), self.b.read_bytes()))

    def test_report_broken_metadata_after_the_pixels(self):
        # Pillow can encounter errors in trailing chunks after Image.open succeeds.
        png = self.b.read_bytes()
        for body in (
            b"zTXtcomment\x00\x01\x01",
            b"eXIfII*\x00",
            b"iCCP",
            b"tEXtxmp\x00note",
            b"zTXtexif\x00\x00" + zlib.compress(b"note"),
            b"iTXtexif\0\0\0\0\0note",
        ):
            with self.subTest(chunk=body[:4]):
                chunk = struct.pack(">I", len(body) - 4) + body + struct.pack(">I", zlib.crc32(body))
                self.b.write_bytes(png[:-12] + chunk + png[-12:])
                with self.assertRaises((ValueError, OSError)):
                    loupe.build(self.a, self.b, self.dest)
                result = subprocess.run(
                    [sys.executable, loupe.__file__, self.a, self.b, "--out", self.dest],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("error:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(self.dest.exists())

    def test_reject_unsafe_and_malformed_inputs(self):
        for labels in ("AB", ["A"], ["a", 7], ["  ", "b"], ["A", "B" * 49], ["a\nb", "b"]):
            with self.assertRaises(ValueError):
                loupe.build(self.a, self.b, self.dest, labels=labels)
        with self.assertRaises(ValueError):
            loupe.build(self.a, self.b, self.a.with_suffix(".txt"))
        orientation = Image.Exif()
        orientation[274] = 6
        for image, options in [
            (self.pic.convert("L"), {}),
            (Image.new("I;16", self.pic.size), {}),
            (self.pic, {"exif": orientation}),
            (self.pic, {"transparency": (15, 60, 99)}),
            (self.pic, {"save_all": True, "append_images": [Image.new("RGB", self.pic.size)]}),
            (Image.new("RGBA", self.pic.size, (1, 2, 3, 254)), {}),
            (self.pic.resize((5, 6)), {}),
        ]:
            with self.subTest(mode=image.mode, keys=list(options)):
                image.save(self.b, **options)
                with self.assertRaises(ValueError):
                    loupe.build(self.a, self.b, self.dest)
        self.b.write_bytes(b"not an image")
        with self.assertRaises(ValueError):
            loupe.build(self.a, self.b, self.dest)
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
