"""Portable edit recovery without a running editor."""

from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.unreal_studio.edit import pack, verify


class PortableEdit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.out = root / "story"
        self.source = root / "queue"
        self.source.mkdir()
        self.renders = {}
        for label, first, stop in [("wide", 0, 4), ("detail", 1, 2)]:
            folder = self.source / label
            folder.mkdir()
            self.renders[label] = dict(
                directory=str(folder),
                profile="hd",
                fps=30,
                frames=stop - first,
                first=first,
                stop=stop,
            )
            for i in range(first, stop):
                Image.new("RGB", (1920, 1080), (i, first, 0)).save(
                    folder / f"shot_{i:04}.png"
                )

    def build(self):
        return pack(
            self.out,
            "hd",
            [(0, "wide"), (2, "detail"), (3, "wide")],
            {"wide": 0, "detail": 1},
            4,
            self.renders,
        )

    def test_move_without_queue(self):
        key = self.build()
        shutil.rmtree(self.source)
        moved = self.out.rename(self.out.with_name("moved"))
        self.assertNotIn(str(self.source), (moved / "edit.json").read_text())
        paths = verify(moved, key)
        pixels = []
        for path in paths:
            with Image.open(path) as frame:
                pixels.append(frame.getpixel((0, 0)))
        self.assertEqual(pixels, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (3, 0, 0)])
        with self.assertRaises(FileExistsError):
            pack(moved, "hd", [], {}, 0, {})

    def test_missing_swapped_wrong_size(self):
        key = self.build()
        a, b = verify(self.out, key)[:2]
        first, second = a.read_bytes(), b.read_bytes()
        a.write_bytes(second)
        b.write_bytes(first)
        with self.assertRaisesRegex(ValueError, "Incorrect"):
            verify(self.out, key)
        Image.new("RGB", (960, 540)).save(a)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            verify(self.out, key)
        a.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            verify(self.out, key)

    def test_timing(self):
        r = self.renders["detail"]
        for field, value in [
            ("fps", 24),
            ("frames", 2),
            ("first", 3),
            ("profile", "draft"),
        ]:
            original = r[field]
            r[field] = value
            with self.assertRaises(ValueError):
                self.build()
            self.assertFalse(self.out.exists())
            r[field] = original
        key = self.build()
        path = self.out / "edit.json"
        edit = json.loads(path.read_text())
        edit["cuts"][1][0] = 1
        path.write_text(json.dumps(edit))
        with self.assertRaisesRegex(ValueError, "digest"):
            verify(self.out, key)

    def test_draft_receipt_without_bounds(self):
        folder = self.source / "wide"
        Image.new("RGB", (960, 540)).save(folder / "shot_0000.png")
        receipt = dict(directory=folder, profile="draft", frames=150, fps=30)
        key = pack(self.out, "draft", [(0, "wide")], {"wide": 0}, 1, {"wide": receipt})
        self.assertEqual(verify(self.out, key), [self.out / "000000.png"])

    def test_incomplete_pack(self):
        (self.source / "wide/shot_0003.png").unlink()
        with self.assertRaises(FileNotFoundError):
            self.build()
        self.assertFalse(self.out.exists())
