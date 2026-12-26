# Change clothes on a fitted character in a still

Use this for a costume comparison before filming. A generated character often
has one continuous mesh for the shirt, skin and trousers. Its original pockets,
sleeve shape and folds will remain. To change the silhouette at the hem, add
a [separate panel](garment-sections.md). The bag is a separate mesh too.

## Make the comparison

Use Blender 5.3 with `lib/blender` on the Python path. Start with a fitted
character in a review scene, a camera and lights. Load the same joint data
used to fit the body. The mesh must have the same topology in both poses,
with a Principled BSDF in each material. The rest mesh is in metres, upright
with arms extended sideways. X is zero at the centre, Z points up and the
front faces negative Y. Both wrist distances in the fit are positive.

```python
import bpy
import json
from pathlib import Path
from wardrobe import LOOKS, wear

fit = json.loads(Path("fit.json").read_text())
scene = bpy.context.scene
for name, items in LOOKS.items():
    with wear(person.body, fit, items, seated=False) as intersections:
        if any(intersections.values()):
            raise ValueError((name, intersections))
        scene.render.filepath = str(Path(name + ".png").resolve())
        bpy.ops.render.render(write_still=True)
```

Here `person` is the posed ClayPerson. Set the frame before the change.
Use `seated=True` when the knees are bent forward in a chair. Stay on that
frame until the block ends. The temporary meshes are static.

| Preset | Visible pieces |
|---|---|
| everyday | T-shirt over pale sleeves, trousers and shoes |
| linen | Shirt, trousers and shoes |
| knit | Jumper, skirt, tights and shoes |
| travel | Shirt, jacket, trousers, shoes and a bag on the back |
| rain | Jumper, long coat, trousers and shoes |
| evening | Dress, tights and shoes |
| kitchen | T-shirt, trousers, apron and shoes |

## How to change the pattern

A cut is a signed distance field on the original vertices. A positive value
means the garment covers that point. Interpolate the distances on the triangle
before comparing them to zero in the shader. This keeps a cuff smooth where
it cuts across a triangle. Combine regions with the minimum for an intersection
and the maximum for a union. Later layers cover earlier layers. Leave a gap
in a jacket to show the shirt. The fitted layers share one surface, so there
are no overlapping skins at the elbow.

Work on a copy of the evaluated mesh and copy every material before editing it.
Keep the source hidden only for the render. Compare the rest and posed vertex
coordinates and the material assignments before and after each change.
For the back of a bag, take the furthest point of every triangle whose bounds
touch the footprint. A test of vertices inside the footprint can miss a long
triangle crossing the edge.

## Limits of the checks

The overlap counts compare triangles between separate pieces, including the
body. They do not measure distance, test containment, find self intersections
or check the chair. Inspect the front, back and seated side. A bag can float
above a hollow even when no triangles cross. Check the original neckline and
pockets. A different body shape may need a different cut. There is no cloth
simulation or check between frames. The standard cast and renderer keep
their existing behaviour.

## Two faults the numbers missed

In a Blender 5.3 trial, seven presets on three fitted adults gave 105 changes
across five poses. All 150 pictures rendered. The original mesh hashes matched
and there were no reported triangle intersections, yet the rear views showed
straps with no bag. Assigning the body transform had put every box back at
the origin. Bake the centre of each box into its vertices before setting the
shared transform. A test must also check where the bag ended up.

The tips of a dark bob picked up the shirt colour. Keep vertices with over
half their weight on the neck. Also protect dark vertices near the shoulders.
The second rule can spare a dark collar or miss light hair. A red collar
kept its original colour on a blue shirt. Use the coloured cloth samples
from the fit to exclude a matching collar from the protected area. It uses the
active UV map and the fitted texture. Check the hair from the back too.

For a remote batch, prepare and hash just the inputs before starting the
lease. A Secure Cloud RTX 4090 took about 90 seconds to become ready and
another 274 seconds for this batch at 448 by 720 pixels and ten samples.
The first run included all three rear views. Retrieve the pictures and the
per-pose records and check the returned files, even when the renderer exits
successfully. One timing is a planning example only.

Check the visible layers below the hem. The first patterns for skirts and
dresses inherited the trouser turn-ups. Use plain dark tights below either
hem and reserve the turn-ups for trousers. The source leg shape remains.

Measure the shoe sole and welt from the lowest vertex of the rest mesh.
A fixed zero height can paint the whole lower leg if the origin is at the
pelvis. Follow the median sideways displacement of the back when placing
the case, flap and clasp. The bag stays upright. Check the fit separately
for a twist or a lean.
