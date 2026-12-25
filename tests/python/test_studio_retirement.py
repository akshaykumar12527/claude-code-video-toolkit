"""Offline checks for comparing a live project with a verified test restore."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import studio_storage as storage


class RetirementCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.live = self.work / "checkout/projects/story"
        self.live.mkdir(parents=True)
        self.movie = self.live / "cut.mov"
        self.movie.write_bytes(b"take one")
        (self.live / ".notes").write_bytes(b"keep")
        self.archive = Path(storage.archive(
            self.work / "checkout", self.work / "private", "story", full_copy=True
        )["archive"])
        self.restored = self.work / "test restore"
        storage.restore(self.archive, self.restored, full_copy=True)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, storage.__file__, "retirement-check", self.live, self.restored, *args],
            capture_output=True, text=True,
        )

    def test_exact_restore_and_later_delivery(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["matched_files"], 2)
        (self.live / "later.mov").write_bytes(b"new")
        self.assertTrue(storage.verify(self.archive)["verified"])
        result = self.cli()
        self.assertEqual(result.returncode, 3)
        self.assertNotIn("later.mov", result.stdout)
        self.assertNotIn(str(self.live), result.stdout)
        self.assertEqual(json.loads(result.stdout)["counts"]["only_in_live"], 1)
        result = self.cli("--details")
        report = json.loads(result.stdout)
        self.assertFalse(report["project_files_match"])
        self.assertEqual(report["paths"]["only_in_live"], ["later.mov"])
        self.assertEqual(report["paths"]["only_in_restore"], [])
        self.assertFalse((self.restored / "later.mov").exists())

    def test_changed_bytes_hidden_files_and_extra_restore(self):
        self.movie.write_bytes(b"take two")
        (self.live / ".notes").unlink()
        (self.live / ".draft").write_bytes(b"keep")
        result = storage.retirement_check(self.live, self.restored, details=True)
        self.assertEqual(result["paths"]["different_contents"], ["cut.mov"])
        self.assertEqual(result["paths"]["only_in_live"], [".draft"])
        self.assertEqual(result["paths"]["only_in_restore"], [".notes"])
        self.assertFalse(result["project_files_match"])

    def test_file_replaced_by_directory(self):
        self.movie.unlink()
        self.movie.mkdir()
        result = storage.retirement_check(self.live, self.restored, details=True)
        self.assertEqual(result["paths"]["only_in_restore"], ["cut.mov"])
        self.assertFalse(result["project_files_match"])

    def test_refuse_identical_nested_missing_or_empty_roots(self):
        empty = self.work / "empty"
        empty.mkdir()
        for other in (self.live, self.live.parent, self.live / "nested", empty, self.work / "missing"):
            with self.subTest(path=other), self.assertRaises((ValueError, OSError)):
                storage.retirement_check(self.live, other)

    def test_reject_hard_links_even_under_another_name(self):
        os.link(self.movie, self.restored / "other.mov")
        with self.assertRaisesRegex(ValueError, "share files"):
            storage.retirement_check(self.live, self.restored)

    @unittest.skipUnless(os.name == "posix", "requires symbolic links")
    def test_refuse_linked_paths_on_either_side(self):
        linked = self.work / "linked"
        linked.symlink_to(self.restored, target_is_directory=True)
        with self.assertRaises(ValueError):
            storage.retirement_check(self.live, linked)
        parent_alias = self.work / "parent-alias"
        parent_alias.symlink_to(self.restored.parent, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "physical path"):
            storage.retirement_check(self.live, parent_alias / self.restored.name)
        for folder in (self.live, self.restored):
            link = folder / "dangling"
            link.symlink_to(self.work / "missing")
            with self.assertRaises(ValueError):
                storage.retirement_check(self.live, self.restored)
            link.unlink()

    def test_detect_new_files_while_comparing(self):
        original = storage.digest

        def write_during_read(path):
            (self.live / "new.wav").write_bytes(b"voice")
            return original(path)

        with patch.object(storage, "digest", side_effect=write_during_read):
            with self.assertRaisesRegex(ValueError, "changed"):
                storage.retirement_check(self.live, self.restored)

    def test_supplement_restored_from_a_separate_archive(self):
        later = self.live / "audio/later.wav"
        later.parent.mkdir()
        later.write_bytes(b"take")
        extra = self.work / "source/projects/extra/audio"
        extra.mkdir(parents=True)
        (extra / "later.wav").write_bytes(b"take")
        data = storage.archive(self.work / "source", self.work / "private", "extra", True)
        destination = self.work / "supplement"
        storage.restore(Path(data["archive"]), destination, True)
        result = self.cli(destination)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["matched_files"], 3)
        # Repeated identical content agrees, a stale version never wins by order.
        (destination / "cut.mov").write_bytes(b"take one")
        self.assertEqual(self.cli(destination).returncode, 0)
        (destination / "cut.mov").write_bytes(b"take two")
        for a, b in ((self.restored, destination), (destination, self.restored)):
            conflict = storage.retirement_check(self.live, a, b, details=True)
            self.assertFalse(conflict["project_files_match"])
            self.assertEqual(conflict["paths"]["restore_conflicts"], ["cut.mov"])
            self.assertEqual(conflict["matched_files"], 2)

    def test_cli_invalid_input_fails_without_exposing_paths(self):
        result = self.cli(self.work / "private-missing-path")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr)
        self.assertNotIn("private-missing-path", result.stderr)
        self.assertIn("physical path", result.stderr)

    def test_refusal_explains_overlap_without_showing_paths(self):
        result = self.cli(self.live)
        self.assertEqual(result.returncode, 1)
        self.assertIn("overlapping", result.stderr)
        self.assertNotIn(str(self.live), result.stderr)
        self.assertEqual(result.stdout, "")
