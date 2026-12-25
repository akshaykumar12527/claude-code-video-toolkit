"""Read the same bytes a reviewer receives. A passing CRC is only the first test."""

import json
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from portrait_bundle import check_bundle, save_bundle


class PortraitBundleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "study.zip"
        self.settings = {"name": "étude", "frames": [1, 2], "eyes": True}
        self.media = {"side.png": b"side", "front.png": b"front", "turn.mp4": b"clip"}

    def test_round_trip(self):
        self.assertEqual(save_bundle(self.path, self.settings, self.media), self.path)
        with zipfile.ZipFile(self.path) as archive:
            self.assertEqual(len(archive.namelist()), 4)
            self.assertIsNone(archive.testzip())
            data = archive.read("study/settings.json")
            self.assertEqual(data[-1:], b"\n")
            self.assertIn("étude".encode(), data)
            self.assertEqual(json.loads(data), self.settings)
            self.assertEqual(archive.read("study/turn.mp4"), b"clip")
        with self.assertRaises(ValueError):
            check_bundle(self.path, {**self.settings, "eyes": 1}, self.media)
        with self.assertRaises(ValueError):
            check_bundle(self.path, self.settings, {**self.media, "side.png": b"front"})

    def test_crc_passes_but_settings_do_not_parse(self):
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr("study/settings.json", json.dumps(self.settings) + r"\n")
            for name, data in self.media.items():
                archive.writestr("study/" + name, data)
        with zipfile.ZipFile(self.path) as archive:
            self.assertIsNone(archive.testzip())
        with self.assertRaises(json.JSONDecodeError):
            check_bundle(self.path, self.settings, self.media)

    def test_missing_extra_and_duplicate_members(self):
        save_bundle(self.path, self.settings, self.media)
        for media in [{"side.png": b"side"}, {**self.media, "extra.png": b"extra"}]:
            with self.assertRaises(ValueError):
                check_bundle(self.path, self.settings, media)
        with warnings.catch_warnings(), zipfile.ZipFile(self.path, "a") as archive:
            warnings.simplefilter("ignore", UserWarning)
            archive.writestr("study/side.png", b"side")
        with self.assertRaises(ValueError):
            check_bundle(self.path, self.settings, self.media)

    def test_invalid_input_leaves_no_download(self):
        for name in ["../side", "a/b", r"a\b", "C:side", ".hidden", "settings.JSON", "NUL.png", "SIDE.png"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                save_bundle(self.path, self.settings, {**self.media, name: b"bad"})
        for value in [{"a": float("nan")}, {"a": (1, 2)}, {1: "a"}, ["turn"]]:
            with self.assertRaises(ValueError):
                save_bundle(self.path, value, self.media)
        for media in [{}, {"a": b""}, {"a": "x"}]:
            with self.assertRaises(ValueError):
                save_bundle(self.path, self.settings, media)
        self.assertFalse(self.path.exists())

    def test_failed_check_and_existing_output(self):
        with patch("portrait_bundle.check_bundle", side_effect=ValueError("broken")):
            with self.assertRaises(ValueError):
                save_bundle(self.path, self.settings, self.media)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            save_bundle(self.path, self.settings, self.media)
        self.assertEqual(self.path.read_bytes(), b"keep")
