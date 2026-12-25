from pathlib import Path
import json
import subprocess
import tempfile
import struct
import sys
import unittest
from unittest.mock import patch
import argparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_controller as controller
import unreal_benchmark as benchmark
import shot_plan
from stage import clip_ticks, dialogue_window, plan_ranges


class Ranges(unittest.TestCase):
    def test_fit_dialogue_window(self):
        for first, stop, expected in [
            (0, 150, (0, (0, 150))),
            (3, 21, (0, (3, 21))),
            (512, 650, (506, (6, 144))),
            (512, 661, (511, (1, 150))),
            (2746, 2880, (2730, (16, 150))),
            (2879, 2880, (2730, (149, 150))),
        ]:
            with self.subTest(first=first, stop=stop):
                actual = dialogue_window(first, stop, 2880, lead=6)
                self.assertEqual(actual, expected)
                offset, (a, b) = actual
                self.assertEqual((offset + a, offset + b), (first, stop))
                self.assertEqual(clip_ticks(offset, 96, 24000, 1), 800 * offset)

    def test_reject_incomplete_window(self):
        for args in [
            (0, 1, 149), (0, 151, 500), (10, 10, 300), (20, 19, 300),
            (-1, 2, 300), (1, 151, 150), (False, 1, 150),
            (0, 1, 150.0), (0, 1, 150, -1), (0, 1, 150, True),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                dialogue_window(*args)

    def test_returning_setup_and_handles(self):
        cuts = [(0, "wide"), (92, "detail"), (100, "wide"), (150, "next")]
        offsets = {"wide": 0, "detail": 0, "next": 150}
        self.assertEqual(
            plan_ranges(cuts, offsets, 300, before=6, after=2),
            {"wide": (0, 150), "detail": (86, 102), "next": (0, 150)},
        )

    def test_bad_edit_ranges(self):
        for cuts in (
            [],
            [(1, "a")],
            [(False, "a")],
            [(0, "missing")],
            [(0, "a"), (0, "b")],
            [(0, "b")],
            [(0, "a"), (150, "b")],
        ):
            with self.assertRaises(ValueError):
                plan_ranges(cuts, {"a": 0, "b": 1}, 150)
        for offset, stop, handle in (
            (False, 1, 0),
            (0, 151, 0),
            (0, 1, -1),
            (0, 1.5, 0),
        ):
            with self.assertRaises(ValueError):
                plan_ranges([(0, "a")], {"a": offset}, stop, before=handle)

    def test_fractional_play_length_at_last_window(self):
        first, bounds = dialogue_window(2886, 2887, 2887)
        self.assertEqual(bounds, (149, 150))
        seconds = struct.unpack("f", struct.pack("f", 2887 / 30))[0]
        self.assertLess(seconds * 30 + 1e-4, 2887)
        self.assertEqual(clip_ticks(first, seconds, 24000, 1), first * 800)
        for shorter in (seconds - 1e-6, seconds - 1 / 30):
            with self.assertRaises(ValueError):
                clip_ticks(first, shorter, 24000, 1)

    def test_exact_ticks(self):
        for frame in (0, 1, 149, 150, 300, 750):
            self.assertEqual(clip_ticks(frame, 30, 24000, 1), frame * 800)
        self.assertEqual(clip_ticks(300, 30, 240000, 10), 240000)
        for frame in (-1, True, 1.5, 751):
            with self.assertRaises(ValueError):
                clip_ticks(frame, 30, 24000, 1)
        with self.assertRaises(ValueError):
            clip_ticks(1, 30, 25, 1)

    def test_bad_rate(self):
        for seconds, num, den in ((float("nan"), 24, 1), (10, 24000, 0), (10, 30.5, 1)):
            with self.assertRaises(ValueError):
                clip_ticks(0, seconds, num, den)

    def test_request(self):
        args = argparse.Namespace(
            project=Path("."), op="sequence", clip_start=0, reading=None, degrees=None
        )
        with patch.object(controller, "request", return_value={}) as old:
            with self.assertRaises(RuntimeError):
                controller.command(args)
            old.assert_called_once()
        with patch.object(
            controller, "request", return_value={"clip_start": 0}
        ) as call:
            controller.command(args)
            call.assert_called_once_with(
                Path(".").resolve(), "sequence", degrees=0, clip_start=0
            )
            call.reset_mock()
            for first, reading, degrees in [
                (-1, None, 0),
                (0, "pause", 0),
                (0, None, 46),
            ]:
                args.clip_start, args.reading, args.degrees = first, reading, degrees
                with self.assertRaises(ValueError):
                    controller.command(args)
            call.assert_not_called()


class ShotPlan(unittest.TestCase):
    example = Path(__file__).resolve().parents[2] / "examples/unreal-studio"

    def setUp(self):
        self.recipe = benchmark.read(self.example / "shot-plan.json")
        self.files = benchmark.manifest(self.example, {})["files"]

    def layout(self):
        return shot_plan.layout(self.recipe, self.files)

    def test_story_and_native_indices(self):
        plan = self.layout()
        self.assertEqual([f["story"] for f in plan["frames"]], list(range(300)))
        for frame in plan["frames"]:
            i = frame["story"]
            label = "detail" if 92 <= i < 100 else "wide" if i < 150 else "next"
            self.assertEqual(frame["setup"], label)
            self.assertEqual(frame["source"], i if i < 150 else i - 150)
            self.assertEqual(
                frame["index"], i - 86 if label == "detail" else frame["source"]
            )
        self.assertEqual(
            plan["jobs"]["detail"],
            dict(first=86, stop=102, rendered=16, selected=8, handles=8, unused=0),
        )
        self.assertEqual(plan["jobs"]["wide"]["unused"], 8)

    def test_longest_worker_and_extra_cost(self):
        plan = shot_plan.compare(self.layout(), "test", 3.6, 600, 1, 0.01)
        one, two = plan["scenarios"]
        for key, price in (("selected", 0.3), ("handles", 0.008), ("unused", 0.008)):
            self.assertAlmostEqual(plan["render_costs"][key]["usd"], price)
        self.assertEqual(one["elapsed_seconds"], 916)
        self.assertEqual(two["elapsed_seconds"], 766)
        self.assertAlmostEqual(one["total_usd"], 0.926)
        self.assertAlmostEqual(two["total_usd"], 1.536)
        self.assertAlmostEqual(two["usd_per_delivered_frame"], 1.536 / 300)
        self.assertCountEqual(
            [s for worker in two["workers"] for s in worker["setups"]],
            ["wide", "next", "detail"],
        )

    def test_invalid_inputs(self):
        for key, value in [
            ("cuts", []),
            ("cuts", [[]]),
            ("cuts", [[1, "wide"]]),
            ("cuts", [[0, "wide"], [0, "detail"], [150, "next"]]),
            ("before", -1),
            ("stop", 301),
            ("fps", 24),
            ("profile", "draft"),
            ("version", True),
            ("preset", {}),
            ("audio", ""),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                shot_plan.layout({**self.recipe, key: value}, self.files)
        for key, value in [("history", "simulation"), ("camera", ""), ("start", 93)]:
            setup = self.recipe["setups"]["detail"]
            with patch.dict(setup, {key: value}), self.assertRaises(ValueError):
                self.layout()
        for value in (float("nan"), float("inf"), -1):
            with self.assertRaises(ValueError):
                shot_plan.compare(self.layout(), "test", 1, value, 1, 0)

    def test_snapshot_and_identity(self):
        initial = self.layout()["render_id"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            project = root / "Stage.uproject"
            project.write_bytes((self.example / project.name).read_bytes())
            source = root / "Content"
            source.mkdir()
            asset = source / "A.uasset"
            asset.write_bytes(b"one")
            self.files = benchmark.manifest(root, {})["files"]
            with self.assertRaises(ValueError):
                self.layout()
            self.recipe["files"] = self.files
            self.assertNotEqual(initial, self.layout()["render_id"])
            asset.write_bytes(b"two")
            self.files = benchmark.manifest(root, {})["files"]
            with self.assertRaises(ValueError):
                self.layout()
            asset.unlink()
            self.files = benchmark.manifest(root, {})["files"]
            with self.assertRaises(ValueError):
                self.layout()
        self.recipe["files"] = self.files
        self.recipe["preset"]["samples"] += 1
        self.assertNotEqual(initial, self.layout()["render_id"])

    def test_cli_offline(self):
        cmd = [
            sys.executable,
            "-E",
            str(Path(benchmark.__file__)),
            "plan",
            str(self.example / "shot-plan.json"),
            "--project",
            str(self.example),
            "--hourly",
            "1",
            "--staging",
            "600",
            "--seconds-per-frame",
            "1",
            "--ancillary",
            "0.01",
        ]

        def run(*extra):
            return subprocess.check_output(cmd + list(extra), env={}, text=True)

        first = json.loads(run("--provider", "vast"))
        second = json.loads(run("--provider", "runpod", "--hourly", "2"))
        for name in ("salad", "modal", "runpod-community", "unconfigured"):
            with self.subTest(provider=name):
                other = json.loads(run("--provider", name))
                self.assertFalse(other["provisioning_enabled"])
                self.assertEqual(other["render_id"], first["render_id"])
                self.assertEqual(other["frames"], first["frames"])
        self.assertFalse(first["provisioning_enabled"])
        self.assertEqual(first["render_id"], second["render_id"])
        self.assertEqual(first["frames"], second["frames"])
        self.assertNotEqual(first["scenarios"], second["scenarios"])
        self.assertIn("2 worker(s)", run("--summary"))

    def test_single_setup_clipped_handles(self):
        self.recipe.update(
            cuts=[[0, "wide"]], stop=149, setups={"wide": self.recipe["setups"]["wide"]}
        )
        plan = shot_plan.compare(self.layout(), "test", 1, 0, 1, 0)
        self.assertEqual(len(plan["scenarios"]), 1)
        self.assertEqual(plan["jobs"]["wide"]["handles"], 1)
        self.assertEqual(plan["scenarios"][0]["elapsed_seconds"], 150)
