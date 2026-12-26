# Move brows and facial hair with painted skin

A beard can slide even when every vertex has the right total weight. On three fitted
heads the worst errors were 2.77, 9.21 and 6.01 mm in a two second turn. The blend
between the collar and the neck reached under the jaw. All three weight totals were
within 0.0001 of one. Reading the final neck weights at all three corners of every
root brought the largest beard root error below 0.001 mm on those turns.
A separate check of the builder below covered four settings on each of the three heads.
The largest root error over all 12 turns, including the brows, was 0.00121 mm or less.

## Try a bare scalp with new brows

This is an optional Blender experiment. Read [Replace hair fused to a painted head](painted-scalp.md)
for the mesh, colour and landmark requirements. Start with a fresh copy of a fitted
`ClayPerson` in object mode. Use its own mesh, textured materials, painted brow controls
and original relative facial keys. The hair and skin must contrast. A shaved head with
no distinct hair to remove is outside the scope of this fit.

The [builder](../../../lib/blender/hair_beard.py) **removes the original scalp hair** and
replaces both brows. It changes the rest mesh, weights, keys and materials in memory.
Discard the copy if a fit fails. The standard character commands stay unchanged.

```python
from hair_beard import fit_bare_head

result = fit_bare_head(person, facial="beard", fine=True, seed=27)
print([piece.name for piece in result.objects])
```

- Omit `facial` for brows alone. Other choices are `"moustache"` and `"stubble"`.
  Use a visible jaw and upper lip with no existing facial hair, including painted hair.
  The builder does not remove a moustache.
- The default brows are tapered solids. Use `fine=True` for curved strips with fine
  strokes in their opacity. Use `bold=True` for heavier brows. A deep round brow
  looked shiny and stood out near the nose. A shallower curve and a softer highlight
  helped in profile. The beard always uses individual tapered strands.
- The default colour comes from the original hair. Supply `colour=(0.24, 0.13, 0.08)`
  to change it. Values are sRGB fractions between zero and one.

## Place a root

Finish the body weights first. Count vertices above and below a total of one. Check
the neck influence separately. A guide that moves rigidly with the head needs a
triangle whose **three** neck weights are above 0.99999. A ray that strikes a soft
triangle must fail. Removing those triangles before casting the ray can put a brow
on a hidden surface behind the cheek.

For a beard, select triangles by area times the local hair density. Otherwise fine
triangulation makes a dark stripe. Fade towards the lips, neck and cheeks, keeping clear
of the ears. Probe upwards from the lip for the space under the nose. A straight strip
made square ends on the moustache and a dark bar on the stubble. Vary the height and
length across each half. Use fewer roots on the upper lip for stubble.

For each point on a brow or the root of a strand, store the triangle indices and
barycentric weights. For each facial shape, interpolate the displacement of those
three vertices. Divide by the head scale and add it to the point or the whole strand
in head space. A driver reads the original shape key. The attachment follows the
translation of the root. This leaves the hair direction in head space.

## Check the result

Compare the attached point with its expected position on the **evaluated** mesh at
every frame of a turn, smile and brow lift. Include the small original offset from the
surface, rotated and scaled with the head. Measure actual movement too. A still
expression can give a reassuring zero error. Inspect both profiles, the nose and
the underside of the jaw. The test does not measure strand collisions or the look
of the beard. A different rig, collar or expression needs a fresh check.

[The Blender test](../../../tests/python/test_blender_hair_beard.py) makes a head
and its texture in memory. It moves one corner onto the torso after fitting, then
checks attachment motion under a smile on a head with a non-unit scale.
