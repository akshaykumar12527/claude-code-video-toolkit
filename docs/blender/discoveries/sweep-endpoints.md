# Why did a tube disappear at a change of radius?

In Blender 5.3.0 on macOS, two rings at the start of a swept mesh shared a
centre but had different radii. They formed the flat rim of a cuff. Taking a
forward difference between those centres gave a zero tangent. In mathutils,
normalising it still gave a zero vector. Both transverse axes vanished and
every vertex on the first ring landed at its centre. Carrying that zero axis
forward collapsed the rest of the sweep too.

Keep both rings. For an open path, look past coincident samples when estimating
the tangent. At a flat rim the two rings then use the same local frame. Check
the cross product too. Even a valid tangent can be parallel to the reference
axis. The following small example uses local coordinates and a distance
tolerance in scene units. It raises on a reversal where there is no unique
centred direction. Split the path there and choose the join explicitly.

Run the example in Blender's text editor. It creates no scene objects.

```python
from mathutils import Vector


def ring_axes(points, eps=1e-6):
    """Yield two unit radius directions per centre on a short open path."""
    previous = Vector((0, 0, 1))
    for i, centre in enumerate(points):
        before = next((points[j] for j in range(i - 1, -1, -1)
                       if (points[j] - centre).length > eps), centre)
        after = next((points[j] for j in range(i + 1, len(points))
                      if (points[j] - centre).length > eps), centre)
        chord = after - before
        if chord.length <= eps:
            raise ValueError(f"Ambiguous direction at sample {i}")
        tangent = chord.normalized()
        across = tangent.cross(previous)
        if across.length < 1e-5:
            across = tangent.orthogonal()
        across.normalize()
        previous = across.cross(tangent).normalized()
        yield across, previous


centres = [Vector((0, 0, z)) for z in (0, 0, 1, 2, 2)]
radii = (0.25, 0.5, 0.5, 0.5, 0.25)
broken = (centres[1] - centres[0]).normalized()
assert broken.length == 0
frames = list(ring_axes(centres))
assert len(frames) == len(radii)
for (u, v), radius in zip(frames, radii):
    assert abs((radius * u).length - radius) < 1e-6
    assert abs((radius * v).length - radius) < 1e-6
    assert abs(u.dot(v)) < 1e-6
for a, b in ((0, 1), (3, 4)):
    assert all((u - v).length < 1e-6 for u, v in zip(frames[a], frames[b]))
print("Five rings retained their radii, including both flat rims.")
```

This checks local frame collapse. It does not prevent twist across sharp turns,
close a loop or detect intersections between neighbouring rings. Check the
mesh before subdivision and inspect the silhouette again after smoothing.

## When the radius comes from NumPy

A ring can fail before the mesh exists. On Blender 5.3.0 for macOS,
`np.interp` returned a NumPy scalar. Putting it on the left in
`radius * axis` produced an array. Adding that array to a mathutils centre
raised `AttributeError: Vector addition: (Vector + numpy.ndarray) invalid type for this operation`.
A single NumPy float32 radius had the same effect.

Convert the interpolated radius to a Python float before constructing the
offset. This example runs in Blender's text editor without changing the scene.

```python
import numpy as np
from mathutils import Vector

centre = Vector((1, 2, 3))
axis = Vector((1, 0, 0))
radius = np.interp(0.5, [0, 1], [1, 2])
for value in (radius, np.float32(radius)):
    point = centre + float(value) * axis
    assert isinstance(point, Vector)
    assert (point - Vector((2.5, 2, 3))).length < 1e-6
```
