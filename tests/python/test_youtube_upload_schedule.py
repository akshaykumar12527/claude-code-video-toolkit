"""youtube_upload.py --video-id with --publish-at: schedule a private video already up, keeping its status."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))


class FakeYouTube:
    """videos().list(...).execute() and videos().update(...).execute(), recording the update's body."""

    def __init__(self, status):
        self.status, self.sent = status, None

    def videos(self):
        return self

    def list(self, part, id):
        return SimpleNamespace(execute=lambda: {"items": [{"id": id, "status": dict(self.status)}]} if self.status else {})

    def update(self, part, body):
        self.sent = body
        return SimpleNamespace(execute=lambda: {"id": body["id"], "status": body["status"]})


@unittest.skipUnless(importlib.util.find_spec("googleapiclient"), "needs uv sync --extra youtube")
class ScheduleExistingTest(unittest.TestCase):
    def setUp(self):
        import youtube_upload
        self.m = youtube_upload

    def test_keeps_every_status_field(self):
        current = {"uploadStatus": "processed", "privacyStatus": "private", "license": "youtube", "embeddable": True,
                   "publicStatsViewable": True, "madeForKids": False, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": True}
        got = self.m.scheduled_status(current, "2026-12-22T15:00:00Z")
        self.assertEqual(got, {"license": "youtube", "embeddable": True, "publicStatsViewable": True,
                               "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True,
                               "privacyStatus": "private", "publishAt": "2026-12-22T15:00:00Z"})

    def test_refuses_a_public_video(self):
        with self.assertRaises(ValueError):
            self.m.scheduled_status({"privacyStatus": "public"}, "2026-12-22T15:00:00Z")

    def test_schedule_existing_sends_the_kept_status(self):
        yt = FakeYouTube({"privacyStatus": "private", "embeddable": True, "publicStatsViewable": True})
        got = self.m.schedule_existing(yt, "abc", "2026-12-22T15:00:00Z")
        self.assertEqual(got["publishAt"], "2026-12-22T15:00:00Z")
        self.assertEqual(yt.sent["status"]["embeddable"], True)
        self.assertEqual(yt.sent["status"]["publicStatsViewable"], True)

    def test_schedule_existing_unknown_video(self):
        self.assertIsNone(self.m.schedule_existing(FakeYouTube(None), "abc", "2026-12-22T15:00:00Z"))

    def test_validate_accepts_publish_at_alone(self):
        args = SimpleNamespace(video_id="abc", video=None, thumbnail=None, captions=None, playlist=None,
                               publish_at="2026-12-22T15:00:00Z")
        self.assertIsNone(self.m.validate_args(args))
        args.publish_at = "next tuesday"
        self.assertIn("not a valid", self.m.validate_args(args))


if __name__ == "__main__":
    unittest.main()
