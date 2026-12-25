# One hairline for several cuts

Choose the edge of the hair once, on the fitted skin. Use it for the colour at
the roots, the fine hairs in front and the thicker locks behind. A straight
boundary painted up to the edge of a smooth shell can look like a hat.

## Sample the surface

Start with [a fitted scalp](painted-scalp.md) on a copy of the character.
Use its `Head`, the result of `reshape` and the same triangle indices.
[The hairline helper](../../../lib/blender/hairline.py) uses Blender's mesh
queries in memory. It returns arrays and leaves the scene alone.

```python
import numpy as np
from hairline import Hairline, crop, wisps

line = Hairline(head, result, triangles, seed=27)
a = np.linspace(-np.pi, np.pi, 360, endpoint=False)
edge = line.points(a, line.line(a))
tinted = line.tint()
small = wisps(line)
```

The azimuth starts at the forehead and increases towards positive X. Angles
are in radians. The profile rises over each ear, dips at the temples and
continues across the seam at the nape. Rays from the estimated skull centre
find the actual depth. A ray low at the back may hit a shoulder. Use the
last scalp depth above that hit when placing the small hairs along the rim.
If a high obstruction covers the scalp, stop and inspect the fit.

- `line.line(a)` returns the elevation of the edge. `line.points(a, b, lift=0.001)`
  returns points in rest space, lifted one millimetre along the ray.
- `line.roots(500)` samples directions in solid angle with a thinning edge.
  The three arrays give the azimuth, elevation and signed angle above the edge.
  `line.edge_roots(500)` instead returns two angles per root in a narrow band
  along the edge. The generator is seeded. Keep the order of the calls fixed.
- `line.tint()` returns a new fit. Apply its tint and opacity to the body
  material as in the scalp guide. The colour fades over about 11 mm. For a bob,
  use `draped=True` to keep colour above the turned edge at the nape. Otherwise
  a pale line can show below the cut. For a scarf use `temples=True` in both
  `tint` and `wisps`.
- `wisps(line)` returns staggered, tapered guides for the edge. For a buzz cut
  use `crop(line)` with `line.tint(shade=0.89, amount=0.94, inset_pale=True)`.
  Each set contains
  `points` and `colours` of shape (hairs, points, 3) and `radii` of shape
  (hairs, points). Rest positions and radii are in metres. Colours are sRGB
  fractions. Use the body's rest transform to move the guides into head space.
  Convert colour to linear when assigning it to a shader.

## When pale roots show on the skin

Inspect the part, both temples and the nape. Removing root colour can
clear the temple and open a dark channel along the part. For a short
sweep, use `line.tint(inset_pale=True)`. The short sweep and buzz cut in
[`hairstyles.fit`](../../../lib/blender/hairstyles.py) do this for
both finishes. The other cuts keep their existing settings.

The adjustment moves the fade inwards under the tips. It leaves the
growing edge, fine hairs and deep colour in place. Take the difference
between hair and skin in sRGB fractions and weight the channels by
0.2126, 0.7152 and 0.0722. At zero or below, keep the old fade. At
0.20 or above, move it by one fade width. Between those points use a
smooth step. The width is about 11 mm in the scalp estimate. We calibrated
this rule on painted colours.

### Separate colour from fine hairs

For each of three fitted heads, keep the same short locks, strand
detail, lights, pose and 85 mm camera. Save four versions at each of
six angles, first with neither layer, then colour alone, 540 fine
edge hairs alone and both. To remove the colour, restore the fitted
bare scalp's RGB and opacity. Clearing the opacity can reveal the
original painted hair underneath.

For each pair of 896 pixel square renders, find the 128 pixel square
with the largest mean absolute difference across RGB channels. Use
a repeated render as a control. The largest such mean in three repeats
was 0.050 on the 0 to 255 scale. Before the adjustment, adding colour
changed the pixels more than adding fine hairs at all 18 views. The
table gives medians across six views, adding each layer with the other
one already present.

| Cut | Add colour | Add fine hairs |
| --- | ---: | ---: |
| Dark on the first head | 6.62 | 1.70 |
| Dark on the second head | 4.88 | 1.48 |
| White on the third head | 11.72 | 3.55 |

