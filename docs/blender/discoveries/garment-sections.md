# Fit a hem around both legs in a review pose

In the first clothing trials, pulling a fused garment with both legs stretched
the cloth when seated. A separate panel needs one outline around both legs. Fit it to
the evaluated pose. Keep hands and sleeves out of the outline and include
them in the collision check.

## Reproduce the fit

Use the helper in a review script with `lib/blender` on the Python path.
Supply XYZ positions in metres, Z up, front towards negative Y. Index the
same mesh in the rest pose and in the evaluated pose. Use the triangles from
the hips and legs, including the waist. Choose heights inside that region.

```python
import numpy as np
from garment import wrap_sections, panel_triangles

rings = wrap_sections(posed, lower_triangles, np.linspace(top, hem, 97), gap=.005)
vertices = rings.reshape(-1, 3)
skirt = panel_triangles(len(rings))
apron = panel_triangles(len(rings), start=-16, count=32)
```

Each row has 96 points. Column zero faces forward. Connect all columns for
a closed skirt or a subset for an apron or an open coat. Both ends are open.
For seats, slice across the bent lap. Before fitting, subtract
`0.028 * np.logaddexp(0, (front_y - y) / 0.028)` from Z. This lowers the
knees in the slicing frame. Add the same function of each new point's Y
back to its Z afterwards. Use the front of the waist plus 15 mm for
`front_y`. Measure the hem height in the slicing frame.

## What failed and what to check

In the first trial a 6 mm offset around individual cuts missed folds between
cuts. A separating axis test found intersections on all three standing and
all three seated fits. Sleeves also crossed the top of the seated panel on
two people. Keep the top fifth of the distance from waist to hem on the
fitted surface. Start the hanging panel below it. Include vertices between
cuts and the two boundary outlines at both ends of each band. Smooth
outwards only. With a 5 mm offset the revised panel cleared all three
bodies standing, reaching across, sitting, raising both arms and placing
both hands on the head.

The gap is a construction allowance. Sampling directions, connecting rings
and bending the panel can reduce it. Check the final triangles against the
whole evaluated mesh, inspect the side view and check the seat separately.
The helper bridges hollows and can add bulk. It builds one pose at a time.
It does not test collisions, simulate fabric or preserve folds across frames.
