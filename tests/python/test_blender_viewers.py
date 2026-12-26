"""Opt-in browser checks for the local Blender inspection pages.

    BLENDER_BROWSER=chromium uv run python -m unittest discover -s tests/python -p test_blender_viewers.py -v

Uses the Playwright installation in playwright/, FFmpeg and ffprobe. No Blender or model required.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "lib/blender"), str(ROOT / "tools")]
import blender_compare
import blender_loupe
import portrait_orbit

BROWSER = os.environ.get("BLENDER_BROWSER")


@unittest.skipUnless(BROWSER, "Set BLENDER_BROWSER to run the local viewer checks")
class Viewers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def visit(self, target, mode):
        script = ROOT / "playwright/scripts/check-blender-viewers.cjs"
        subprocess.run(["node", str(script), BROWSER, mode, str(target)], check=True, timeout=90)

    def orbit_page(self, meta, payload):
        template = Path(portrait_orbit.__file__).with_suffix(".html").read_text(encoding="utf-8")
        page = self.root / "turn.html"
        page.write_text(
            template.replace("{{MESH}}", payload).replace("{{SETTINGS}}", json.dumps(meta)),
            encoding="utf-8",
        )
        return page

    def test_move_the_same_square_on_both_stills(self):
        # Encode each pixel's location. Only the bottom right square differs.
        y, x = np.indices((31, 49), dtype=np.uint8)
        first = np.stack((x, y, x ^ y), axis=2)
        second = first.copy()
        second[-8:, -8:, 2] = 255
        a, b = self.root / "a.png", self.root / "b.png"
        Image.fromarray(first).save(a)
        Image.fromarray(second).save(b)
        page = self.root / "still.html"
        self.assertEqual(blender_loupe.build(a, b, page, size=8)[:2], (41, 23))
        self.visit(page, "loupe")

    def test_still_retry_keeps_the_selected_piece(self):
        # A tall base and a wide detail make an incorrect draw range visible.
        def quad(x, z):
            p = np.array([[-x, 0, -z], [x, 0, -z], [x, 0, z], [-x, 0, z]])
            n = np.tile([0, -1, 0], (4, 1))
            return p, n, np.array([[0, 1, 2], [0, 2, 3]])

        meta, payload, _ = portrait_orbit._pack([quad(1, 5), quad(5, 1)], 1)
        self.visit(self.orbit_page(meta, payload), "still")
        for piece in ("base", "detail"):
            with Image.open(self.root / f"{piece}.png") as image:
                self.assertEqual((image.format, image.mode), ("PNG", "RGBA"))
                y, x = np.where(np.asarray(image)[:, :, 3] == 255)
                self.assertGreater(len(y), 500)
                long, short = (y, x) if piece == "base" else (x, y)
                self.assertGreater(np.ptp(long), 2 * np.ptp(short))

    def test_seek_and_replay_changed_triangles(self):
        # The first jump wraps both signed coordinate and normal differences.
        # Alternate diagonals, then seek to a frame with no index changes.
        poses, expected = [], []
        for i, y in enumerate([-1, 1, 0, 1, -1]):
            p = np.array([[-1, y, -1], [1, y, -1], [1, y, 1], [-1, y, 1]])
            n = np.tile([0, (-1) ** i, 0], (4, 1))
            t = np.array([[0, 1, 3], [1, 2, 3]] if i % 2 else [[0, 1, 2], [0, 2, 3]])
            poses.append([(p, n, t)])
            expected.append([a.ravel().tolist() for a in (p * 32767, n * 127, t)])
        meta, payload, _ = portrait_orbit._sequence(poses, 1)
        meta.update(first=47, fps=12)
        page = self.orbit_page(meta, payload)
        (self.root / "buffers.json").write_text(json.dumps(expected), encoding="utf-8")
        self.visit(page, "orbit")

        with Image.open(self.root / "pose.png") as image, Image.open(self.root / "live.png") as screen:
            self.assertEqual((image.format, image.mode), ("PNG", "RGBA"))
            rgba = np.asarray(image).astype(float)
            live = np.asarray(screen.convert("RGB")).astype(float)
        # A CSS edge between pixels can add a row to the screenshot.
        h, w = rgba.shape[:2]
        self.assertIn(live.shape[:2], [(h, w), (h + 1, w)])
        rgb, alpha = rgba[:, :, :3], rgba[:, :, 3]
        opaque = alpha == 255
        edge = (alpha > 0) & (alpha < 255)
        self.assertGreater((alpha == 0).sum(), 500)
        self.assertGreater(opaque.sum(), 500)
        self.assertGreater(edge.sum(), 20)
        # This flat quad has one colour. Edge pixels need the straight colour
        # too or they form a dark line when placed over a pale background.
        self.assertLess(float(np.abs(rgb[edge] - rgb[opaque].mean(axis=0)).mean()), 6)
        self.assertLess(
            min(np.abs(rgb - live[j : j + h])[opaque].mean() for j in range(len(live) - h + 1)), 4
        )

    def test_both_halves_show_the_selected_frame(self):
        left, right = self.root / "first", self.root / "second"
        left.mkdir()
        right.mkdir()
        # Independent colours identify both the source frame and the side.
        colours = [
            ((35, 91, 158), (202, 91, 41)),
            ((85, 138, 108), (130, 170, 72)),
            ((185, 71, 66), (37, 119, 181)),
        ]
        for i, pair in enumerate(colours, 31):
            for folder, rgb in zip([left, right], pair):
                Image.new("RGB", (192, 108), rgb).save(folder / f"{i:04}.png")
        page = blender_compare.compare(left, right, self.root / "pair", fps=24)
        self.visit(page, "split")
        for frame, pair in enumerate(colours):
            for split in (0, 50, 100):
                with self.subTest(frame=frame, split=split):
                    with Image.open(page.parent / f"{frame}-{split}.png") as image:
                        rgb = np.asarray(image.convert("RGB"), dtype=float)
                    h, w = rgb.shape[:2]
                    for x in (w // 4, 3 * w // 4):
                        patch = rgb[h // 3 : 2 * h // 3, x - 8 : x + 8]
                        target = pair[int(x * 100 >= w * split)]
                        np.testing.assert_allclose(patch.mean((0, 1)), target, atol=6, rtol=0)


if __name__ == "__main__":
    unittest.main()
