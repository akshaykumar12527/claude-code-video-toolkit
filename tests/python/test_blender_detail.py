"""Test detail framing against Blender's own projection of an oblique camera."""

import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class DetailTest(unittest.TestCase):
    def test_projection_and_restore(self):
        script = """
import bpy
import sys
import unittest
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0, "lib/blender")
from detail import ortho_detail

test = unittest.TestCase()
scene = bpy.context.scene
r = scene.render
cam = scene.camera
data = cam.data
data.type = 'ORTHO'
data.ortho_scale = 6.25
data.shift_x, data.shift_y = .11, -.22
r.resolution_percentage = 100

def frame():
    return (r.resolution_x, r.resolution_y, data.sensor_fit, data.shift_x,
            data.shift_y, data.ortho_scale, cam.matrix_world.copy())

def pixels():
    points = [Vector(xyz) for xyz in [(0, 0, 0), (1, 1, 1), (-2, 1, 0)]]
    for v in points:
        p = world_to_camera_view(scene, cam, v)
        yield p.x * r.resolution_x, (1 - p.y) * r.resolution_y

for data.sensor_fit in ['AUTO', 'HORIZONTAL', 'VERTICAL']:
    for r.resolution_x, r.resolution_y in [(801, 540), (541, 801), (640, 640)]:
        for box in [(170, 123, 241, 97), (-8, 41, 97, 242), (2, -4, 117, 117)]:
            x, y, w, h = box
            before, full = frame(), list(pixels())
            with ortho_detail(scene, box, 3):
                test.assertEqual(frame()[:2], (3*w, 3*h))
                for (u, v), (a, b) in zip(full, pixels()):
                    test.assertAlmostEqual(a, (u-x)*3, delta=.002)
                    test.assertAlmostEqual(b, (v-y)*3, delta=.002)
            test.assertEqual(frame(), before)

before = frame()
with test.assertRaises(RuntimeError):
    with ortho_detail(scene, box):
        raise RuntimeError("interrupted render")
test.assertEqual(frame(), before)
for bad, factor in [((0,0,-1,50), 1), (box, 1.5), (box, True), ((0,0,1,1), 1),
                    ((0,0,1000000,50), 1)]:
    with test.assertRaises(ValueError), ortho_detail(scene, bad, factor):
        test.fail("invalid frame accepted")
    test.assertEqual(frame(), before)
for obj, prop, value in [(r, 'pixel_aspect_y', 2), (r, 'use_border', True),
                         (r, 'resolution_percentage', 50), (data, 'type', 'PERSP'),
                         (scene, 'camera', None)]:
    original = getattr(obj, prop)
    setattr(obj, prop, value)
    with test.assertRaises(ValueError), ortho_detail(scene, box):
        test.fail("unsupported scene accepted")
    setattr(obj, prop, original)
    test.assertEqual(frame(), before)
"""
        result = subprocess.run(
            ["blender", "-b", "--factory-startup", "--disable-autoexec",
             "--python-exit-code", "1", "--python-expr", script],
            cwd=Path(__file__).resolve().parents[2], timeout=60, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
