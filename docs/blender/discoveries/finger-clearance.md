# Check the fingers at the lowest point of a grip

A wrist can reach its target while the fingers clip the work surface. A
second obstacle near the tool can catch the middle of a finger even when
the sampled vertices clear it.

Use an explicit horizontal plane for the worktop and a ball around the
obstacle. Measure both at the approach, the deepest stroke and release.
The following example assumes a horizontal worktop at world height zero
and an obstacle of fixed world radius 0.05. Supply the individual finger
meshes, the obstacle centre object and the frame numbers.

```python
import bpy
from lib.blender.contacts import Surface, geometry

for frame in frames:
    bpy.context.scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    centre = obstacle.evaluated_get(graph).matrix_world.translation
    for finger in fingers:
        points, _ = geometry(finger, graph)
        plane_gap = min(p.z for p in points)
        ball_gap = Surface(finger, graph).sphere_clearance(centre, 0.05)
        if min(plane_gap, ball_gap) < -1e-5:
            print(frame, finger.name, plane_gap, ball_gap)
```

A negative ball gap means a face enters the ball. A positive gap means the
surface stays clear, even if the ball sits entirely inside a solid. Check
containment separately when that matters. Rebuild the surface after each
pose change. A larger ball gives a conservative test for an irregular
obstacle outside the grip. Check the actual meshes before moving the hand.

The [factory test](../../../tests/python/test_blender_contacts.py) places
a ball of radius 0.5 a quarter unit above the centre of a cube face. Each
corner is clear but the face enters the ball by 0.25 units. Moving the cube
down one unit restores 0.75 units of clearance.
