"""pick_takes.py and voice_prosody.py measure pitch in the range they are given (a high voice needs its own)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

try:
    import pick_takes  # noqa: E402
    import voice_prosody  # noqa: E402
except SystemExit:  # the prosody extra is not installed
    pick_takes = None


@unittest.skipIf(pick_takes is None, "needs the prosody extra")
class PitchRange(unittest.TestCase):
    def takes(self, root: Path) -> None:
        for t in ("t1", "t2"):
            d = root / "takes" / t
            d.mkdir(parents=True)
            (d / "a.mp3").write_bytes(b"x")
            (d / "a.txt").write_text("one two three four five six\n")

    def run_picker(self, *extra: str) -> list:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.takes(root)
            seen = []

            def fake(path, floor=60, ceiling=350):
                seen.append((floor, ceiling))
                return {"sd_st": 3.0}

            argv = ["pick_takes.py", "--takes-dir", str(root / "takes"), "--output", str(root / "out"), *extra]
            with mock.patch.object(pick_takes, "measure", fake), mock.patch.object(pick_takes, "duration", lambda f: 2.4), \
                    mock.patch.object(pick_takes, "spoken", lambda f: 2.4), \
                    mock.patch.object(sys, "argv", argv), mock.patch("builtins.print"):
                self.assertEqual(pick_takes.main(), 0)
            return seen

    def test_default_range_is_the_low_voice_one(self):
        self.assertEqual(set(self.run_picker()), {(60, 350)})

    def test_floor_and_ceiling_reach_the_measurement(self):
        self.assertEqual(set(self.run_picker("--floor", "100", "--ceiling", "500")), {(100.0, 500.0)})

    def test_pace_is_over_the_spoken_span_not_the_file(self):
        """Six words in a 4 s file whose voice lasts 2 s is 180 wpm, not 90."""
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.takes(root)
            argv = ["pick_takes.py", "--takes-dir", str(root / "takes"), "--output", str(root / "out"), "--max-wpm", "400", "--json"]
            with mock.patch.object(pick_takes, "measure", lambda *a: {"sd_st": 3.0}), mock.patch.object(pick_takes, "duration", lambda f: 4.0), \
                    mock.patch.object(pick_takes, "spoken", lambda f: 2.0), mock.patch.object(sys, "argv", argv), mock.patch("builtins.print"):
                pick_takes.main()
            self.assertEqual(json.loads((root / "out" / "takes.json").read_text())["a"]["wpm"], 180)

    def test_expand_reports_in_the_range_it_was_given(self):
        import inspect
        src = inspect.getsource(voice_prosody.expand)
        self.assertIn("measure(src, floor, ceiling)", src)
        self.assertIn("measure(out, floor, ceiling)", src)


if __name__ == "__main__":
    unittest.main()
