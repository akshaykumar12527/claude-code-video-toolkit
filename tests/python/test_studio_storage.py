"""Only synthetic local projects. Never touch a real checkout or start an editor."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import studio_storage as storage


class Storage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.root = self.work / "checkout"
        self.base = self.work / "private"
        self.project = self.root / "projects/unreal-studio"
        self.project.mkdir(parents=True)
        self.original = self.project / "pick.png"
        self.original.write_bytes(b"selected")
        self.stage = self.root / "scratch/lab"
        (self.stage / "Content").mkdir(parents=True)
        for rel in (".studio", "session.lock", "Stage.uproject", "Content/StudioStage.umap",
                    "stage-state.json"):
            (self.stage / rel).touch()
        self.run = self.stage / "Saved/Studio" / ("a" * 32)
        self.shot = self.run / ("b" * 32)
        self.shot.mkdir(parents=True)
        self.frame = self.shot / "shot_0001.png"
        self.frame.write_bytes(b"selected")
        self.other = self.shot / "shot_0002.png"
        self.other.write_bytes(b"rejected")
        self.archive = self.save()

    def save(self):
        return Path(storage.archive(self.root, self.base, "unreal-studio", True)["archive"])

    def test_retirement_check_uses_the_restored_unreal_project_alone(self):
        receipts = self.root / "scratch/unreal-leases"
        receipts.mkdir()
        (receipts / "receipt.json").write_text("{}")
        archive = self.save()
        self.assertIn("scratch/unreal-leases/receipt.json", storage.inventory(archive)["files"])
        restored = self.work / "recovered"
        storage.restore(archive, restored, True)
        result = storage.retirement_check(self.project, restored)
        self.assertTrue(result["project_files_match"])
        self.assertEqual(result["matched_files"], 1)
        self.assertFalse((restored / "scratch").exists())

    def test_archive_survives_checkout_and_restores_project_only(self):
        self.assertEqual(self.archive, self.save())
        self.original.write_bytes(b"revised")
        self.assertNotEqual(self.archive, self.save())
        self.root.rename(self.work / "moved")
        self.assertTrue(storage.verify(self.archive)["verified"])
        dest = self.work / "new"
        storage.restore(self.archive, dest, True)
        self.assertEqual([x.name for x in dest.iterdir()], ["pick.png"])
        self.assertEqual((dest / "pick.png").read_bytes(), b"selected")
        with self.assertRaises(ValueError):
            storage.restore(self.archive, dest)

    def test_archive_rejects_bad_locations_and_active_stage(self):
        with self.assertRaises(ValueError):
            storage.archive(self.root, self.root / "nested", "unreal-studio")
        (self.stage / "session.json").touch()
        with self.assertRaises(ValueError):
            self.save()

    def test_archive_respects_supervisor_lock(self):
        import blender_session

        with blender_session.lock(self.stage / "session.lock"), self.assertRaises(OSError):
            self.save()

    def test_tamper_fails_verification_and_restore(self):
        (self.archive / "tree/projects/unreal-studio/pick.png").write_bytes(b"tamper")
        dest = self.work / "restore"
        with self.assertRaises(ValueError):
            storage.verify(self.archive)
        with self.assertRaises(ValueError):
            storage.restore(self.archive, dest, True)
        self.assertFalse(dest.exists())

    def test_non_unreal_archive_is_project_only(self):
        p = self.root / "projects/another"
        p.mkdir()
        (p / "input.blend").write_bytes(b"test")
        result = storage.archive(self.root, self.base, p.name, True)
        self.assertEqual(result["files"], 1)
        with self.assertRaises(ValueError):
            storage.plan(self.root, Path(result["archive"]))

    def test_warnings_do_not_touch_work(self):
        before = self.frame.stat()
        messages = io.StringIO()
        with patch.dict(os.environ, STUDIO_SCRATCH_GIB="0", STUDIO_STORAGE_AUDIT="1"):
            with contextlib.redirect_stderr(messages):
                storage.notice(self.root)
        self.assertIn("storage", messages.getvalue())
        self.assertEqual(before, self.frame.stat())


@unittest.skipUnless(os.name == "posix", "Requires advisory stage locks")
class Retention(unittest.TestCase):
    setUp = Storage.setUp
    save = Storage.save

    def review(self):
        return storage.plan(self.root, self.archive)

    def age(self):
        then = time.time() - 8 * 86400
        os.utime(self.frame, (then, then))

    def test_only_approved_old_verified_frame_removed(self):
        self.assertEqual(self.review()["summary"]["recent"], 1)
        self.age()
        report = self.review()
        self.assertEqual(report["summary"]["eligible"], 1)
        self.assertTrue(self.frame.exists())
        with self.assertRaises(ValueError):
            storage.apply_plan(self.root, self.archive, 0, report["digest"])
        result = storage.apply_plan(self.root, self.archive, 7, report["digest"])
        self.assertEqual(result["removed"], 1)
        self.assertFalse(self.frame.exists())
        self.assertTrue(self.other.exists())
        self.assertTrue(self.original.exists())
        self.assertTrue(storage.verify(self.archive)["verified"])

    def test_new_status_or_content_invalidates_approval(self):
        self.age()
        approved = self.review()["digest"]
        for marker in (self.stage / ".save-pending", self.stage / "session.json",
                       self.stage / ".keep", self.run / "request.json", self.shot / ".keep"):
            marker.touch()
            with self.assertRaises(ValueError):
                storage.apply_plan(self.root, self.archive, 7, approved)
            marker.unlink()
        self.frame.write_bytes(b"revision")
        with self.assertRaises(ValueError):
            storage.apply_plan(self.root, self.archive, 7, approved)
        self.assertTrue(self.frame.exists())

    def test_archive_checks_startup_lock_and_reports_interrupted_save(self):
        with storage.idle(self.stage), self.assertRaises(BlockingIOError):
            self.save()
        (self.stage / ".save-pending").touch()
        result = storage.archive(self.root, self.base, "unreal-studio", True)
        self.assertIn("Forensic", result["warnings"][0])

    def test_busy_or_linked_frames_are_skipped(self):
        self.age()
        with storage.idle(self.stage):
            self.assertEqual(self.review()["summary"]["eligible"], 0)
        another = self.shot / "shot_0003.png"
        another.hardlink_to(self.frame)
        (self.shot / "shot_0004.png").symlink_to(self.original)
        self.assertEqual(self.review()["summary"]["eligible"], 0)

    def test_corrupt_backup_does_not_authorize_removal(self):
        self.age()
        approved = self.review()["digest"]
        (self.archive / "tree/projects/unreal-studio/pick.png").write_bytes(b"corrupt!")
        with self.assertRaises(ValueError):
            storage.apply_plan(self.root, self.archive, 7, approved)
        self.assertTrue(self.frame.exists())
