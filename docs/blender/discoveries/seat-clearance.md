# Fit the seat beneath a moving character

Check where the feet pass before placing the stool. Fitting the final
seated pose alone can leave a leg passing through the prop on the way
in. If a static chair blocks the approach, change the blocking. A
studio lift can also rise through a stage once the heels clear.

## Measure the surface over the cushion

Use [seat_clearance.py](../../../lib/blender/seat_clearance.py) in a
scene with Z up. Give the cushion a horizontal rectangle in world XY.
For a rounded pad, enclose the pad and the support in the rectangle.
For each pose clip the triangles of the clothed body to that rectangle.
The lowest remaining Z gives an upper limit for the top of the prop.

A single triangle can span the whole cushion with all three corners
outside it. Testing only vertices can miss it. A low percentile can
also discard the first point of contact. The helper uses the evaluated
mesh and includes the boundary of the rectangle.

In Blender Object Mode, with `lib/blender` on the Python path, supply
the mesh objects that need to stay above the cushion. This example
samples a final hold at frames and half frames. The units are metres.

```python
import bpy
from seat_clearance import mesh_lowest_over


def seat_limit(scene, objects, centre, half_size, first, last):
    objects = list(objects)
    if not objects or last < first:
        raise ValueError("Choose the meshes and a nonempty frame interval")
    start = scene.frame_current, scene.frame_subframe
    try:
        heights = []
        for tick in range(2 * first, 2 * last + 1):
            scene.frame_set(tick // 2, subframe=0.5 * (tick % 2))
            graph = bpy.context.evaluated_depsgraph_get()
            samples = [mesh_lowest_over(ob, centre, half_size, graph) for ob in objects]
            level = min((z for z in samples if z is not None), default=None)
            if level is None:
                raise ValueError(f"No surface over the seat at frame {tick / 2}")
            heights.append(level)
        return min(heights) - 0.00025
    finally:
        scene.frame_set(start[0], subframe=start[1])


# Use the active scene and replace the example object and dimensions.
scene = bpy.context.scene
top = seat_limit(scene, [scene.objects["Body"]], (0, 0), (0.22, 0.15), 201, 213)
```

With arrays, call `lowest_over(vertices, triangles, centre, half_size)`.
Use world coordinates and the integer indices of evaluated triangles.
Both helpers return `None` if no face reaches the footprint.

## Check the approach and the hold

- Check the evaluated top of the prop. Its origin might be midway
  through a cushion or at the foot of the pedestal.
- Recheck each frame and half frame through the approach, the rise and
  the hold. Test the actual geometry too, including the bevel, a wide
  foot, any backrest and the final distance to the pad. A rectangle
  can overestimate the area that supports a person.
- A shoe, loose bag or hem can set the minimum. Look at that point in
  the picture. The reading on a long dress can describe the underside
  of the cloth. It cannot locate a hidden pelvis. Change the pose or
  simulate the cloth if the seat must press into the garment.
- Check the dependency graph against the render modifiers. Supply
  separate garments and realised instances explicitly. The test samples
  poses. It cannot rule out a crossing between samples.

On three walks a flat slab crossed the moving mesh in 53, 99 and 58 of
the final 99 samples respectively. The second figure wore a long dress.
We kept the motion and measured the final hold from frame 201 to 213.
We allowed 0.25 mm beneath its lowest sample. A padded lift rose from
2 mm below the floor at frame 183 to that height at 201. For the
fraction of the rise `u` clamped to 0 through 1, use
`u**3 * (10 - 15*u + 6*u**2)` to ease both ends.

After saving and reopening, the actual prop and outer body meshes had
no surface crossings in the 297 samples. The smallest measured vertical
reserve was 0.126 mm during the rise. The final reserves were 0.44,
0.98 and 0.38 mm. Use a margin suited to the scale and motion of your
own scene.

```sh
uv run python -m unittest discover -s tests/python -p test_blender_seat_clearance.py -v
```
