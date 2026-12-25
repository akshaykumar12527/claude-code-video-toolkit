"""One brief and a synthetic face, with and without a visible lower face."""

import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from face_brief import finish_settings, model_prompt, request
from face_profile import measure


class RequestTests(unittest.TestCase):
    def test_explicit_and_unmentioned(self):
        spec = request(
            "An artist with a small nose, full lips, hooded eyes and a square jaw. Blue gloves.", "Feature"
        )
        for k, name in [("nose", "small"), ("mouth", "full"), ("lids", "hooded"), ("jaw", "square")]:
            self.assertEqual(spec["traits"][k], name)
        self.assertIn("brows", spec["from_model"])
        self.assertIn("Blue gloves.", model_prompt(spec))
        self.assertIsNone(spec["traits"]["age"])
        self.assertFalse(spec["long_garment"])
        settings = finish_settings(spec, [0.6, 0.4, 0.3])
        self.assertEqual(settings["source"], settings["target"])
        self.assertIsNone(settings["age"])

    def test_known_styles(self):
        for style in ["feature", "toy", "natural", "painterly"]:
            self.assertEqual(request("A swimmer", style)["toy"], style == "toy")
        for sentence, style in [("A painter", "photo"), ("  ", "toy")]:
            with self.assertRaises(ValueError):
                request(sentence, style)

    def test_ages(self):
        cases = [
            ("in her thirties", [30, 39]),
            ("in his 70s", [70, 79]),
            ("about sixty-two", [62, 62]),
            ("a 9-year-old", [9, 9]),
            ("a child of 11", [11, 11]),
            ("a teenage traveller", [13, 19]),
            ("a parent of two", None),
            ("a musician aged nineteen", [19, 19]),
        ]
        for text, age in cases:
            with self.subTest(text=text):
                self.assertEqual(request(text, "toy")["traits"]["age"], age)
        self.assertTrue(request("about fifty", "toy")["approximate_age"])
        self.assertFalse(request("fifty years old", "toy")["approximate_age"])

    def test_skin_and_accessories(self):
        spec = request(
            "A weathered singer with dark brown skin in a light coat, wire glasses and a short beard",
            "natural",
        )
        self.assertEqual(spec["traits"]["skin"], "dark brown")
        self.assertTrue(spec["covered_lip"])
        self.assertEqual(spec["traits"]["glasses"], "wire glasses")
        self.assertTrue(finish_settings(spec, [1, 1, 1])["weathered"])
        self.assertFalse(spec["long_garment"])
        spec = request(
            "A person with brown hair, no beard or moustache, without glasses, in a long coat", "toy"
        )
        self.assertFalse(spec["covered_lip"])
        self.assertIsNone(spec["traits"]["skin"])
        self.assertIsNone(spec["traits"]["glasses"])
        self.assertTrue(spec["long_garment"])
        self.assertEqual(request("A tan-skinned dancer", "feature")["traits"]["skin"], "tan")

    def test_age_or_count(self):
        for text in (
            "A scarf around one shoulder",
            "A man about six feet tall",
            "A trail of about ten footprints",
        ):
            spec = request(text, "natural")
            self.assertIsNone(spec["traits"]["age"])
            self.assertFalse(spec["approximate_age"])
            self.assertGreater(spec["height_m"], 1.25)
        self.assertFalse(
            request("A person aged 60 with a scarf around one shoulder", "toy")["approximate_age"]
        )

    def test_ranges(self):
        for text in (
            "aged 50 to 59",
            "aged 50-59",
            "between 50 and 59",
            "50 to 59 years old",
            "50–59-year-old",
        ):
            with self.subTest(text=text):
                spec = request(text, "toy")
                self.assertEqual(spec["traits"]["age"], [50, 59])
                self.assertTrue(spec["approximate_age"])
        self.assertIsNone(request("aged 59-50", "toy")["traits"]["age"])

    def test_exclusions_and_list(self):
        for text in ["A man with no hair and a full beard", "A singer without a cap but with a beard"]:
            self.assertTrue(request(text, "feature")["covered_lip"])
        for text in ["A man with no glasses, beard or moustache", "No glasses, beard, or moustache"]:
            spec = request(text, "toy")
            self.assertFalse(spec["covered_lip"])
            self.assertIsNone(spec["traits"]["glasses"])

    def test_measuring_frame_is_independent_of_stature_and_outfit(self):
        for text in (
            "A tall bearded man",
            "A painter, short grey beard, wire glasses",
            "A short woman",
            "A woman about five feet tall",
            "A man with a tall hat",
            "A boy with no age given",
        ):
            with self.subTest(text=text):
                self.assertEqual(request(text, "feature")["height_source"], "standard frame")
        self.assertEqual(request("A seven-year-old with a tall hat", "toy")["height_source"], "child frame")

    def test_age_and_weather_belong_to_the_person(self):
        for text in ("A boy in a weathered coat", "A woman aged 25 in a sixties dress"):
            spec = request(text, "feature")
            self.assertFalse(spec["traits"]["weathered"])
            self.assertNotEqual(spec["traits"]["age"], [60, 69])
        self.assertTrue(request("A person with weathered fair skin", "feature")["traits"]["weathered"])
        for t in ("a thick mustache", "a big moustache"):
            self.assertTrue(request(t, "feature")["covered_lip"])

    def test_units_and_compound_colour(self):
        for phrase in (
            "aged 18 months",
            "aged 18-24 months",
            "aged 6 to 9 months",
            "aged between 5 and 8 weeks",
        ):
            self.assertIsNone(request("A child " + phrase, "feature")["traits"]["age"])
        self.assertEqual(
            request("A dancer with light brown skin", "natural")["traits"]["skin"], "light brown"
        )

    def test_separate_negative_list(self):
        self.assertEqual(
            request("A man with no hat, brown skin, blue or green eyes", "natural")["traits"]["skin"],
            "brown",
        )
        self.assertTrue(
            request("A man with no glasses, a short beard, black or brown hair", "natural")["covered_lip"]
        )

        self.assertEqual(
            request("A man, no hat, wire glasses, no beard or moustache", "natural")["traits"]["glasses"],
            "wire glasses",
        )
        self.assertEqual(
            request("A man, no hat, brown skin, no glasses or beard", "natural")["traits"]["skin"], "brown"
        )

    def test_new_positive_trait(self):
        traits = request("A man with no hair and brown skin", "feature")["traits"]
        self.assertEqual(traits["skin"], "brown")
        self.assertEqual(request("No hair and thick brows", "natural")["traits"]["brows"], "thick")

    def test_explicit_ranges_with_a_following_phrase(self):
        for phrase in (
            "aged 40 to 49 holding a brush",
            "aged forty to forty-nine",
            "aged between forty and forty nine",
        ):
            age = request("A singer " + phrase, "feature")
            self.assertEqual(age["traits"]["age"], [40, 49])
            self.assertTrue(age["approximate_age"])
        self.assertEqual(
            request("A woman aged 42 in a 10-year-old coat", "natural")["traits"]["age"], [42, 42]
        )
        self.assertIsNone(request("A woman in a 10-year-old coat", "natural")["traits"]["age"])

    def test_long_exclusions_and_new_clause(self):
        for end in ("glasses or scarf", "glasses, or scarf"):
            spec = request("A singer with no hat, beard, " + end, "toy")
            self.assertFalse(spec["covered_lip"])
            self.assertIsNone(spec["traits"]["glasses"])
        self.assertTrue(request("A woman with no glasses in a long coat", "toy")["long_garment"])
        self.assertFalse(request("A woman not in a long coat", "toy")["long_garment"])
        self.assertEqual(
            request("A person without a hat who has a beard", "toy")["traits"]["beard"], "beard"
        )


