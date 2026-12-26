# Check containment after a drop

A prop can pass completely through a wall between samples. Once it is outside, the surfaces may be clear again. A contact check alone can then pass on the last frame.

For a rectangular interior, measure each prop part against the six inner planes after the prop settles. Use the evaluated transform at each frame so a moving or tilted container carries its measurement space with it.

In Blender, with `lib/blender` on the Python path, pass the container object and an explicit list of prop parts. The bounds below describe an example interior centred on the container origin.

```python
from contacts import box_clearance

for frame in settled_frames:
    scene.frame_set(frame)
    margins = box_clearance(parts, container, (-1, -1, -1), (1, 1, 1), depsgraph)
    for axis, (low, high) in margins.items():
        if min(low, high) < -1e-5:
            print(frame, axis, low, high)
```

Each pair gives clearance to the lower and upper plane in container-local units. Zero means contact. Negative values identify protrusions. Choose a tolerance suitable for the scale of the scene. Update the bounds if the interior changes shape.

Use a dependency graph that matches the geometry you want to measure. Viewport modifiers can differ from render modifiers. Supply instances explicitly as realised geometry.

The factory Blender regression moves a cube relative to a translating, rotated, nonuniformly scaled parent. The upper X margin changes from 1 to −1.25 when the cube moves fully outside. Including a bevelled curve reduces the lower Y margin from 0.5 to 0.375.

During entry, check against the actual rim and walls separately. A box cannot describe a tapered cavity, holes, dividers or the swept motion between samples. Test each hand and sleeve through withdrawal as well.

```sh
uv run python -m unittest discover -s tests/python -p test_blender_contacts.py -v
```