Use the differences to locate a detail. Judge the pictures separately.
One AI reviewer saw [blind pairs](../../../tools/blender_blind.py) with
three matching views per side. Adding fine hairs won six of six
comparisons. Adding colour won all four on the two dark cuts but lost
both on the white one. On that head a pale patch joined separate tips
above the ear. The combined treatment also lost to the plain cut there.

For a second check, put the same white colour on all three heads. Change
only the fade. This time the reviewer preferred the inset in all six
pairs, two groups of three views per head. One decision had low
confidence. The test covers one short sweep and one pale swatch.
Check other colours, styles and lighting separately.

### Soften the buzz cut

Shortening the hairs left a row of dark hooks on the skin. Keep the
same roots and paths. Narrow all four stations on an edge hair by
the same fraction. The radius starts near 22 percent of its old
value and reaches full width over 0.12 radians at the forehead or
0.28 towards the nape. The transition starts at the outer limit of
the root sample, 0.018 radians below the line.

Check the colour separately. Thinner fibres show more of the painted
scalp. In a blind comparison with two groups of three views per head,
one AI reviewer preferred the taper in all four groups on dark cuts.
The white cut lost both. A grey strip and triangular patches showed
through the tips.

Try the same pale colour on each scalp. A first attempt set the
person's hair colour and changed the brows too. For a controlled test
change the colour on the scalp alone and compare the brow vertices
with the originals. With the new radii held fixed, the same inset
used for the short sweep won five of six blind pairs. On one temple
it left a row of parallel white strokes.

Return to the original colours and compare the complete change with
the old cut. A second reviewer preferred the new edge in all six
blind pairs. On the dark cuts the tint stayed identical. On the white
cut the fade moved in under the tips. Recheck the sideburns when the
swatch, skin colour or lighting changes.

## Build out from the edge

These are construction notes from comparing the same settings on three
painted characters. The helper supplies the hairline and short guides. The
longer cuts need additional curves.

| Cut | Construction | Failure to check |
| --- | --- | --- |
| Short | Lead one sweep from the part to the tips. Leave small variations along the part. | Two overlapping sweeps left slits. Turning the tips still left crossings. |
| Fringe | Start the side sections farther back and let the centre span the forehead. | Bringing both side sections forward left a small rectangle in the middle. |
| Loose curls | Make smaller curls at the rim. Keep the axes close to the skin. | Tilting the larger spirals upright exposed loops at both temples. |
| Tight coils | Pack small spirals more closely. Vary their tilt, phase and direction. | Coils seen end on can read as rows of rings. |
| Ponytail, bun and braid | Comb from the edge towards a band. Wind a bun round it or take three guides alternately over and under. Move the lower band with the braid. | Watch both ties when the head reverses. Weight the bend below the upper one. |
| Waves and bob | Keep an inner layer behind the hanging guides. Measure the shoulder at each height through the turn. Roll the shorter ends in. | A fixed gap at the highest shoulder left daylight over the lower one. A loose wave can still leave a small gap in profile. |
| Headscarf | Keep a strip of hair inside the opening. Gather folds into the knot and attach the knot to a measured point on the cloth. | A knot attached to a smooth cap looked detached in profile. The tested wrap stops above the ears. |

For a solid lock, take a tangent at each station, cross it with an up direction
and normalise. If the directions are nearly parallel, use the coordinate axis
least aligned with the tangent. Flip the cross section when consecutive axes
point in opposite directions. Sweep a tapered ellipse and close both ends.
A finer finish can use the same path with more narrow strands over a solid
core. This still reads as sculpted hair. Compare both finishes under one light.

## Check the whole curve

One low curl hit a raised collar in every frame even though its root was clear.
Measure the cloth under the full length of the curve and roll the low part up
over it. Inspect the front, each cheek, both profiles and the back. Then check
the turn with the eyes leading the head. Include the lifted brow under the fringe
and the frames after a change of direction. Repeat after changing the action,
the collar or the fit.
