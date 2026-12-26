# Paint one lid shadow across two meshes

A pale strip across the top of an eye can survive a much darker iris.
Look at the white and the iris together in a close shot. If the boundary
between them cuts through the shade, take the height of the upper lash
at each vertex of both meshes. Paint a single falloff below that line.

Use this for a held expression. It gives the painter control over the
width and value of the shade in a second lighting setup. It adds to any
real shadows from the lid. Keep a separate catchlight clear of the wash.

## A small test

Run this in a fresh Blender text block. It builds two strips
with different local origins. X runs across the eye and Z points up in
head space. Each strip is a direct child of the head with an identity
parent inverse. The upper lash is a list of points in head space, ordered
from left to right with strictly increasing X. The ends cover both strips.

```python
import bpy
from bisect import bisect_right

def shade(x, z, arc, width):
    xs = [p[0] for p in arc]
    if width <= 0 or len(xs) < 2 or any(a >= b for a, b in zip(xs, xs[1:])):
        raise ValueError("use a positive width and an increasing lash line")
    if not xs[0] <= x <= xs[-1]:
        raise ValueError("extend the lash line to cover the mesh")
    i = min(len(xs) - 2, bisect_right(xs, x) - 1)
    (a, low), (b, high) = arc[i:i+2]
    height = low + (high - low) * (x - a) / (b - a)
    t = min(1, max(0, (height - z) / width))
    return 0.25 + 0.75 * t * t * (3 - 2 * t)

arc = [(-1, 0.5), (0, 1), (1, 0.5)]
head = bpy.data.objects.new("Head", None)
bpy.context.collection.objects.link(head)
strips = []
for name, offset in [("White", -1), ("Iris", 0)]:
    mesh = bpy.data.meshes.new(name)
    points = [(i / 8, 0, j / 8) for j in range(9) for i in range(9)]
    faces = [(i, i+1, i+10, i+9) for i in range(72) if i % 9 != 8]
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = head
    obj.location.x = offset
    strips.append(obj)

bpy.context.view_layer.update()
for obj in strips:
    mesh = obj.data
    wash = mesh.color_attributes.new(name="Shade", type="FLOAT_COLOR", domain="POINT")
    to_head = head.matrix_world.inverted() @ obj.matrix_world
    for v, sample in zip(mesh.vertices, wash.data):
        x, _, z = to_head @ v.co
        value = shade(x, z, arc, 0.5)
        sample.color = (value, value, value, 1)

def column(obj, i):
    data = obj.data.color_attributes["Shade"].data
    return [data[j * 9 + i].color[0] for j in range(9)]

assert column(strips[0], 8) == column(strips[1], 0)
assert column(strips[1], 0)[4::2] == [1, 0.625, 0.25]
```

Using each vertex's local X directly moves the left strip's last column
to the end of the arc. At Z = 0.5 its value falls from 1 to 0.25. The
first assertion catches that seam.

In each material use a Color Attribute node set to Shade. Multiply its
colour into the base colour at full strength. If the iris has its own
emission, multiply the same value into its emission colour too. Otherwise
that light can fill the very shadow you just painted. Inspect both sides
under the strongest light in the shot.

## Limits

The stored values travel with the vertices. Recompute them for a new
gaze or blink if the lid and eye move separately. A sparse mesh can lose
the falloff between samples. Check the evaluated surface after subdivision.
If the lash doubles back in X, use a different local frame or split it
into patches. Sorting a folded line changes its shape.

See also [a small painted mark on a changing surface](painted-mark.md).

## If a white edge survives a full blink

Check coverage before changing the colour ramp. Some fitted heads have a white eye painted into the face and a separate animated surface above it. At a three-quarter angle the face can show through the closed lid. Darkening the iris leaves the exposed paint unchanged.

1. Hold the head and camera still. Render an open eye, a half blink and a closed eye. Check the outside corner in a close shot.
2. On a duplicate, hide the moving eye surface to locate the underlying paint. Restore the surface and try a small positive displacement along its normals. Keep the shader and lighting fixed for the comparison.
3. If that clears the edge, inspect the side view, both eyes, the opening pose and the moving transition. Reduce the offset to the smallest amount that covers the paint. Check that the lid still meets the face and the iris follows the gaze.

In a local Blender 5.3.0 test the outer corner showed a white crescent at full closure. A Displace modifier on the eye overlay with normal direction, midlevel 0 and strength 0.0025 in local units cleared the crescent in the same view. The value depends on object scale and surface normals. For a permanent fit check the underlying paint mask and surface spacing through all intended head turns. The offset only established coverage in the sampled views.
