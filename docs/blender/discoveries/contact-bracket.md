# Find the last crossing along a known direction

A flat patch can cut through a curved prop even when every vertex lies
outside it. Moving the patch until its nearest vertex touches the prop
can make the intersection worse.

For a **rigid patch in a still**, pick a direction out of the prop. Find
two positions a short distance apart, one crossing and one clear. Check
that moving along this interval takes the patch through just one transition.
Bisect the interval using [Surface.overlaps](../../../lib/blender/contacts.py)
on the evaluated faces. Keep the clear endpoint and add a small margin.
Use the same world translation for any attached details.

This example places a square over the north pole of a unit sphere. At
height 0.9 all four corners lie outside the sphere but the middle cuts
through it. Run the snippet in a disposable Blender scene with the toolkit
root on the Python path. It adds one sphere and tests coordinates in memory.

```python
import bpy
from mathutils import Vector
from lib.blender.contacts import Surface
from lib.blender.kit import sphere

prop = sphere("Contact example", 1, None, seg=32)
surface = Surface(prop, bpy.context.evaluated_depsgraph_get())
faces = [(0, 1, 2, 3)]


def square(z):
    return [Vector((x, y, z)) for x, y in
            [(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)]]


low, high = 0.9, 1.1
assert surface.measure(square(low))["depth"] == 0
assert surface.overlaps(square(low), faces)
assert not surface.overlaps(square(high), faces)
while high - low > 0.0001:
    mid = (low + high) / 2
    if surface.overlaps(square(mid), faces):
        low = mid
    else:
        high = mid
height = high + 0.001
assert not surface.overlaps(square(height), faces)
assert abs(height - 1.001) < 0.0002
print(height)
```

On Blender 5.3.0 this found the crossing within 0.0001 scene units of the
pole. Here the pole gives an independent clearance check. In a real pose,
recheck the saved mesh after subdivision and inspect the adjacent joints
in the camera. A translation can separate parts that previously met.

This search needs a known local exit. A fully enclosed patch may also
report no surface crossing. Concavities and multiple exits can invalidate
the bracket. The extra translation is along the chosen direction and does
not guarantee the same distance along a surface normal. For deforming hands
[check the motion separately](grasp-contact.md).
