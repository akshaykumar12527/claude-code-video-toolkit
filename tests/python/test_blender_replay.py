"""Exercise the source replay checks without Blender or production files."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

script = Path(__file__).resolve().parents[2] / "examples/blender-studio/replay.py"
spec = importlib.util.spec_from_file_location("blender_replay", script)
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


class ReplayTest(unittest.TestCase):
    def test_pitch_is_relative_only_in_the_session(self):
        for example, actor, targets in [("desk", "dev", [-7, -2]), ("kitchen", "mara", [2, 7])]:
            base, edited, edits = replay.specs(example)
            self.assertEqual(edits, {actor + "_neck.pitch": -5})
            added = [b for b in edited["beats"] if b not in base["beats"]]
            self.assertEqual([b["target"] for b in added], targets)
            for beat in added:
                self.assertEqual(beat["do"], "look")
                edited["beats"].remove(beat)
            self.assertEqual(base, edited)

    def test_contact_and_pose_drift(self):
        sample = dict(cam="cam", lens=48, camera=[0], neck=[0], fingers=[[0, 0, 0]], handle=[0], depth=0)
        live = {str(f): deepcopy(sample) for f in range(1, 663)}
        rebuilt = deepcopy(live)
        rebuilt["490"]["neck"] = [1]  # Intentional easing.
        self.assertEqual(replay.compare_frames("kitchen", 662, live, rebuilt)["held_frames"], 57)
        for frame, field, value in [(1, "lens", 50), (494, "neck", [1]), (511, "neck", [1]),
                                    (662, "camera", [1]), (501, "handle", [1]), (523, "depth", .001),
                                    (467, "fingers", [[0, 0, .001]]), (495, "fingers", [])]:
            with self.subTest(frame=frame, field=field):
                bad = deepcopy(rebuilt)
                bad[str(frame)][field] = value
                with self.assertRaises(ValueError):
                    replay.compare_frames("kitchen", 662, live, bad)
        del rebuilt["540"]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            replay.compare_frames("kitchen", 662, live, rebuilt)

    def test_timing_and_images(self):
        checks = dict(passed=True, frames=540, fps=24, duration=22.5,
                      shots=[dict(id="desk", frames=[1, 540], start=0, dur=22.5)])
        samples = {str(f): dict(cam="cam", lens=48, camera=[0], neck=[0]) for f in range(1, 541)}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for d in (folder / "live", folder / "rebuilt"):
                d.mkdir()
                (d / "checks.json").write_text(json.dumps(checks))
                (d / "events.json").write_text("[]")
                (d / "samples.json").write_text(json.dumps(samples))
                for f in range(151, 154):
                    Image.new("RGB", (640, 360)).save(d / f"{f}.png")
            replay.verify("desk", folder)
            image = Image.new("RGB", (640, 360))
            image.putpixel((1, 1), (255, 0, 0))
            image.save(d / "152.png")
            with self.assertRaisesRegex(ValueError, "RGB"):
                replay.verify("desk", folder)
            Image.new("RGB", (640, 360), (1, 1, 1)).save(d / "152.png")
            with self.assertRaisesRegex(ValueError, "RGB"):
                replay.verify("desk", folder)
            (d / "events.json").write_text("[1]")
            with self.assertRaisesRegex(ValueError, "Events"):
                replay.verify("desk", folder)
            checks["shots"][0]["frames"][1] -= 1
            (d / "checks.json").write_text(json.dumps(checks))
            with self.assertRaisesRegex(ValueError, "timing"):
                replay.verify("desk", folder)

    def test_kitchen_separates_pose_from_rebuild(self):
        checks = dict(passed=True, frames=662, fps=24, duration=27.6, shots=[])
        sample = dict(cam="cam", lens=48, camera=[0], neck=[0], fingers=[[0, 0, 0]], handle=[0], depth=0)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for d in (folder / "live", folder / "rebuilt"):
                d.mkdir()
                (d / "checks.json").write_text(json.dumps(checks))
                (d / "events.json").write_text("[]")
                (d / "samples.json").write_text(json.dumps({f: sample for f in range(1, 663)}))
                for f in range(494, 497):
                    Image.new("RGB", (640, 360)).save(d / f"{f}.png")
                    Image.new("RGB", (640, 360)).save(folder / "live" / f"absolute-{f}.png")
            replay.verify("kitchen", folder)
            # A bad control must fail even with identical live and rebuilt images.
            control = folder / "live/absolute-495.png"
            Image.new("RGB", (640, 360), (1, 1, 1)).save(control)
            with self.assertRaisesRegex(ValueError, "RGB"):
                replay.verify("kitchen", folder)
            Image.new("RGB", (640, 360)).save(control)
            # Low mean and low peak, but too many pixels differ by two levels.
            diffuse = Image.new("RGB", (640, 360))
            diffuse.paste((2, 0, 0), (0, 0, 231, 1))
            diffuse.save(folder / "rebuilt/496.png")
            with self.assertRaisesRegex(ValueError, "RGB"):
                replay.verify("kitchen", folder)
