"""Check the wardrobe recipes in bind space without a graphics device."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from garment import panel_triangles
from wardrobe import LOOKS, cuts, hanging


class WardrobeTests(unittest.TestCase):
    def setUp(self):
        self.joints = dict(
            pelvis=(0, 0, 0.9),
            neckb=(0, 0, 1.4),
            sh=(0.2, 0, 1.35),
            wr=(0.7, 0, 1.35),
            an=(0.12, 0, 0.1),
            kn=(0.12, 0, 0.5),
        )
        self.fit = dict(joints=self.joints, joints_right=dict(wr=(0.6, 0, 1.35)))

    def test_outfit_coverage_and_original_face_and_hands(self):
        self.assertEqual(
            set().union(*LOOKS.values()),
            {
                "T-shirt",
                "shirt",
                "jumper",
                "jacket",
                "long coat",
                "trousers",
                "skirt",
                "dress",
                "shoes",
                "apron",
                "bag",
            },
        )
        rest = np.array(
            [[0, -0.14, 1.54], [0.71, 0, 1.35], [-0.61, 0, 1.35], [0, -0.14, 1.2], [0.1, -0.13, 0.04]]
        )
        before = rest.copy()
        for name, items in LOOKS.items():
            layers = list(cuts(rest, self.fit, items))
            fields = {label: d for label, d, _ in layers}
            self.assertEqual(len(fields), len(layers), name)
            covered = np.maximum.reduce(list(fields.values())) > 0
            self.assertEqual(covered.tolist(), [False, False, False, True, True], name)
            np.testing.assert_array_equal(rest, before)

    def test_open_jacket_and_shirt(self):
        samples = np.array([[0, -0.11, 1.2], [0.16, -0.11, 1.2]])
        fields = {name: d > 0 for name, d, _ in cuts(samples, self.fit, LOOKS["travel"])}
        self.assertEqual(fields["linen"].tolist(), [True, True])
        self.assertEqual(fields["outer"].tolist(), [False, True])

    def test_bad_rest_pose(self):
        self.joints["wr"] = self.joints["sh"]
        with self.assertRaises(ValueError):
            list(cuts(np.ones((3, 3)), self.fit, LOOKS["everyday"]))

    def test_hem_slices_and_seated_inverse(self):
        levels = np.linspace(1.2, 0.2, 101)
        p = np.array(
            [
                (x, y, z)
                for z in levels
                for x, y in [(0.18, -0.12), (0.18, 0.12), (-0.18, 0.12), (-0.18, -0.12)]
            ]
        )
        f = panel_triangles(len(levels), 4)
        flat = hanging(p, p, f, self.joints, False)
        sitting = hanging(p, p, f, self.joints, True)
        self.assertEqual(flat.shape, (97, 96, 3))
        self.assertAlmostEqual(flat[-1, 0, 2], 0.4, places=2)
        self.assertGreater(sitting[-1, 0, 2], sitting[-1, 48, 2])
        self.assertTrue(np.all(np.diff(flat[:, :, 2], axis=0) < 0))

    def test_hair_below_the_neck_keeps_its_colour(self):
        from wardrobe import protect_head

        points = np.array([[0.15, 0.12, 1.36], [0.04, -0.04, 1.39], [0.15, 0.12, 1.32]])
        colour = np.array([[0.12, 0.13, 0.11], [0.6, 0.3, 0.2], [0.4, 0.4, 0.4]])
        protected = protect_head(points, self.joints, np.array([0.0, 0.9, 0.0]), colour)
        self.assertEqual(protected.tolist(), [True, True, False])
        for items in LOOKS.values():
            fields = list(cuts(points, self.fit, items, protected))
            self.assertTrue(all((d[:2] <= 0).all() for _, d, _ in fields))

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_bag_location_and_cleanup_after_failed_render(self):
        script = """
import bpy
import sys
sys.path.insert(0, "lib/blender")
import kit
from wardrobe import wear

body = kit.box("torso", (.28, .24, .6), kit.mat("base", "#FF8000"), loc=(3, 0, 0))
for vertex in body.data.vertices:
    vertex.co.z += 1.0
body.data.uv_layers.new()
body.shape_key_add(name="Basis")
shift = body.shape_key_add(name="Shift")
for point in shift.data:
    point.co.x += .1
shift.value = 1.0
body.vertex_groups.new(name="neck")
bpy.context.view_layer.update()
counts = len(bpy.data.objects), len(bpy.data.materials), len(bpy.data.meshes)
fit = {"joints": dict(pelvis=(0, 0, 1.005), neckb=(0, 0, 1.505), sh=(.2, 0, 1.4),
                      wr=(.7, 0, 1.4), an=(.1, 0, .1))}
class Stop(Exception):
    pass
try:
    with wear(body, fit, "bag") as checks:
        assert body.hide_render and not any(checks.values()), checks
        bag = bpy.data.objects["bag"]
        points = [bag.matrix_world @ v.co for v in bag.data.vertices]
        assert min(p.y for p in points) > .12
        assert min(p.z for p in points) > 1
        assert abs((min(p.x for p in points) + max(p.x for p in points)) / 2 - 3.1) < 1e-5
        raise Stop
except Stop:
    pass
assert not body.hide_render
assert counts == (len(bpy.data.objects), len(bpy.data.materials), len(bpy.data.meshes))
print("BAG_OK")
"""
        result = subprocess.run(
            [
                "blender",
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                script,
            ],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BAG_OK", result.stdout)

    def test_only_trousers_have_turnups(self):
        points = np.array([[0.1, 0, 0.13]])
        for name, items in LOOKS.items():
            visible = {label for label, field, _ in cuts(points, self.fit, items) if field[0] > 0}
            if name in {"evening", "knit"}:
                self.assertEqual(visible, {"tights"})
            else:
                self.assertEqual(visible, {"trousers", "turnup"})

    def test_matching_collar_under_hair(self):
        from wardrobe import protect_head

        points = np.array([[0.11, 0, 1.42], [0.08, 0, 1.42], [0.12, 0, 1.55]])
        colours = np.array([[0.6, 0.05, 0.09], [0.10, 0.09, 0.11], [0.6, 0.05, 0.09]])
        kept = protect_head(points, self.joints, np.ones(3), colours, [[0.56, 0.04, 0.08]])
        self.assertEqual(kept.tolist(), [False, True, True])

    def test_shoe_layers_follow_floor(self):
        for floor in (-0.90, 0.0, 0.13):
            joints = {k: (x, y, z + floor) for k, (x, y, z) in self.joints.items()}
            rest = np.array([[0.1, 0, z + floor] for z in (0.0, 0.03, 0.06, 0.2)])
            layers = cuts(rest, {"joints": joints}, ["shoes"], floor=rest[:, 2].min())
            fields = {k: (d > 0).tolist() for k, d, _ in layers}
            self.assertEqual(fields["sole"], [True, False, False, False])
            self.assertEqual(fields["welt"], [True, True, False, False])
            self.assertEqual(fields["shoe"], [True, True, True, False])
