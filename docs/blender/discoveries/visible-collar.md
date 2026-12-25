# Find a patch of skin through a collar

A coat can intersect the body under a fold without showing any skin on
screen. To check a particular shot, pick a narrow area where the front
edge of the collar should cover the neck all the way down. Scan a few
columns from top to bottom. Once a ray hits the front of the garment,
a run of skin immediately below it deserves a look.

The back of the collar can appear above the neck. Counting that as the
front edge gives a false alarm. In a simple orthographic shot you can
separate the two with a depth limit. When the costume has separate
pieces you can give just the front panel its own label.

## Reproduce the check

Run this in a Blender text block. It builds a temporary tree of opaque
panels in memory. The camera looks along positive Y with Z up. The
back collar sits above the neck. A patch of skin comes through the front
on the right. A fold can cover it again.

```python
from mathutils.bvhtree import BVHTree
from itertools import groupby

def scan(patch_y, fold=False, front_limit=0.5):
    vertices, faces, labels = [], [], []

    def panel(label, y, low, high, left=-2, right=2):
        i = len(vertices)
        vertices.extend([(left, y, low), (right, y, low),
                         (right, y, high), (left, y, high)])
        faces.append((i, i+1, i+2, i+3))
        labels.append(label)

    panel("cloth", 1, 3, 5)
    panel("skin", 0, -4, 3)
    panel("cloth", -1, -4, 1)
    panel("skin", patch_y, -2, -1, 0, 1)
    if fold:
        panel("cloth", -3, -3, 0, 0, 1)
    tree = BVHTree.FromPolygons(vertices, faces)

    def first(x, z):
        p, _, index, _ = tree.ray_cast((x, -10, z), (0, 1, 0))
        if p is None or p.y > front_limit:
            return "other"
        return labels[index]

    flags = []
    for x in (-0.5, 0.5):
        column = (first(x, 4.75 - i * 0.5) for i in range(18))
        previous = None
        for label, samples in groupby(column):
            count = sum(1 for _ in samples)
            if previous == "cloth" and label == "skin" and count >= 2:
                flags.append(x)
            previous = label
    return flags

assert scan(0.25) == []                       # under the garment
assert scan(-2) == [0.5]                      # two exposed samples
assert scan(-2, fold=True) == []              # covered by the fold
assert scan(0.25, front_limit=2) == [-0.5, 0.5]  # back collar counted
```

For a scene, collect evaluated mesh vertices in world space. Add the
current vertex count to each new object's polygon indices. Keep one
label per polygon in that same order. Include all opaque occluders in
the shot, including hair. Cast from the camera through pixel centres.
Use distance along the viewing direction for the depth limit if the
camera turns. A perspective camera needs a separate direction per pixel.

Pick the threshold in screen pixels and inspect the flagged areas in
the render. A thin leak can fall between samples. A V neck, an open
lapel or a deliberate cutout can break the assumed order. Transparent
materials, displacement at render time and objects omitted from the tree
can change what the viewer sees. Repeat after changing pose or camera.

This check cannot establish clearance. Check evaluated geometry separately
when physical contact matters. See [grasp contact](grasp-contact.md).
