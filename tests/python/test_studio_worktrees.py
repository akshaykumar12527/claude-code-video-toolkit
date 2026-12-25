"""Only disposable repositories and synthetic files."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import studio_storage as storage


def allocated(path):
    info = path.stat()
    return info.st_blocks * 512 if hasattr(info, "st_blocks") else info.st_size


class WorktreeStorage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.root = self.work / "local"
        self.root.mkdir()
        self.second = self.work / "other checkout"

    def record(self, path, *flags):
        return b"worktree " + os.fsencode(path) + b"\0" + b"\0".join(
            [b"HEAD " + b"a" * 40, *flags]
        ) + b"\0\0"

    def put(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"sample" * 1024)
        return path

    def test_nested_checkout_and_hard_link_count_once(self):
        nested = self.root / "scratch/private work"
        item = self.put(self.root / "projects/first.bin")
        self.put(nested / "tracked.bin")
        separate = self.put(nested / "scratch/second.bin")
        os.link(item, nested / "scratch/shared.bin")
        listing = self.record(nested, b"detached") + self.record(self.root)
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root)
        first, second = report["worktrees"]
        self.assertTrue(first["current"])
        self.assertEqual(first["projects_bytes"], allocated(item))
        self.assertEqual(first["scratch_bytes"], 0)
        self.assertEqual(first["nested_checkouts"], 1)
        self.assertEqual(first["status"], "partial")
        self.assertEqual(second["nested_checkouts"], 0)
        self.assertEqual(second["status"], "measured")
        self.assertEqual(second["scratch_bytes"], allocated(separate))
        self.assertEqual(report["measured_bytes"], allocated(item) + allocated(separate))
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_nested_directory_identity_survives_case_variation(self):
        actual = self.root / "scratch/Private"
        spelling = self.root / "scratch/private"
        self.put(actual / "tracked.bin")
        film = self.put(actual / "projects/film.mov")
        listing = self.record(self.root) + self.record(spelling)
        # Simulate both spellings on a case-sensitive test volume.
        original = Path.lstat
        resolve = Path.resolve
        iterdir = Path.iterdir

        def on_disk(path):
            if path.parts[:len(spelling.parts)] == spelling.parts:
                return actual / path.relative_to(spelling)
            return path

        with patch.object(subprocess, "check_output", return_value=listing), \
                patch.object(Path, "lstat", lambda p: original(on_disk(p))), \
                patch.object(Path, "iterdir", lambda p: iterdir(on_disk(p))), \
                patch.object(Path, "resolve", lambda p, **kw: p if p == spelling else resolve(p, **kw)):
            report = storage.worktree_usage(self.root)
        outer, inner = report["worktrees"]
        self.assertEqual(outer["status"], "partial")
        self.assertEqual(outer["nested_checkouts"], 1)
        self.assertEqual(outer["scratch_bytes"], 0)
        self.assertEqual(inner["projects_bytes"], allocated(film))

    def test_nul_records_keep_path_and_hide_lock_reason(self):
        folder = self.work / "name\nworktree private"
        listing = self.record(self.root) + self.record(folder, b"locked secret\nworktree fake")
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root, details=True)
        self.assertEqual(len(report["worktrees"]), 2)
        second = report["worktrees"][1]
        self.assertEqual(second["path"], str(folder))
        self.assertEqual(second["status"], "missing")
        self.assertFalse(second["exists"])
        self.assertTrue(second["locked"])
        self.assertNotIn("secret", json.dumps(report))

    def test_bare_is_skipped_and_prunable_with_files_is_measured(self):
        self.put(self.work / "bare/projects/unused")
        film = self.put(self.second / "projects/file")
        listing = (self.record(self.root) + self.record(self.second, b"prunable message")
                   + self.record(self.work / "bare", b"bare"))
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["measured_bytes"], allocated(film))
        _, bare, prunable = report["worktrees"]
        self.assertEqual(bare["status"], "bare")
        self.assertTrue(bare["exists"])
        self.assertTrue(prunable["prunable"])
        self.assertTrue(prunable["exists"])
        self.assertEqual(prunable["projects_bytes"], allocated(film))

    @unittest.skipUnless(os.name == "posix", "requires symbolic links")
    def test_aliased_checkout_is_distinct_from_missing(self):
        self.put(self.second / "projects/movie")
        link = self.work / "alias"
        link.symlink_to(self.work, target_is_directory=True)
        listing = self.record(self.root) + self.record(link / self.second.name)
        with patch.object(subprocess, "check_output", return_value=listing):
            report = storage.worktree_usage(self.root)
        row = report["worktrees"][1]
        self.assertTrue(row["exists"])
        self.assertEqual(row["status"], "aliased")
        self.assertNotIn("projects_bytes", row)

    def test_unknown_existence_when_checkout_cannot_be_read(self):
        with patch.object(subprocess, "check_output", return_value=self.record(self.root)), \
                patch.object(Path, "lstat", side_effect=PermissionError):
            row = storage.worktree_usage(self.root)["worktrees"][0]
        self.assertEqual(row["status"], "unavailable")
        self.assertIsNone(row["exists"])

    def test_missing_file_identity_never_collapses_different_files(self):
        first = self.put(self.root / "projects/first")
        second = self.put(self.root / "projects/second")
        original = Path.lstat

        def metadata(path):
            info = original(path)
            if path in (first, second):
                return SimpleNamespace(st_mode=info.st_mode, st_dev=info.st_dev,
                                       st_ino=0, st_size=info.st_size)
            return info

        with patch.object(subprocess, "check_output", return_value=self.record(self.root)), \
                patch.object(Path, "lstat", metadata):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["worktrees"][0]["status"], "partial")
        self.assertEqual(report["measured_bytes"], first.stat().st_size + second.stat().st_size)

    def test_reparse_points_and_foreign_devices_are_partial(self):
        film = self.put(self.root / "projects/film.mov")
        original = Path.lstat
        device = self.root.stat().st_dev
        for dev, attributes in ((device, stat.FILE_ATTRIBUTE_REPARSE_POINT), (device + 1, 0)):
            def metadata(path):
                if path == film:
                    return SimpleNamespace(st_mode=stat.S_IFREG, st_dev=dev,
                                           st_file_attributes=attributes)
                return original(path)

            with patch.object(subprocess, "check_output", return_value=self.record(self.root)), \
                    patch.object(Path, "lstat", metadata):
                report = storage.worktree_usage(self.root)
            self.assertEqual(report["worktrees"][0]["status"], "partial")
            self.assertEqual(report["measured_bytes"], 0)

    @unittest.skipUnless(os.name == "posix", "requires symbolic links")
    def test_links_do_not_pull_in_other_directories(self):
        external = self.put(self.work / "private/movie")
        (self.root / "projects").symlink_to(external.parent, target_is_directory=True)
        (self.root / "scratch").mkdir()
        (self.root / "scratch/link").symlink_to(external)
        (self.root / "scratch/linked").symlink_to(external.parent, target_is_directory=True)
        with patch.object(subprocess, "check_output", return_value=self.record(self.root)):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["measured_bytes"], 0)
        self.assertEqual(report["worktrees"][0]["status"], "partial")

    def test_failed_directory_read_is_partial(self):
        self.put(self.root / "scratch/movie")
        with patch.object(subprocess, "check_output", return_value=self.record(self.root)), \
                patch.object(Path, "iterdir", side_effect=PermissionError("private")):
            report = storage.worktree_usage(self.root)
        self.assertEqual(report["worktrees"][0]["status"], "partial")
        self.assertNotIn("private", json.dumps(report))

    def test_failure_does_not_fall_back_to_the_wrong_checkout(self):
        for result in (b"", self.record(self.second), b"bad record"):
            with patch.object(subprocess, "check_output", return_value=result), self.assertRaises(ValueError):
                storage.worktree_usage(self.root)
        with patch.object(subprocess, "check_output", side_effect=FileNotFoundError), self.assertRaises(ValueError):
            storage.worktree_usage(self.root)

    def test_cli_missing_git_fails_without_paths_or_traceback(self):
        result = subprocess.run([sys.executable, storage.__file__, "worktrees"], cwd=self.root,
                                env={**os.environ, "PATH": str(self.work / "empty")},
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot list worktrees", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn(str(self.root), result.stderr)

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_actual_linked_checkout_and_locked_worktree(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        def git(*args):
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "-c", "commit.gpgSign=false", "-c", "core.hooksPath=" + str(self.work / "none"),
                            *args], cwd=self.root, env=env, capture_output=True, check=True)

        git("init")
        git("commit", "--allow-empty", "-m", "fixture")
        git("worktree", "add", "--detach", str(self.second), "HEAD")
        git("worktree", "lock", "--reason", "private fixture", str(self.second))
        film = self.put(self.second / "projects/test/film.mov")
        before = film.stat().st_mtime_ns
        with patch.dict(os.environ, {"GIT_DIR": str(self.work / "wrong-repository"),
                                     "GIT_WORK_TREE": str(self.work / "wrong-worktree")}):
            report = storage.worktree_usage(self.root)
        self.assertEqual(len(report["worktrees"]), 2)
        self.assertTrue(report["worktrees"][1]["locked"])
        self.assertEqual(report["measured_bytes"], allocated(film))
        self.assertEqual(film.stat().st_mtime_ns, before)
        self.assertNotIn("private fixture", json.dumps(report))
