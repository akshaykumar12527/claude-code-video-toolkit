"""Surface colour and age controls on synthetic painted meshes."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from face_brief import finish_settings, request
from portrait_paint import paint, _surface


class PortraitPaintTests(unittest.TestCase):
    def setUp(self):
        self.skin = np.array([210, 126, 84]) / 255.0
        self.target = np.array([140, 90, 60]) / 255.0
        self.input = np.full((120, 128, 3), [210, 126, 84], dtype=np.uint8)
        self.uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
        self.p = np.array([[-1, -0.05, -1.5], [1, -0.05, -1.5], [1, -0.05, 1], [-1, -0.05, 1]], float) * 0.1
        self.t = np.array([[0, 1, 2], [0, 2, 3]])
        self.fit = {"face": {"chin": -0.13, "half_width": 0.1}}
        self.profile = dict(
            origin=[0.0, 0.0, 0.0],
            spacing=0.1,
            jaw={"chin": -1.3},
            eyes={"size": [0.34, 0.27]},
            mouth={"width": 0.52, "centre": [0.0, -0.75], "source": "paint"},
            nose={"tip": [0.0, -0.13, -0.31], "width": 0.27},
        )

    def apply(self, **kw):
        opts = dict(
            image=self.input,
            uv=self.uv,
            vertices=self.p,
            facets=self.t,
            fit=self.fit,
            profile=self.profile,
            source=self.skin,
            target=self.target,
        )
        opts.update(kw)
        return paint(**opts)

    def test_brief_to_painted_surface(self):
        for style in ("toy", "painterly", "feature", "natural"):
            brief = request("A painter in her sixties, olive skin", style)
            finish = finish_settings(brief, self.skin)
            image, counts = paint(self.input, self.uv, self.p, self.t, self.fit, self.profile, **finish)
            self.assertGreater(counts["age_texels"], 0)
            np.testing.assert_array_equal(image[0, 0], [199, 151, 101])
        plain = finish_settings(request("A drummer", "feature"), self.skin)
        unchanged, _ = paint(self.input, self.uv, self.p, self.t, self.fit, self.profile, **plain)
        np.testing.assert_array_equal(unchanged, self.input)

    def test_partial_right_arm_override_with_offset_origin(self):
        # The right wrist has its own measurement. The other joints mirror the left.
        self.p[:, 1] = 0
        self.p[:, 2] -= 1
        self.p[:, 0] += 0.21
        joints = dict(el=[0.06, 0, -1], wr=[0.18, 0, -1], tip=[0.29, 0, -1])
        for name in joints:
            opts = dict(self.fit, centre_x=0.21, joints=joints)
            expected, _ = self.apply(fit=opts)
            opts["joints_right"] = {name: joints[name]}
            actual, _ = self.apply(fit=opts)
            np.testing.assert_array_equal(actual, expected)
            np.testing.assert_array_equal(actual[48, 15], [140, 90, 60])

    def test_scale_invariance_whites_dark_lines_and_shading(self):
        self.input[:10] = 255
        self.input[10:20] = 24
        self.input[20:30] = [168, 101, 67]
        original = self.input.copy()
        for scale in (0.6, 1.0, 1.4):
            result, stats = self.apply(
                vertices=self.p * scale, profile=dict(self.profile, spacing=0.1 * scale)
            )
            np.testing.assert_array_equal(result[:20], original[:20])
            np.testing.assert_allclose(result[25, 60], [112, 72, 48], atol=1)
            np.testing.assert_array_equal(result[70, 70], [140, 90, 60])
            np.testing.assert_array_equal(original, self.input)
            self.assertEqual(stats, dict(skin_texels=12800, age_texels=0))

    def test_age_uses_full_surface_and_covered_mouth(self):
        young, a = self.apply(age=19)
        old, b = self.apply(age=80)
        toy, c = self.apply(age=80, toy=True)
        self.assertEqual(a["age_texels"], 0)
        self.assertGreater(b["age_texels"], 0)
        self.assertLess(np.abs(toy.astype(float) - young).max(), np.abs(old.astype(float) - young).max())
        self.profile["mouth"]["source"] = "covered"
        covered, d = self.apply(age=80)
        self.assertLess(d["age_texels"], b["age_texels"])
        self.assertTrue(np.any(covered[75:105] != old[75:105]))
        self.profile["mouth"]["source"] = "estimate"
        self.profile["jaw"]["chin"] = None
        self.profile["nose"]["width"] = None
        np.testing.assert_array_equal(covered, self.apply(age=80)[0])

    def test_weathering_and_colour_near_pale_hair(self):
        self.input[:, 0:6] = [236, 183, 116]
        clean, _ = self.apply(target=self.skin)
        warmed, _ = self.apply(age=25, weathered=True, target=self.skin)
        self.assertTrue(np.any(warmed[:, 6:] != clean[:, 6:]))
        fair, _ = self.apply(target=[0.93, 0.75, 0.66])
        np.testing.assert_array_equal(fair[:, 0:6], self.input[:, 0:6])

    def test_no_repaint_below_head_except_inside_hand_and_forearm(self):
        # The same colour appears on the trousers and forearms.
        self.p[:, 2] -= 1
        with self.assertRaisesRegex(ValueError, "No matching"):
            self.apply()
        self.fit.update(joints=dict(el=[0.05, 0, -1], wr=[0.17, 0, -1], tip=[0.3, 0, -1]))
        self.p[:, 1] = 0
        out, _ = self.apply()
        self.assertTrue(np.all(out[60, 10] != self.input[60, 10]))
        np.testing.assert_array_equal(out[110, 60], self.input[110, 60])

    def test_overlapping_islands_are_not_a_second_face(self):
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.apply(
                uv=np.vstack([self.uv] * 2),
                vertices=np.vstack([self.p, self.p + [0, 0, -1]]),
                facets=np.vstack([self.t, self.t + 4]),
            )

    def test_texel_centres_split_across_chunks_with_degenerate_and_shared_edges(self):
        # Two triangles share a diagonal. The lower left corner is the bottom row in the image.
        facets = np.vstack([self.t, [0, 0, 0]])
        p, blocked = _surface((520, 520), self.uv, self.p, facets)
        self.assertFalse(blocked.any())
        self.assertTrue(np.isfinite(p).all())
        self.assertAlmostEqual(p[-1, 0, 2], -0.15 + 0.25 / 1040, places=6)
        self.assertAlmostEqual(p[0, -1, 0], 0.1 - 0.2 / 1040, places=6)
        self.assertAlmostEqual(p[0, -1, 2], 0.1 - 0.25 / 1040, places=6)

    def test_rejects_bad_inputs(self):
        for bad in [
            dict(source=[0.5] * 3),
            dict(target=[0, 0, 0]),
            dict(source=[2, 1, 1]),
            dict(age=-2),
            dict(age=float("nan")),
            dict(uv=self.uv * 1.1),
            dict(vertices=np.empty((0, 3)), uv=np.empty((0, 2))),
            dict(facets=self.t - 1),
            dict(facets=self.t.astype(float)),
            dict(image=self.input.astype(float)),
            dict(profile=dict(self.profile, spacing=0)),
        ]:
            with self.subTest(case=next(iter(bad))), self.assertRaises(ValueError):
                self.apply(**bad)

    def test_colour_reaches_the_open_collar_then_fades(self):
        # The bottom of the painted strip used to cross three visible necks.
        for shoulder in (-0.08, -0.11, -0.14):
            chin = -0.13
            p = self.p.copy()
            p[:, 2] -= 0.18
            fit = dict(self.fit, clothes={"below": chin + shoulder})
            painted, _ = self.apply(vertices=p, fit=fit)
            rows = painted[:, 64].astype(float)
            self.assertLessEqual(np.abs(np.diff(rows, axis=0)).max(), 4)
            np.testing.assert_array_equal(rows[65], [140, 90, 60])
            np.testing.assert_array_equal(
                rows[-1] if shoulder > -0.11 else rows[0],
                [210, 126, 84] if shoulder > -0.11 else [140, 90, 60],
            )

    def test_skin_at_the_sides_of_an_open_collar(self):
        for scale in (0.7, 1.0, 1.4):
            p = self.p.copy()
            p[:, 0] *= 2.8
            p[:, 2] -= 0.18
            painted, _ = self.apply(vertices=p * scale, profile=dict(self.profile, spacing=0.1 * scale))
            # Both shoulders, including 1.3 and 2 eye spacings on either side.
            for off in (0, 30, 46, 58):
                for col in (63 - off, 64 + off):
                    rows = painted[:, col].astype(float)
                    self.assertLessEqual(np.abs(np.diff(rows, axis=0)).max(), 4)
            np.testing.assert_array_equal(painted[0, 110], [140, 90, 60])
            np.testing.assert_array_equal(painted[-1, 110], self.input[-1, 110])

    def test_colour_crosses_elbows_and_fades_around_upper_arms(self):
        # Slice through exposed arms on a standing figure. Keep the centre of
        # the shirt and both sides of the strip beyond the hands unchanged.
        for scale in (0.7, 1.0, 1.4):
            ref = dict(sh=[0.22, 0, -0.5], el=[0.42, 0, -0.5], wr=[0.62, 0, -0.5], tip=[0.76, 0, -0.5])
            fit = dict(self.fit, joints={key: np.array(pt) * scale for key, pt in ref.items()})
            p = self.p.copy()
            p[:, 0] *= 9
            p[:, 1] = 0
            p[:, 2] -= 0.475
            image = np.full((120, 900, 3), [210, 126, 84], np.uint8)
            out, _ = self.apply(
                vertices=p * scale, image=image, fit=fit, profile=dict(self.profile, spacing=0.1 * scale)
            )
            row = out[60].astype(float)
            self.assertLessEqual(np.abs(np.diff(row, axis=0)).max(), 6)
            for x in (0, 449, 899):
                np.testing.assert_array_equal(row[x], [210, 126, 84])
            for on_arm in (110, 150, 210, 310, 380):
                for col in (449 - on_arm, 450 + on_arm):
                    np.testing.assert_array_equal(row[col], [140, 90, 60])
            self.assertLessEqual(np.abs(np.diff(out[:, 560].astype(float), axis=0)).max(), 6)

    def test_clothing_sample_protects_similar_sleeves(self):
        for sleeve in ([149, 115, 62], [211, 135, 105], [199, 101, 57]):
            self.input[:, :64] = sleeve
            fit = dict(self.fit, clothes={"colours": [np.array(sleeve) / 255.0]})
            p = self.p.copy()
            p[:, 2] -= 0.18
            # The shirt and the open neck occupy adjacent texels.
            out, _ = self.apply(fit=fit, vertices=p)
            np.testing.assert_array_equal(out[65, 63], sleeve)
            np.testing.assert_array_equal(out[65, 64], [140, 90, 60])

    def test_invariant_to_triangle_order_and_repeatable_weathering(self):
        ordered, c1 = self.apply(age=34, weathered=True)
        reversed_, c2 = self.apply(age=34, weathered=True, facets=self.t[::-1])
        np.testing.assert_array_equal(ordered, reversed_)
        self.assertEqual(c1, c2)
        self.assertTrue(c1["age_texels"] > 0)

    def test_unmapped_gaps_and_unrelated_ink(self):
        uv = self.uv * 0.5
        shaded, _ = self.apply(uv=uv)
        np.testing.assert_array_equal(shaded[-1, 62], [140, 90, 60])
        np.testing.assert_array_equal(shaded[-1, 65], [140, 90, 60])
        np.testing.assert_array_equal(shaded[-1, 70], self.input[-1, 70])
        np.testing.assert_array_equal(shaded[-1, -1], self.input[-1, -1])
        np.testing.assert_array_equal(shaded[0, 0], self.input[0, 0])
