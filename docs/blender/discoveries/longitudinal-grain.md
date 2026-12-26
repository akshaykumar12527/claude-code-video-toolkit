# Why does the grain break up along a tapered lock?

On a twisted sweep with uneven rings, a noise texture made short patches
where the brush marks should have followed the curve. The coordinates used
the actual distance of each vertex from its ring centre. Even at a fixed
angle, the texture moved sideways every time the radius changed.

Give the texture a cylinder of its own. Pick one radius per lock. Use the
same angle for corresponding vertices from one ring to the next. Advance
slowly along the path by accumulated distance between ring centres. The
circular coordinates also keep the last and first columns close across
the seam. The mesh can still flare, twist and taper.

## Try it in Blender

Run this in the text editor. It writes a point attribute on a temporary
mesh and removes the mesh after the checks. Rings must have the same number
of vertices in the same angular order, with no duplicate seam vertex.
Supply the centres used to generate them in mesh local space.

```python
import bpy
from math import cos, sin, tau
from mathutils import Vector


def grain(mesh, centres, sides, radius, advance):
    if sides < 3 or len(centres) < 2 or radius <= 0 or advance <= 0:
        raise ValueError("Check the path and texture scale")
    if len(mesh.vertices) != len(centres) * sides:
        raise ValueError("Expected complete rings without extra vertices")
    field = mesh.attributes.new("Along", "FLOAT_VECTOR", "POINT")
    distance = 0.0
    for i, centre in enumerate(centres):
        if i:
            distance += (centre - centres[i - 1]).length
        for j in range(sides):
            a = tau * j / sides
            field.data[i * sides + j].vector = (
                radius * cos(a), radius * sin(a), advance * distance
            )
    return field


centres = [Vector(p) for p in [(0, 0, 0), (0, 0, 3), (3, 0, 7)]]
mesh = bpy.data.meshes.new("Taper")
try:
    points = [
        c + Vector((r * cos(tau * j / 8), r * sin(tau * j / 8), 0))
        for c, r in zip(centres, (2, 1, 0.25))
        for j in range(8)
    ]
    faces = [
        (i + j, i + k, i + k + 8, i + j + 8)
        for i in (0, 8) for j in range(8) for k in [(j + 1) % 8]
    ]
    mesh.from_pydata(points, [], faces)
    field = grain(mesh, centres, 8, 1.5, 0.1)
    p = [v.vector.copy() for v in field.data]
    assert (p[16] - Vector((1.5, 0, 0.8))).length < 1e-5
    assert abs((p[7] - p[0]).length - (p[1] - p[0]).length) < 1e-5
    assert all((p[j].xy - p[j + 16].xy).length < 1e-5 for j in range(8))
finally:
    bpy.data.meshes.remove(mesh)
```

On your own mesh, keep the attribute and use its returned name. In the
Shader Editor, set an Attribute node to Geometry, enter that name and
connect Vector to the Vector input of a 3D Noise Texture. Start with the
noise factor as plain emission. Check [the slots the faces use](used-paint-slots.md)
before reintroducing colour ramps, bump or a second noise source.

Lower the advance for longer marks. Increase the texture radius for more
marks around the ring. At an extreme taper, fixed detail can crowd the tip.
Inspect it at delivery size. Strong contrast and very slow advance can
produce hard stripes. A small mix of finer object-space noise helped break
them up. A flat rim with repeated centres shares coordinates across its
width. Give it separate coordinates when that surface needs detail.

Tested in Blender 5.3.0 on macOS. This assumes a known open sweep. It
does not recover ring order from an arbitrary mesh.
