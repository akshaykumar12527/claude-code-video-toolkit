# Adding many small spheres to a scene

If the wait comes before the first render, time the build separately. For
repeated independent spheres, try [the toolkit helper](../../../lib/blender/kit.py)
instead of calling a mesh operator inside the loop.

```python
from lib.blender.kit import sphere

drop = sphere("drop", 1, None, loc=(0, 3, 0), seg=8)
```

The helper builds a BMesh and links the object directly. Use its return value.
Code that relies on the operator selecting the new object, making it active
or generating a UV map needs separate handling. The helper smooths the faces.
Inspect the result when shading matters.

Run [the test](spheres.py) from the repository root in a fresh process. It
resets its in-memory scene before each trial. Do not load a project with it.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P docs/blender/benchmarks/spheres.py
```

On an Apple M4 with Blender 5.3.0, adding 120 spheres to 400 existing ones
took 1.9170 and 2.1805 seconds with the operator and 0.1710 and 0.1419 seconds
with the helper. The order was operator, helper, helper, operator. Both paths
used eight segments and four rings. Each trial ended with 520 objects and
13,520 vertices. The clock includes the final view layer update and excludes
startup, the initial 400 objects, verification and rendering.

Two trials per path show the size of the difference on this machine. Counts
alone cannot verify appearance or measure the cost of individual operator
side effects. Repeat with representative scene sizes before changing a build.
