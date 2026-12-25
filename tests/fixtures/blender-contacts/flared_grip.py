"""Factory Blender scene with two opposing pads and a rigid moving handle."""

import math
import sys
import unittest

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, "lib/blender")
from contacts import grip_samples, relative_drift

case = unittest.TestCase()
scene = bpy.context.scene
bpy.data.objects.remove(bpy.data.objects["Cube"], do_unlink=True)
camera = scene.camera
camera.location = (0, -5, 0)
camera.rotation_euler = (math.pi / 2, 0, 0)
camera.data.type = "ORTHO"
camera.data.ortho_scale = 4
scene.render.resolution_x = scene.render.resolution_y = 512

# Closed, outward facing rings. The shaft flares at 45 degrees above z = 0.5.
rings = [(-1, .5), (.5, .5), (.8, .8), (1, .8)]
n = 64
vertices = []
faces = [list(reversed(range(n)))]
for z, radius in rings:
    start = len(vertices)
    for i in range(n):
        angle = math.tau * i / n
        vertices.append((radius * math.cos(angle), radius * math.sin(angle), z))
        if start:
            a, b = start + i, start + (i + 1) % n
            faces.append((a - n, b - n, b, a))
faces.append(list(range(start, start + n)))
mesh = bpy.data.meshes.new("Flare")
mesh.from_pydata(vertices, [], faces)
handle = bpy.data.objects.new("Handle", mesh)
scene.collection.objects.link(handle)
wrist = bpy.data.objects.new("Wrist", None)
scene.collection.objects.link(wrist)
wrist.parent = handle
wrist.location = (0, .6, -.2)
pads = {}
for name in ("thumb", "index"):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    pads[name] = bpy.context.object
    pads[name].name = name
    pads[name].parent = wrist

# The wrist stays locked as the hand closes. Frame 4 is first contact.
phases = ["approach", "approach", "closure", "closure", "hold", "hold", "release", "release"]
openings = [.45, .25, .10, 0, 0, 0, .15, .35]
tolerance = .005


def pose(radius, fault):
    for frame, opening in enumerate(openings, 1):
        handle.location.z = .05 * frame
        handle.keyframe_insert("location", frame=frame)
        for name, pad in pads.items():
            pad.scale = (radius,) * 3
            x = .5 + radius + opening
            z = .24 if name == "thumb" else -.2
            if name == "thumb":
                if fault == "embedded" and 4 <= frame <= 6:
                    z += .36
                elif fault == "clip" and frame == 5:
                    z += .36
                elif fault == "slide" and frame == 5:
                    z += .08
            pad.location = Vector((x if name == "thumb" else -x, 0, z)) - wrist.location
            pad.keyframe_insert("location", frame=frame)


def check_camera(graph, pad):
    # Orthographic camera looks along +Y. Test both framing and occlusion.
    centre = pad.evaluated_get(graph).matrix_world.translation
    uv = world_to_camera_view(scene, camera, centre)
    case.assertTrue(0 < uv.x < 1 and 0 < uv.y < 1 and uv.z > 0, uv)
    origin = Vector((centre.x, camera.location.y, centre.z))
    hit, _, _, _, obj, _ = scene.ray_cast(graph, origin, Vector((0, 1, 0)))
    case.assertTrue(hit)
    case.assertEqual(obj, pad)


def inspect(radius, fault):
    pose(radius, fault)
    penetrations, slides = [], []
    seen = []
    samples = grip_samples(
        bpy.context, handle, pads, enumerate(phases, 1), contact_start=4, contact_end=6
    )
    for row in samples:
        frame, name = row["frame"], row["finger"]
        seen.append((frame, row["phase"], name))
        graph = bpy.context.evaluated_depsgraph_get()
        matrix = handle.evaluated_get(graph).matrix_world
        current = wrist.evaluated_get(graph).matrix_world.translation
        drift = relative_drift(matrix, current, Vector((0, .6, -.2)))
        case.assertLess(drift, 1e-6, row)
        if row["depth"] > tolerance:
            penetrations.append((name, row["phase"], frame))
        if 4 <= frame <= 6:
            if fault == "embedded":
                # The thumb is already inside at first contact. Every pad
                # vertex stays fixed relative to the moving handle.
                case.assertLess(row["drift"], 1e-6, row)
            # A pad far from the surface cannot pass as a clean grip.
            if row["depth"] <= tolerance:
                case.assertLessEqual(row["gap"], tolerance, row)
                if row["drift"] > tolerance:
                    slides.append((name, row["phase"], frame))
            if fault == "clean":
                check_camera(graph, pads[name])
        else:
            case.assertIsNone(row["drift"], row)
            case.assertGreater(row["gap"], tolerance, row)
        if frame == 5 and name == "thumb":
            print(f"{fault} radius={radius} {row} wrist={drift} tolerance={tolerance}")
            if fault in ("clip", "embedded"):
                # Distance from the centre to the slope x = z in the axial section.
                expected_depth = radius - (radius - .1) / math.sqrt(2)
                case.assertAlmostEqual(row["depth"], expected_depth, delta=tolerance, msg=row)
            if fault == "slide":
                case.assertAlmostEqual(row["drift"], .08, places=5, msg=row)
    case.assertEqual(seen, [
        (frame, phase, name) for frame, phase in enumerate(phases, 1) for name in pads
    ])
    transient = [("thumb", "hold", 5)]
    embedded = [("thumb", "closure", 4), *transient, ("thumb", "hold", 6)]
    case.assertEqual(penetrations, {"clip": transient, "embedded": embedded}.get(fault, []))
    case.assertEqual(slides, transient if fault == "slide" else [])


for size in (.1, .15):
    for variant in ("clip", "embedded", "slide", "clean"):
        inspect(size, variant)
with case.assertRaisesRegex(ValueError, "first contact"):
    next(grip_samples(bpy.context, handle, pads, [(5, "hold")], contact_start=4, contact_end=6))
with case.assertRaisesRegex(ValueError, "ends before"):
    next(grip_samples(bpy.context, handle, pads, [(5, "hold")], contact_start=6, contact_end=4))
print("contact checks passed")
