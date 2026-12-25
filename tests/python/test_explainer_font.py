"""concept-explainer-short draws its text in config.json's `font` when one is set (the default fonts have no CJK or
Thai glyphs), and wraps text written without spaces (Chinese, Japanese) by its measured width."""
import importlib.util
import io
import json
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "concept-explainer-short"
FONT = ROOT / "tests" / "render-baseline" / "public" / "fonts" / "BaselineSans.ttf"   # DejaVu Sans, in the repo


class Project(unittest.TestCase):
    def build(self, **config):
        """The template's build.py imported from a project copy whose config.json carries `config`"""
        tmp = Path(tempfile.mkdtemp(prefix="ces-font-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copy(TEMPLATE / "build.py", tmp / "build.py")
        cfg = json.loads((TEMPLATE / "config.json").read_text(encoding="utf-8"))
        (tmp / "config.json").write_text(json.dumps({**cfg, **config}), encoding="utf-8")
        spec = importlib.util.spec_from_file_location(f"ces_build_{tmp.name}", tmp / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        return build, tmp


class FontTests(Project):
    def test_the_configured_font_draws_the_text(self):
        build, _ = self.build(font=str(FONT))
        self.assertEqual(Path(build._load_font(40).path), FONT)

    def test_a_font_in_the_project_is_found_by_its_relative_path(self):
        build, tmp = self.build(font="fonts/Own.ttf")
        (tmp / "fonts").mkdir()
        shutil.copy(FONT, tmp / "fonts" / "Own.ttf")
        self.assertEqual(Path(build._load_font(40).path).resolve(), (tmp / "fonts" / "Own.ttf").resolve())

    def test_font_index_picks_the_face_in_a_collection(self):
        build, _ = self.build(font="/fonts/Collection.ttc", fontIndex=2)
        with mock.patch.object(build.ImageFont, "truetype", return_value="face") as truetype:
            self.assertEqual(build._load_font(40), "face")
        truetype.assert_called_once_with("/fonts/Collection.ttc", 40, index=2)

    def test_a_missing_font_falls_back_to_the_defaults_and_says_so_once(self):
        build, _ = self.build(font="/nowhere/NoSuch.ttf")
        default, _ = self.build()
        out = io.StringIO()
        with redirect_stdout(out):
            got = [build._load_font(40), build._load_font(60)]
        self.assertEqual(getattr(got[0], "path", None), getattr(default._load_font(40), "path", None))
        self.assertEqual(out.getvalue().count("NoSuch.ttf"), 1)

    def test_text_drawn_in_another_font_is_not_taken_from_the_cache(self):
        plain, _ = self.build()
        own, _ = self.build(font=str(FONT))
        with mock.patch.object(own, "TEXT_CACHE", plain.TEXT_CACHE):   # one project's cache, the font changed
            self.assertNotEqual(plain.headline_png("Hello", 60, "#FFFFFF", 800), own.headline_png("Hello", 60, "#FFFFFF", 800))
            self.assertNotEqual(plain.render_caption_png("HELLO"), own.render_caption_png("HELLO"))


class WrapTests(Project):
    def setUp(self):
        self.mod, _ = self.build()
        self.font = ImageFont.truetype(str(FONT), 40)
        self.draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))

    def wrap(self, text, max_w):
        lines = self.mod._wrap(self.draw, text, self.font, max_w)
        for ln in lines:
            self.assertLessEqual(self.draw.textbbox((0, 0), ln, font=self.font)[2], max_w, ln)
        return lines

    def test_text_without_spaces_wraps_by_width(self):
        text = "天空为什么是蓝色的因为空气把蓝光散射得最多，所以四面八方都是蓝的。"
        lines = self.wrap(text, 400)
        self.assertGreater(len(lines), 1)
        self.assertEqual("".join(lines), text)                    # no spaces put in
        self.assertFalse([ln for ln in lines if ln[0] in "，。"])   # a comma or full stop never starts a line

    def test_latin_words_and_numbers_stay_whole_in_mixed_text(self):
        text = "用 AI 写代码，100% 在本机跑完再交给 Codex 复核"
        lines = self.wrap(text, 150)
        self.assertEqual(re.sub(r"\s", "", "".join(lines)), re.sub(r"\s", "", text))
        for word in ("AI", "100%", "Codex"):
            self.assertTrue(any(word in ln for ln in lines), (word, lines))

    def test_text_with_spaces_wraps_as_before(self):
        lines = self.wrap("Why is the sky blue on a clear day but red at sunset?", 500)
        self.assertEqual(lines, ["Why is the sky blue on a", "clear day but red at", "sunset?"])


if __name__ == "__main__":
    unittest.main()
