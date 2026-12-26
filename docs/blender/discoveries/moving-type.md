# Move an ornament behind a portrait

A flat title can stay still while a thin wire rolls over and under
itself and catches the light. Place the lettering behind the cast
[along rays from the camera](portrait-frame.md#place-lettering-behind-a-portrait).
Parent the lettering to the camera so the cast can turn and the
camera can move without shifting the type.

For an unparented word already in place, set `word.parent = camera` and
`word.matrix_parent_inverse = camera.matrix_world.inverted()` at the
reference pose. Keep its local transform fixed. Use an unscaled
perspective camera. Hold the lens, shift, format and pixel aspect fixed.

## Make the wire

The following example runs in Blender 5.3 with the toolkit root on the
Python path. Start with a scene that has a camera. The wire makes a full
turn over 48 frames. Check the depth against the faces and backdrop in
your scene. A material that reflects light makes the turn easier to read.

```python
import bpy
import numpy as np
from lib.blender.kit import fcurves
from lib.blender.portrait_frame import wave_shapes, wave_weights

scene = bpy.context.scene
camera = scene.camera
render = scene.render
bpy.context.view_layer.update()
projection = camera.calc_matrix_camera(
    bpy.context.evaluated_depsgraph_get(),
    x=render.resolution_x, y=render.resolution_y,
    scale_x=render.pixel_aspect_x, scale_y=render.pixel_aspect_y,
)
clip = camera.data.clip_start, camera.data.clip_end
u = np.linspace(0.10, 0.40, 80)
t = np.linspace(0, 3 * np.pi, len(u))
zero = np.zeros_like(u)
centre = np.column_stack((u, zero + 0.92, zero + 8.0))
sine = np.column_stack((zero, -0.02 * np.cos(t), 0.15 * np.sin(t)))
cosine = np.column_stack((zero, 0.02 * np.sin(t), 0.15 * np.cos(t)))
base, changes = wave_shapes(centre, sine, cosine, projection, clip=clip)

curve = bpy.data.curves.new("Wire", "CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 0.006
curve.bevel_resolution = 2
curve.use_fill_caps = False
line = curve.splines.new("POLY")
line.points.add(len(base) - 1)
for point, xyz in zip(line.points, base):
    point.co = (*xyz, 1)
wire = bpy.data.objects.new("Wire", curve)
scene.collection.objects.link(wire)
wire.parent = camera  # New object with identity transforms. Positions are camera local.
wire.shape_key_add(name="Basis", from_mix=False)
for i, displacement in enumerate(changes):
    key = wire.shape_key_add(name=f"Roll {i + 1}", from_mix=False)
    key.slider_min, key.slider_max = -2.0, 1.0
    for point, xyz in zip(key.data, base + displacement):
        point.co = xyz
    for frame in range(0, 50):
        key.value = wave_weights(2 * np.pi * (frame - 1) / 48)[i]
        if not key.keyframe_insert("value", frame=frame):
            raise RuntimeError("Could not key the wire")
for fc in fcurves(curve.shape_keys):
    for point in fc.keyframe_points:
        point.interpolation = "LINEAR"
    fc.update()
scene.frame_set(1)
```

Each row gives two frame coordinates from the bottom left, followed
by depth along the forward axis. At phase `q` the target is
`centre + sine * sin(q) + cosine * cos(q)`. The helper checks the full
depth excursion at each point against the clipping planes. Check the
bevel separately.

Why four keys? Both the direction of a camera ray and the distance
along the viewing axis change as the wire turns. Multiplying them
produces a second frequency. The four weights are `sin(q)`, `cos(q) - 1`,
`sin(2q)` and `cos(2q) - 1`. Allow negative weights all the way to
minus two. Omitting the second pair of keys shifted the centre line
by up to 0.056 pixels at 1080 by 1620 in the six wires below.
Key the neighbours at 0 and 49. Encode only frames 1 to 48.

## Check the shape in motion

In Blender 5.3, the spline on the evaluated object still gave the
original control points while the keyed wire moved. Read the mesh
instead. In this example each group of eight vertices surrounds
one point. Verify the count, order and centres at the rest pose
before using this shortcut.

```python
def wire_centres():
    graph = bpy.context.evaluated_depsgraph_get()
    current = wire.evaluated_get(graph)
    mesh = current.to_mesh()
    try:
        if len(mesh.vertices) != len(base) * 8:
            raise ValueError("Check the curve and bevel settings")
        return np.array([v.co[:] for v in mesh.vertices]).reshape(-1, 8, 3).mean(axis=1)
    finally:
        current.to_mesh_clear()

for frame in (1, 13, 24, 37, 49):
    scene.frame_set(frame)
    q = 2 * np.pi * (frame - 1) / 48
    target = centre + sine * np.sin(q) + cosine * np.cos(q)
    xyz = wire_centres()
    if frame == 1:
        np.testing.assert_allclose(xyz, base, atol=1e-5, rtol=0)
    uv = 0.5 + 0.5 * (xyz @ np.asarray(projection)[:2, :3].T) / -xyz[:, 2:]
    np.testing.assert_allclose(uv, target[:, :2], atol=1e-5, rtol=0)
    np.testing.assert_allclose(-xyz[:, 2], target[:, 2], atol=1e-5, rtol=0)
scene.frame_set(1)
```

This grouping is specific to one open polygonal spline with a round
bevel and no caps or modifiers. It assumes identity transforms relative
to the camera. For a curve placed in world space, transform the mesh
centres into camera space first. At a half frame between linear keys,
compare against the mean of the neighbouring 3D positions before the
perspective divide.

A test with six wires on a moving camera covered 289 poses, including
half frames. The original points missed their targets by up to 22.63
pixels at 1080 by 1620. All 242,760 ring centres came within 0.001
pixel. The bounds of four words held to the same tolerance. Check how
the hair reads too. Turning three people towards the lens hid
a bun and a ponytail. In a blind AI comparison, smaller turns
won on two heads and tied on the third. Compare the direction of the
eyes separately. A strong silhouette can leave just a sliver of pupil.
