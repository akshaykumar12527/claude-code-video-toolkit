"""ideogram4.py --model 4.6 and --edit: sizes, tiers, what a render or an edit costs, what is sent.

    uv run python -m unittest tests/python/test_ideogram46.py -v

Nothing here calls Ideogram: the HTTP calls are faked.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import ideogram4 as ig  # noqa: E402


class SizeRulesTest(unittest.TestCase):
    def test_sizes_inside_the_rules_pass(self):
        for size in ("auto", "auto_2k", "auto_4k", "1920x1088", "2560x1440", "1440x2560", "4096x4096", "8192x2048"):
            self.assertIsNone(ig.size_error_46(size, "medium"), size)

    def test_a_side_that_is_not_a_multiple_of_32_is_refused_with_a_size_to_try(self):
        self.assertIn("multiples of 32", ig.size_error_46("1920x1080", "medium"))
        self.assertIn("2560x1440", ig.size_error_46("1280x720", "medium"))

    def test_more_than_4096x4096_pixels_is_refused(self):
        self.assertIn("4096x4096", ig.size_error_46("4128x4096", "low"))

    def test_a_shape_past_six_to_one_and_a_side_past_8192_are_refused(self):
        self.assertIn("6:1", ig.size_error_46("2048x256", "low"))
        self.assertIn("8192", ig.size_error_46("8224x1024", "low"))

    def test_source_and_nonsense_are_refused(self):
        self.assertIn("source images", ig.size_error_46("source", "low"))
        self.assertIn("WIDTHxHEIGHT", ig.size_error_46("big", "low"))

    def test_the_draft_tier_stops_at_2k(self):
        self.assertIsNone(ig.size_error_46("2048x2048", "very_low"))
        self.assertIn("FLASH", ig.size_error_46("auto_4k", "very_low"))
        self.assertIn("FLASH", ig.size_error_46("3840x2176", "very_low"))


class CostTest(unittest.TestCase):
    def test_a_render_over_2048x2048_pixels_is_billed_as_4k(self):
        self.assertEqual(ig.cost_46("medium", "2560x1440"), 0.06)
        self.assertEqual(ig.cost_46("medium", "3840x2176"), 0.12)
        self.assertEqual(ig.cost_46("high", "auto_4k"), 0.20)
        self.assertEqual(ig.cost_46("low", None), 0.03)
        self.assertEqual(ig.cost_46("very_low", "1920x1088"), 0.008)


class RequestTest(unittest.TestCase):
    def post(self, **kwargs):
        class Reply:
            status_code = 200
            content = b"png"

            def json(self):
                return {"data": [{"url": "https://example.invalid/a.png", "seed": 1}]}

            def raise_for_status(self):
                pass

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(ig.requests, "post", return_value=Reply()) as post, \
                mock.patch.object(ig.requests, "get", return_value=Reply()), \
                mock.patch.object(ig, "record_spend") as spend, \
                mock.patch.object(ig.sys, "platform", "linux"):
            out = ig.generate("key", output_path=str(Path(tmp) / "a.png"), model="4.6", **kwargs)
            self.assertIsNotNone(out)
        return post.call_args, spend.call_args

    def test_a_caption_goes_to_the_4_6_endpoint_as_one_prompt_field(self):
        call, spend = self.post(json_prompt={"high_level_description": "x"}, rendering_speed="FLASH")
        self.assertEqual(call.args[0], ig.API_URL_46)
        fields = call.kwargs["files"]
        self.assertEqual(fields["prompt"][1], '{"high_level_description":"x"}')
        self.assertEqual(fields["quality"][1], "very_low")
        self.assertNotIn("size", fields)
        self.assertEqual(spend.kwargs["cost_usd"], 0.008)
        self.assertEqual(spend.kwargs["model"], "4.6")

    def test_a_4k_size_is_sent_and_costed_as_4k(self):
        call, spend = self.post(text_prompt="a card", rendering_speed="QUALITY", resolution="auto_4k")
        self.assertEqual(call.kwargs["files"]["size"][1], "auto_4k")
        self.assertEqual(call.kwargs["files"]["quality"][1], "high")
        self.assertEqual(spend.kwargs["cost_usd"], 0.20)


class EditTest(unittest.TestCase):
    def setUp(self):
        from PIL import Image, ImageDraw
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.image, self.big, self.ref = str(d / "a.png"), str(d / "big.png"), str(d / "ref.jpg")
        Image.new("RGB", (640, 384), "navy").save(self.image)
        Image.new("RGB", (2560, 2048), "navy").save(self.big)
        Image.new("RGB", (64, 64), "red").save(self.ref)
        self.mask, self.white, self.small = str(d / "m.png"), str(d / "white.png"), str(d / "small.png")
        m = Image.new("L", (640, 384), 255)
        ImageDraw.Draw(m).rectangle([10, 10, 100, 100], fill=0)
        m.save(self.mask)
        Image.new("L", (640, 384), 255).save(self.white)
        Image.new("L", (320, 192), 0).save(self.small)
        self.out = str(d / "out.png")

    def run_edit(self, **kwargs):
        class Reply:
            status_code = 200
            content = b"png"

            def json(self):
                return {"data": [{"url": "https://example.invalid/a.png"}]}

            def raise_for_status(self):
                pass

        with mock.patch.object(ig.requests, "post", return_value=Reply()) as post, \
                mock.patch.object(ig.requests, "get", return_value=Reply()), \
                mock.patch.object(ig, "record_spend") as spend, \
                mock.patch.object(ig.sys, "platform", "linux"):
            out = ig.edit("key", output_path=self.out, **kwargs)
        return out, post, spend

    def test_an_edit_sends_the_image_and_the_instruction_to_precise_edit(self):
        out, post, spend = self.run_edit(image=self.image, instruction="Remove the mug")
        self.assertEqual(out, self.out)
        self.assertEqual(post.call_args.args[0], ig.API_URL_EDIT_46)
        fields = post.call_args.kwargs["files"]
        names = [name for name, _ in fields]
        self.assertEqual(names, ["prompt", "quality", "image"])
        self.assertEqual(dict(fields)["prompt"][1], "Remove the mug")
        self.assertEqual(dict(fields)["quality"][1], "medium")
        self.assertEqual(dict(fields)["image"][2], "image/png")
        self.assertEqual(spend.call_args.args[2], "edits")
        self.assertEqual(spend.call_args.kwargs["cost_usd"], 0.06)

    def test_references_repeat_and_a_mask_goes_with_them(self):
        _, post, _ = self.run_edit(image=self.image, instruction="x", references=[self.ref, self.ref],
                                   mask=self.mask, rendering_speed="QUALITY")
        names = [name for name, _ in post.call_args.kwargs["files"]]
        self.assertEqual(names, ["prompt", "quality", "image", "reference_images", "reference_images", "mask"])
        self.assertEqual(post.call_args.kwargs["files"][3][1][2], "image/jpeg")

    def test_an_image_over_2048x2048_pixels_costs_the_larger_price_except_as_a_draft(self):
        _, _, spend = self.run_edit(image=self.big, instruction="x")
        self.assertEqual(spend.call_args.kwargs["cost_usd"], 0.20)
        _, _, spend = self.run_edit(image=self.big, instruction="x", rendering_speed="FLASH")
        self.assertEqual(spend.call_args.kwargs["cost_usd"], 0.008)

    def test_nothing_is_sent_when_a_file_breaks_the_rules(self):
        cases = [
            (dict(image=str(Path(self.tmp.name) / "none.png")), "no such file"),
            (dict(image=self.image, references=[self.ref] * 5), "at most 4"),
            (dict(image=self.image, references=[self.ref] * 4, mask=self.mask), "at most 3"),
            (dict(image=self.image, mask=self.white), "both black"),
            (dict(image=self.image, mask=self.small), "same size"),
        ]
        for kwargs, expected in cases:
            refs, mask = kwargs.get("references", []), kwargs.get("mask")
            self.assertTrue(any(expected in p for p in ig.edit_errors(kwargs["image"], refs, mask)), expected)
            out, post, spend = self.run_edit(instruction="x", **kwargs)
            self.assertIsNone(out)
            post.assert_not_called()
            spend.assert_not_called()


class EditArgumentsTest(unittest.TestCase):
    def parse(self, *argv):
        with mock.patch.object(sys, "argv", ["ideogram4.py", *argv]), \
                mock.patch.object(sys, "stderr"), self.assertRaises(SystemExit) as stop:
            ig.main()
        return stop.exception.code

    def test_an_edit_needs_a_plain_instruction_and_takes_no_size_or_older_model(self):
        self.assertEqual(self.parse("--edit", "a.png", "--json", "c.json", "--output", "o.png"), 2)
        self.assertEqual(self.parse("--edit", "a.png", "--prompt", "x", "--resolution", "auto", "--output", "o.png"), 2)
        self.assertEqual(self.parse("--edit", "a.png", "--prompt", "x", "--model", "4.5", "--output", "o.png"), 2)

    def test_a_mask_or_a_reference_without_an_edit_is_refused(self):
        self.assertEqual(self.parse("--mask", "m.png", "--prompt", "x", "--output", "o.png"), 2)
        self.assertEqual(self.parse("--reference", "r.png", "--prompt", "x", "--output", "o.png"), 2)


if __name__ == "__main__":
    unittest.main()