class ProfileTests(unittest.TestCase):
    def setUp(self):
        x, z = np.meshgrid(np.linspace(-1, 1, 81), np.linspace(-1.3, 1, 93))
        y = 0.12 * x**2 - 0.30 * np.exp(-((x / 0.22) ** 2 + ((z + 0.32) / 0.16) ** 2))
        points = np.c_[x.ravel(), y.ravel(), z.ravel()]
        self.skin = np.array([0.78, 0.41, 0.26])
        col = np.tile(self.skin, (len(points), 1))
        self.points = points
        self.colours = col
        self.face = dict(
            eyes=[[-0.5, 0], [0.5, 0]],
            eye_size=[0.33, 0.27],
            chin=-1.3,
            mouth=[0, -0.8],
            mouth_width=0.54,
            half_width=1.1,
        )

    def test_surface_and_units(self):
        for k in (0.09, 0.13, 0.21):
            offset = np.array([0.29, 0.30, 1.3])
            face = {name: np.asarray(v) * k for name, v in self.face.items()}
            for name in ("eyes", "mouth"):
                face[name] += offset[[0, 2]]
            face["chin"] += offset[2]
            result = measure(face, self.points * k + offset, self.colours, self.skin)
            json.dumps(result, allow_nan=False)
            self.assertAlmostEqual(result["spacing"], k)
            self.assertAlmostEqual(result["jaw"]["chin"], -1.3)
            self.assertAlmostEqual(result["mouth"]["width"], 0.54)
            tip = result["nose"]["tip"]
            self.assertAlmostEqual(tip[0], 0, delta=0.035)
            self.assertAlmostEqual(tip[2], -0.32, delta=0.05)
            self.assertGreater(result["nose"]["projection"], 0.2)
            self.assertGreater(result["nose"]["width"], 0.1)
            self.assertGreater(result["jaw"]["exposed_width"], 1)

    def test_rim_whiskers_and_coat_button(self):
        x, y, z = self.points.T
        # A white stripe divides the mask and a separate skin-coloured button sits below the chin.
        self.colours[(z < -0.5) & (z > -0.84)] = 1
        self.colours[(np.abs(x) < 0.3) & (z > -0.22)] = 0.08
        y[z > -0.22] -= 0.6
        extra = np.tile([0, -0.2, -1.74], (300, 1))
        result = measure(
            dict(self.face, toy=True, chin=-0.5),
            np.vstack([self.points, extra]),
            np.vstack([self.colours, np.tile(self.skin, (len(extra), 1))]),
            self.skin,
            mouth_source="covered",
        )
        self.assertEqual(result["mouth"]["source"], "covered")
        self.assertAlmostEqual(result["jaw"]["chin"], -1.3, delta=0.04)
        self.assertAlmostEqual(result["nose"]["tip"][2], -0.32, delta=0.05)

    def test_white_rim_on_pale_face(self):
        self.skin = np.array([240, 196, 170]) / 255
        self.colours[:] = self.skin
        x, y, z = self.points.T
        rim = (np.abs(x) < 0.31) & (z > -0.22)
        self.colours[rim] = 1
        y[rim] -= 0.8
        self.colours[(z < -0.5) & (z > -0.84)] = 1
        result = measure(
            dict(self.face, toy=True), self.points, self.colours, self.skin, mouth_source="covered"
        )
        self.assertAlmostEqual(result["nose"]["tip"][2], -0.32, delta=0.05)
        self.assertAlmostEqual(result["jaw"]["chin"], -1.3, delta=0.04)

    def test_hidden_chin_and_small_lower_patch(self):
        z = self.points[:, 2]
        self.colours[z < -0.90] = 1
        face = dict(self.face, toy=True)
        hidden = measure(face, self.points, self.colours, self.skin)
        self.assertIsNone(hidden["jaw"]["chin"])
        self.assertEqual(hidden["jaw"]["source"], "covered")
        self.colours[z < -1.14] = self.skin
        exposed = measure(face, self.points, self.colours, self.skin)
        self.assertAlmostEqual(exposed["jaw"]["chin"], -1.3, delta=0.03)

    def test_close_set_eyes(self):
        reference = measure(dict(self.face, half_width=1.0), self.points, self.colours, self.skin)
        self.points[:, 0] *= 2.2
        wide = measure(dict(self.face, half_width=2.2), self.points, self.colours, self.skin)
        self.assertAlmostEqual(wide["origin"][1], reference["origin"][1], delta=0.015)
        self.assertAlmostEqual(wide["nose"]["tip"][1], reference["nose"]["tip"][1], delta=0.015)
        self.assertGreater(wide["jaw"]["exposed_width"], 4.0)
        self.assertAlmostEqual(wide["nose"]["projection"], reference["nose"]["projection"], delta=0.035)
        self.assertAlmostEqual(wide["nose"]["width"], 2.2 * reference["nose"]["width"], delta=0.08)
        cropped = measure(self.face, self.points, self.colours, self.skin)
        self.assertIsNone(cropped["jaw"]["exposed_width"])

    def test_toy_chin_below_the_normal_search_area(self):
        face = dict(self.face, toy=True, eyes=[[-0.25, 0], [0.25, 0]])
        result = measure(face, self.points, self.colours, self.skin)
        self.assertAlmostEqual(result["jaw"]["chin"], -2.6, delta=0.055)
        self.assertAlmostEqual(result["nose"]["tip"][2], -0.64, delta=0.08)
        face["eyes"] = [[-0.19, 0], [0.19, 0]]
        clipped = measure(face, self.points, self.colours, self.skin)
        self.assertIsNone(clipped["jaw"]["chin"])

    def test_both_cheeks(self):
        self.colours[self.points[:, 0] < 0] = 0
        with self.assertRaisesRegex(ValueError, "both cheeks"):
            measure(self.face, self.points, self.colours, self.skin)

    def test_bad_evidence(self):
        for config in [
            dict(eyes=[[0, 0], [0, 0]]),
            dict(eye_size=[0, 0.2]),
            dict(mouth_width=float("nan")),
            dict(chin=0.5),
            dict(half_width=0),
        ]:
            with self.assertRaises(ValueError):
                measure(dict(self.face, **config), self.points, self.colours, self.skin)
        for colours in [
            self.colours[:-1],
            self.colours * np.nan,
            self.colours * 255,
            np.ones_like(self.colours),
        ]:
            with self.assertRaises(ValueError):
                measure(self.face, self.points, colours, self.skin)
