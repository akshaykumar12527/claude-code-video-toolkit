"""No editor or lease required."""

from pathlib import Path
import argparse
import importlib.util
from unittest.mock import patch
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from check_linear import fixture, measure, read_rgb, CHART
from stage import validate, render_range

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_controller as studio


class Linear(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(render_range("exr", [3, 6]), (3, 6))
        self.assertEqual(render_range("draft"), (0, 150))
        for invalid in ([3, 3], [2, 1], [True, 10], [-1, 8], [0, 151], [3], [0, 1.0]):
            with self.assertRaises(ValueError):
                render_range("exr", invalid)
        self.assertEqual(render_range("hd", [149, 150]), (149, 150))
        with self.assertRaises(ValueError):
            render_range("draft", [3, 6])

    def test_hd_preview_keeps_source_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = argparse.Namespace(
                project=root,
                op="render",
                profile="hd",
                bounds=[92, 94],
                sequence="Test",
            )
            with (
                patch.object(studio, "request", return_value={"directory": tmp}),
                patch.object(studio.shutil, "which", return_value="ffmpeg"),
                patch.object(studio.subprocess, "run") as encode,
            ):
                Image.new("RGB", (1920, 1080)).save(root / "shot_0092.png")
                with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                    studio.command(args)
                encode.assert_not_called()
                Image.new("RGB", (1920, 1080)).save(root / "shot_0093.png")
                result = studio.command(args)
                self.assertEqual(
                    (result["first"], result["stop"], result["frames"]), (92, 94, 2)
                )
                cmd = encode.call_args.args[0]
                self.assertEqual(cmd[cmd.index("-start_number") + 1], "92")
                self.assertLess(cmd.index("-start_number"), cmd.index("-i"))

    def test_fixed_camera_only(self):
        validate(fixture())
        for bias in (False, 9, float("nan")):
            with self.assertRaises(ValueError):
                validate(fixture(bias))
        scene = fixture()
        scene["ChipGrey"]["exposure_bias"] = 0
        with self.assertRaises(ValueError):
            validate(scene)

    @unittest.skipUnless(importlib.util.find_spec("OpenEXR"), "Optional OpenEXR reader")
    def test_half_float_round_trip(self):
        rgb = np.zeros((1080, 1920, 3), dtype="<f4")
        for i, patch in enumerate(CHART.values()):
            x, y = 960 + (i % 5 - 2) * 410, 320 + 440 * (i // 5)
            rgb[y - 20 : y + 20, x - 20 : x + 20] = patch
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chart.exr"
            import OpenEXR

            OpenEXR.File({}, {"RGB": rgb.astype(np.float16)}).write(str(path))
            out = read_rgb(path)
            self.assertTrue(all(v["passed"] for v in measure(out, 0).values()))
            self.assertFalse(measure(out, 1)["ChipGrey"]["passed"])
            self.assertFalse(measure(np.clip(out, 0, 1), 0)["ChipFour"]["passed"])

    @unittest.skipUnless(importlib.util.find_spec("OpenEXR"), "Optional OpenEXR reader")
    def test_sequence_header_and_pixels(self):
        import OpenEXR

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = argparse.Namespace(
                project=root, op="render", profile="exr", bounds=[8, 9], sequence="Test"
            )
            rgb = np.zeros((1080, 1920, 3), dtype=np.float16)
            header = {
                "unreal/sequenceFrameNumber": "0008",
                "unreal/frameRate": "30.0",
                "chromaticities": (0.64, 0.33, 0.30, 0.60, 0.15, 0.06, 0.3127, 0.329),
            }

            def write(data):
                OpenEXR.File(dict(data), {"RGB": rgb}).write(
                    str(root / "shot_0008.exr")
                )

            with patch.object(studio, "request", return_value={"directory": tmp}):
                write(header)
                self.assertEqual(studio.command(args)["frames"], 1)
                for key in header:
                    write({k: v for k, v in header.items() if k != key})
                    with self.assertRaisesRegex(RuntimeError, "metadata"):
                        studio.command(args)
                rgb[0, 0, 0] = np.inf
                write(header)
                with self.assertRaisesRegex(RuntimeError, "finite"):
                    studio.command(args)
