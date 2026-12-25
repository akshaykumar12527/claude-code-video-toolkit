"""Blind each pair once, keep its views together and decode only complete ballots."""

from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, PngImagePlugin

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import blender_blind as blind


def read(f):
    return json.loads(f.read_text(encoding="utf-8"))


def write(f, obj):
    f.write_text(json.dumps(obj), encoding="utf-8")


class BlindReviewTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.manifest = self.root / "pairs.json"
        self.out = self.root / "private"
        self.ballot = self.out / "review" / "votes.json"
        tag = PngImagePlugin.PngInfo()
        tag.add_text("Note", "Test source label")
        for i in range(4):
            pic = Image.new("RGBA", (64, 48), (10 + i, 20, 30, 255))
            pic.putpixel((15, 5), (100 + i, 100, 100, 255))
            pic.save(self.root / f"{i}.png", pnginfo=tag)
        self.pair = dict(
            id="Profile", first=["0.png", "1.png"], second=["2.png", "3.png"], crop=[15, 5, 45, 33]
        )
        self.rows = [self.pair, dict(self.pair, id="Collar"), dict(self.pair, id="Sleeve")]
        write(self.manifest, self.rows)

    def test_orders_labels_pixels_and_totals(self):
        with mock.patch.object(blind.random, "SystemRandom") as cls:
            cls.return_value.sample.side_effect = [
                ["second", "first"],
                ["first", "second"],
                ["second", "first"],
            ]
            review = blind.make(self.manifest, self.out)
        self.assertEqual(
            sorted(p.name for p in review.iterdir()), ["0001.png", "0002.png", "0003.png", "votes.json"]
        )
        for i, (l, r) in enumerate([(2, 0), (0, 2), (2, 0)], 1):
            with Image.open(review / f"{i:04d}.png") as sheet:
                self.assertEqual(sheet.size, (72, 100))
                self.assertEqual(sheet.info, {})
                for j, source in enumerate([l, r]):
                    self.assertEqual(sheet.getpixel((4 + j * 34, 36))[0], 100 + source)
                    self.assertEqual(sheet.getpixel((4 + j * 34, 68))[0], 101 + source)
                    self.assertEqual(sheet.getpixel((5 + j * 34, 36))[0], 10 + source)
        self.assertNotIn("Profile", self.ballot.read_text())
        votes = read(self.ballot)
        for vote, worse in zip(votes, ["A", "B", "tie"]):
            vote.update(worse=worse, confidence="high", cue="Look at the shadow")
        response = self.root / "response.json"
        write(response, votes[::-1])
        counted = blind.score(self.out, response)
        self.assertEqual(counted["preferences"], dict(first=2, second=0, tie=1))
        self.assertEqual([r["preferred"] for r in counted["rows"]], ["first", "first", "tie"])
        self.assertEqual([r["id"] for r in counted["rows"]], ["Profile", "Collar", "Sleeve"])
        self.assertEqual(read(self.ballot)[0]["cue"], "")
        with self.assertRaises(FileExistsError):
            blind.make(self.manifest, self.out)

    def test_require_the_whole_original_review(self):
        review = blind.make(self.manifest, self.out)
        votes = [dict(v, worse="tie", confidence="low", cue="Same profile") for v in read(self.ballot)]
        for trial in [
            [],
            votes[:-1],
            votes[1:] + votes[1:2],
            [{}, None, 1],
            *[
                [dict(votes[0], **k)] + votes[1:]
                for k in [dict(worse=""), dict(confidence="ok"), dict(cue=" "), dict(ticket="stale")]
            ],
        ]:
            write(self.ballot, trial)
            with self.assertRaises(ValueError):
                blind.score(self.out)
        write(self.ballot, votes)
        self.assertEqual(blind.score(self.out)["preferences"]["tie"], 3)
        (review / "0003.png").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            blind.score(self.out)

    def test_reject_bad_inputs_before_creating_directory(self):
        for rows in [
            None,
            [],
            [self.pair, self.pair],
            [{"id": "Part"}],
            *[
                [dict(self.pair, **k)]
                for k in [
                    dict(extra=1),
                    dict(first=[]),
                    dict(second="2.png"),
                    dict(crop=[0, 0, 65, 48]),
                    dict(crop=[1, 3, 1, 7]),
                    dict(id=4),
                    dict(second=["1.png"]),
                ]
            ],
        ]:
            write(self.manifest, rows)
            with self.assertRaises(ValueError):
                blind.make(self.manifest, self.out)
            self.assertFalse(self.out.exists())

    def test_check_full_dimensions_and_transparency_before_cropping(self):
        for pic in [Image.new("RGB", (66, 48)), Image.new("L", (64, 48)), Image.new("RGBA", (64, 48))]:
            pic.save(self.root / "3.png")
            with self.assertRaises(ValueError):
                blind.make(self.manifest, self.out)
            self.assertFalse(self.out.exists())
        Image.new("RGB", (64, 48)).save(self.root / "3.png", transparency=(255, 0, 0))
        with self.assertRaises(ValueError):
            blind.make(self.manifest, self.out)


if __name__ == "__main__":
    unittest.main()
