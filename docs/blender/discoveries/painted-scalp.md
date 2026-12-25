# Replace hair fused to a painted head

This is an opt-in experiment for a fitted character. The standard character commands leave
the model's hair alone. Start from a copy and keep the original fit.

## Where it works

The head, hair and torso must form one connected, closed triangle mesh with consistent winding.
The eyes face down the negative Y axis. The brow landmarks, the bridge of the nose, skin in front
of both ears and the top of the hair must be easy to locate. The hair should be one colour that
stands apart from the skin and collar. Check the original weights before doing any work.
The helper expects neck weights between zero and one and the fitted face marks in mesh space.

Do not use it to remove a hat, a scarf, braids woven through a coat or hair that covers an eye.
It estimates the skull behind the hair. It cannot recover an unseen face or the shape of an ear
embedded in the hair. It also clears the original brows. Plan to put new brows on the surface.

## Inspect a fit before changing the mesh

Pass arrays to [hair_fit.py](../../../lib/blender/hair_fit.py) with the toolkit's Blender
library on the Python path. The vertices are rest positions in metres. Colours are sRGB triples
between zero and one, one per vertex. A triangle holds three vertex indices.

```python
from hair_fit import Head, reshape

head = Head(marks)
result = reshape(head, head.local(vertices), colours, neck_weights, triangles)
proposed = head.rest(result.vertices)
print(result.patch.sum(), result.skin, result.hair)
```

The function leaves its inputs untouched. The patch is a Boolean array over vertices. The
proposed positions include a narrow transition outside it. Check the patch on the whole
character, especially behind each ear and where a tail touches clothing. Check for folds on the
back and top before adding locks. Looking out from the skull centre is useful there. It also
flags natural overhangs inside an ear. Inspect those separately.

When applying a fit, move every shape key by the same rest offset as the mesh. Rebuild any
brow controls for the new surface. Give the patch full weight on the neck and remove its other
bone weights. Keep non-bone masks. Mix the body colour towards `result.tint` by `result.opacity`
at each vertex. Convert the tint from sRGB to linear colour first. Keep the texture underneath.
The result includes a skull estimate in eye spacings. Its angles start at the front and increase
towards positive X. [Measure the actual surface](hairline.md) before placing roots.

## What failed and what held

Three independently fitted characters had a hanging tail, a pale bun and a crown of curls.
All three started with weights within 0.0001 of one. Each had about 75,000 vertices.

- Compressing a hanging tail onto an ellipsoid left over 2,400 inward faces at the nape.
  Accelerating a fixed number of smoothing steps still left a fold. Flatten the crown to a disc,
  hold its rim fixed and solve the graph Laplacian to convergence. Project it onto a skull
  estimated from the eyes, ears and forehead. On these three fits the new patches used 14,611
  to 15,642 vertices. No triangles wholly inside a patch and more than half an eye spacing
  behind the skull centre faced inward. None of the patch triangles collapsed at mesh precision.
- A boundary along the old fringe left a ridge and half an eyebrow. Continue down the forehead
  to just above the lids. Give narrow triangles beside the temples room to turn. A fixed outer
  row left a dark triangle visible in profile.
- Protect the lids in depth as well as height and width. A mask projected through the head
  preserved two patches of pale hair just above a collar. Repaint both sides of the join where
  a single triangle spans skin and cloth. Smooth the colour boundary on the mesh. A saturated
  blue collar in a test was closer to dark hair than to skin. Requiring a plausible mixture of
  the two colours excluded it.
- Recheck the neck group even on a fit with perfect totals. On one model 850 points in the
  replacement patch originally had less than 0.9999 of their weight on the neck.

The same colour check declined two shaved or bald heads. There is no reason to remove their
hair with this method. These are small tests on stylised meshes. A passing fit still needs
pictures from the front, each cheek, both profiles and the back, plus a head turn.

[Move brows and facial hair with painted skin](facial-hair.md) applies the fit in Blender.
