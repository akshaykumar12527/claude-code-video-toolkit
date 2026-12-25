# Try hairstyles on a fitted character

A short cut can still catch a collar. One ringlet cleared at the root and crossed
the cloth farther along the curve for an entire turn. Measure the shoulder at
each pose in head space, then roll low tips up the skull before sweeping the locks.
Leave the roots where they were and keep the lift of each point above the scalp.

## Make the first copy

Start with a fresh fitted `ClayPerson` in a Blender scene. Read the
[scalp requirements](painted-scalp.md) and [facial controls](facial-hair.md).
The [experimental builder](../../../lib/blender/hairstyles.py) removes the original
hair and brows. It changes the rest mesh, shape keys, weights and materials in
memory. Use a copy and discard it after a failed fit. Keep the clothing in the
body mesh and keep vertex order intact throughout the shot.

Key the action first. For a turn from frames 31 to 78 inclusive, run this inside
Blender with `lib/blender` on the Python path.

```python
from hairstyles import fit

result = fit(person, "curly", first=31, last=78, seed=27, soften=True)
print([piece.name for piece in result.objects])
```

Omit both frames to measure a still at the current time. Use the actual frame
range of a shot. The measurement keeps upper body positions for each frame in
memory. `soften=True` first smooths the [join between the neck and collar](character-fit.md#check-the-seam-when-the-head-turns).
Check the weights and action again after smoothing. The builder leaves the
playhead at its original frame and fraction of a frame.

## Repeat with the same settings

Make a fresh copy for each cut. Keep the seed, action, lens and lights fixed.
The options below share the [same hairline](hairline.md).

| Style | What to inspect |
| --- | --- |
| `short` | One side part. Look for slits where the sweep turns at the crown. |
| `curly` | Loose ringlets. Check the lowest curl in both profiles as the head turns. |
| `coils` | Denser spirals with varied tilt and phase. Check for rows of open rings. |
| `buzz` | 11,600 short tapered hairs. Base lengths range from 3 to 8 mm. Both length and [radius](hairline.md#soften-the-buzz-cut) fall towards the edge. |
| `none` | Bare scalp with new brows. The original model still needs distinct hair to remove. |

Use `facial="beard"`, `"moustache"` or `"stubble"` with a cut. As a style by
itself each leaves the scalp bare. Use `bold=True` for thicker brows or
`"brows"` for thicker brows alone. `colour=(0.22, 0.13, 0.09)` sets the base
hair colour in sRGB fractions. A fine finish (`fine=True`) adds strands along
the larger locks and makes the brows from narrow curved strips. The buzz cut
already uses individual fibres. There, only the brows change.

Check the front, each cheek, both profiles and the back. Review the moving shot
too. The collar measurement covers the fitted body on the sampled poses. It
does not check a separate garment, loose accessories or contact between hairs.
Redo the fit if the motion, frame rate or clothes change.

## Add length, a tie or a headscarf

Keep the same function and the same face controls. The long cut, ponytail and
braid move after the turn. Use a finished action and set the scene's frame rate
before fitting them. This example uses a fresh copy with a two second turn at 24 fps.

```python
from hairstyles import fit

result = fit(person, "braid", first=31, last=78, soften=True)
print([piece.name for piece in result.loose])
print(max(map(abs, result.swing)) * 1000, "mm of lateral travel")
```

| Style | How the cut works | Where to look |
| --- | --- | --- |
| `bob` | Bring the tips in just over the highest part of the collar. | The nape in profile. A low undercolour can show below the tips. |
| `fringe` | Start the part farther back to make room for a separate sweep over the forehead. | A narrow gap between the sides can make the fringe look rectangular. |
| `long` | Carry the same locks over the crown and down the back, with an inner layer behind them. | A short section beside the jaw can still look separate from the long waves. Some profiles show daylight over one shoulder. |
| `ponytail` | Comb towards one band, then let the tail fall beyond the back. | Keep the tie still on the head as the tips catch up. |
| `braid` | Wind three sections over and under. Move the lower band with them. | Watch both ties when the head reverses. |
| `bun` | Wind a knot over the fastening. | Check the highest point in a three-quarter view. Leave headroom for it. |
| `covered` | Wrap the crown, show hair in the opening and join the knot to a fold in the cloth. | A knot attached to a smooth cap looked detached in profile. The scarf leaves both ears out. |

The [lengths](../../../lib/blender/hair_lengths.py) and [wrap](../../../lib/blender/hair_wrap.py)
are swept mesh pieces. The tied styles use room behind the rest pose. The bob,
fringe and loose waves sample the upper body on each frame. The scarf and the bun
move rigidly with the head. This experiment fits a head turn. It does not simulate
cloth or falling hair. Check each style against the full body again after changing
the action. Add a separate check for any clothing outside the fitted mesh.

The [motion helper](../../../lib/blender/hair_motion.py) keys `Follow through`
on the free lengths. A damped spring follows a reference point near the tip.
Project its lag along the line between the ears. Limit the displacement to
0.28 skull half widths and ease it out towards the tie or crown. The numbers
in `result.swing` are these signed offsets in metres, one per frame. A still or
a rigid cut returns an empty list. Loose waves also get up to four keyed shapes
to let the ends settle as a shoulder moves away. See the [clearance measurements](hair-drape.md)
for how to check the approximation between the highest shoulder and the tips.

## Loop a turn

Key the head, body and camera through a full cycle first. For a one
second loop at 24 fps, use frames 1 through 24 for the film. Extend
the action so frame 0 matches 24 and frame 25 matches 1. Check that
the motion across the cut matches too.

```python
from hairstyles import fit
from hair_check import measure

result = fit(person, "ponytail", first=1, last=24, loop=True)
report = measure(result, [0.5 * i for i in range(1, 51)])
```

With `loop=True`, pass at least two frames and leave room for a key
on either side. The [spring](hair-drape.md#start-a-loop-in-motion)
keeps the previous cycle's momentum for a ponytail, braid or long cut.
Each moving shape has linear keys, including its neighbours at 0 and
25. A rigid cut stays fixed to the head.

Compare the tips in world space at 0.5 and 24.5, then at 1 and 25.
Look for a catch on the shoulder halfway through the cut. For a longer
shutter, extend and check the keys over its whole exposure. Keep frame
25 out of the film or the first pose will linger for two frames.

In Blender 5.3 we cut into a moving head turn of 19 degrees each way
on three people with each of the three loose styles. Each action took
24 frames at 24 fps. The lateral offset on frame 1 reached 3.05 to
6.04 mm across the nine fits. The free vertices matched in world
space at 0 and 24, 0.5 and 24.5, and 1 and 25. The 450 geometry
samples found no intersections in the [tested regions](#measure-the-poses-you-show).
Changing the action can change the clearance at the cut.

## Measure against the moving face

Four cuts on three fitted characters gave 12 turns at 24 frames per second.
The head turned 32 degrees each way over 48 frames. With the same settings on
each character and the collar option on, the tests found no intersections of the
hair meshes with the detected rear collar. The largest brow attachment error
was under 0.0011 mm. This measures the motion of the roots relative to their
skin triangles. Review the appearance separately.

When comparing two builds, use the same local axes for the brow movement. An
earlier version moved lifted brows backwards along the model's Y axis. Moving
them along the fitted head's depth axis changed the projected width of one
buzz cut by up to 0.10 pixel at 640 pixels across. The hair count and weight
totals stayed the same. Repeating the test with just the old brow direction
restored the earlier measurements on all three. Check the brows before tracing
a change in framing to the fibres.

A separate check covered these seven additional styles on three heads. The
21 turns ran through 1,008 poses in Blender 5.3. The lower ends of the long cut,
ponytail and braid reached lateral offsets of 12.5 to 22.5 mm. Tests found no
intersection with the body outside the fitted scalp for loose lengths, the
hanging bob and fringe sections or the scarf. The other pieces were checked
against the detected rear collar only. These tests cover the geometry at
integer frames. Inspect intermediate poses when slowing down a shot.

## Measure the poses you show

Use [the motion check](../../../lib/blender/hair_check.py) on the result of
`hairstyles.fit` in the same Blender view layer. Run it before saving. Keep the
body triangles, vertex order and facial strips unchanged. The fitted models use
one Blender unit per metre. This example includes the poses halfway between
frames in the turn above.

```python
from hair_check import measure

report = measure(result, [tick / 2 for tick in range(62, 157)])
print(report["weights"], report["collar_triangles"])
print(report["body_checks"], report["collar_checks"])
for pose in report["samples"]:
    print(pose["frame"], pose["crown_mm"], pose["roots_mm"], pose["intersections"])
```

1. Check deform weights first. The report counts vertices whose totals are
   above 1.0001 or below 0.9999. Ignore groups that do not deform the mesh.
   After linking a new piece, update the active view layer before looking it
   up. An early test missed a newly added triangle until this update.
2. Check the crown against the head transform. The forehead also moves with
   the brows, so measure high and towards the back. A large error on a fully
   weighted crown is a reason to check the moving rig and the fitted rest pose.
3. For each brow or beard root, compare one vertex on the moving strip with
   its point on the moving skin triangle. Include the root's resting offset
   in head space. Each piece reports its worst error in millimetres. A small
   error cannot tell you if the face moved. Include a smile and a brow lift,
   then inspect the motion itself.
4. Read the two lists of pieces before interpreting the intersection counts.
   The loose and draped pieces test the body outside the fitted patch, excluding
   triangles with even one corner in it. The others test only triangles with
   all three corners inside the estimated rear collar. A new hair colour must
   keep the original paint sample for this estimate. A count of zero collar
   triangles leaves that part of the test unanswered.
5. The positive counts are intersecting triangle pairs at the sampled times.
   Check the reported pieces in the viewport. A surface test can miss a fully
   enclosed part, and Blender may evaluate different modifiers for the render.
   Check separate garments, contact between hairs, props and the final images
   independently. For a retimed shot, supply the actual fractional times of
   the source poses.

A test in Blender 5.3 used curls, a braid, loose waves, a headscarf and a beard
on three people with the same settings. Each 48-frame turn included the 47
half-frames in between. Across 1,425 samples there were no intersections in
the tested regions. The largest crown error was 0.00071 mm. The largest root
error was 0.00104 mm. At integer frames the errors agreed with a separate
measurement within 0.00002 mm. These figures describe these fits, without
setting limits for other rigs.

The [regression test](../../../tests/python/test_blender_hair_check.py) moves
a facial piece by 4 mm and the head by 6 mm in separate trials. It also moves
a triangle across the body and away, changes two weights and checks that a
subdivided body cannot silently reuse the original triangle indices.

## When a tied length crosses a shoulder

A head turn can pass while a walk fails. Check the same cut during the
walk, stop, glance and sit. Count weights outside the unit interval first.
Then check the lower band and hanging pieces against the moving shoulders.
A smaller turn in world space can still sweep across a raised shoulder
when the torso turns in the other direction.

Use [tied_bend](../../../lib/blender/tied_bend.py) in Blender on the
fresh result of a moving braid or ponytail fit. Work on a copy. Use the
original keyed action, including its first frame, before retiming or adding
modifiers. Keep the rig and all the pieces enabled in the viewport.
Discard the copy on failure and rebuild if the animation changes.

```python
import hairstyles
from hair_check import measure
from tied_bend import protect

result = hairstyles.fit(person, "braid", first=1, last=213, fine=True, soften=True)
samples = [i / 2 for i in range(2, 427)]
before = measure(result, samples)
if any(before["weights"].values()):
    raise ValueError("Check the body weights")
bend = protect(result, 1)
after = measure(result, samples)
print("Peak backward motion in metres", bend["peak_m"])
for row in after["samples"]:
    if row["intersections"]:
        print(row["frame"], row["intersections"])
```

The [clearance calculation](../../../lib/blender/tied_clearance.py)
uses head space and skull half widths. Thin horizontal slices cover the
lower hair, up to 0.06 above the eyes. Include every corner of a triangle
that spans the slice. An edge can cross it with no vertex inside. Bound the
lateral swing in both directions. Compare the nearest hair in each slice
with the back of the body triangles in its path. Exclude triangles touching
the scalp patch.

The bend stays at zero near the upper tie. It reaches full strength above
the lower tie so the band and tip move together. For each pose divide the
extra room needed by the smallest bend weight across the slice. Take the
largest demand across all slices. A plain moving average can cut a peak
and put hair back through the shoulder. Average overlapping maxima that
each include the sample instead. The extra shape key appears only when
the bend is needed. A request over a skull half width stops the operation.

In Blender 5.3 a 38 degree glance during a 213-frame action caught the
braid in the clothing for 21 frames on each of two people. A third stayed
clear. After the bend there were no crossings in 1,275 checks of the
three braids at frames and half frames. The largest displacement was
48.5 mm. The third braid needed no extra key.

Increasing the glance to 46 degrees gave a second test with the same
timing. In a 47-frame segment, the three braids had 0, 45 and 44 samples
with crossings. The ponytails had 9, 47 and 45. The extra bend cleared
all 558 samples. The smallest peak movement was under 0.5 mm and the
largest was 69.3 mm. Look at the resulting silhouettes. The bounds can
ask for extra room even when no triangles intersect.

This is a correction for a specific shot. Check the actual times used by
the camera. Collisions between samples, contact near the upper tie, other
garments, other figures, the inside of a band and contact between locks
need separate inspection. The tests include a shoulder that moves into
a lock only halfway between two frames.

Run `uv run python -m unittest discover -s tests/python -p 'test_blender_tied*.py' -v`.
The keyed test uses Blender on the path.

## Look for hair through the wall of a tie

A braid can clear a coat and still poke through the copper binding.
Look at the side of the lower band in the back view. On a ponytail,
check the upper band in profile. The fine strands can cross it even
when the thick locks look fine. The caps close the ends of the metal
mesh. Hair has to pass through those faces. Test just the outside wall.

The [builder](../../../lib/blender/hair_lengths.py) now gathers the
length before it adds sway. It keeps both the width of the band and
the centre of the braid. For a fitted braid or ponytail,
`result.tie_ratio` gives the fraction of the original radius kept
inside the band. A value of 1 means the locks already fit.

- Use the shortest distance to the middle of a flat side. Include the
  bevel at either end. Leave a little room for the swing.
- Check every triangle whose axial range overlaps the band. An edge
  can reach from one side of the tie to the other without a single
  vertex inside. Use the farthest corner from either mesh to set one
  ratio for both. Ease back to full width beyond those corners.
- On a ponytail the same length can reach the plane of the band twice.
  Gather only the section at the root. Otherwise the loose end also
  shrinks as it drops behind the head.

In three turns, the braid and ponytail each crossed a band on all three
heads, with both finishes. Gathering left between 77% and 83% of the
original radius. The 12 new fits passed 1,140 checks in Blender 5.3
at frames and half frames. Both braid bands and the upper ponytail
band stayed clear of the two loose meshes. The checks also covered the
body, collar and anchors. They say nothing about contact between
strands, the hair combed across the scalp, a bun or times between
samples. Recheck the shot after changing the guides or keys.

The Blender regression in
[`test_blender_tied_wall.py`](../../../tests/python/test_blender_tied_wall.py)
builds both finishes, keys a turn and tests the evaluated triangles.
Run the same test command as for the shoulder bend.

## Inspect a highlight

At a distance a narrow strand can catch the light for a single pixel.
Turn the lamp before editing the mesh. In a WebGL viewer with separate
materials, try [grouping the normals](inspect-strands.md) and drawing
extra samples when the viewer pauses.

## Choose a render engine for a close-up

Use EEVEE to rehearse a turn. Check the lit face in both engines before
committing a long shot. Watch the highlight where the hair changes
direction and the shadow between neighbouring curls. Switching engines
can change which of those details survives.

### Time the same picture

Try a bare scalp with brows, a short sweep, a bob and ringlets. Use
both finishes. Keep the 85 mm camera from the short sweep fixed for
each person. Use a vertical sensor fit for 1920 by 1080. Keep the three
lights, action and AgX Punchy look. Reopen each saved scene for each
engine. Vary which engine goes first. Enable persistent data, turn off
motion blur and render one front view to warm up.

Measure the call to `bpy.ops.render.render(write_still=True)`, including
the RGB PNG write. Set the frame before starting the timer. Measure
turns of 32 degrees to either side and the front. On three heads that
gives nine timings per cell. Here are the median seconds per frame on
one Apple M4 with 24 GB of memory and Blender 5.3.0.

| Cut | EEVEE sculpted | EEVEE fine | Cycles sculpted | Cycles fine |
| --- | ---: | ---: | ---: | ---: |
| Bare with brows | 0.53 | 0.55 | 4.97 | 5.35 |
| Short | 0.59 | 1.11 | 5.61 | 6.88 |
| Bob | 0.61 | 0.97 | 5.76 | 6.40 |
| Ringlets | 0.55 | 0.85 | 5.31 | 5.71 |

EEVEE used 24 render samples with ray tracing off. Cycles used Metal
and CPU, five threads, denoising, seed 27 and at most 24 samples with
an adaptive threshold of 0.01. The two sample counts mean different
things. These figures apply to these mesh sweeps and settings. Time
curves or a different lighting setup separately.

Across 72 matched pictures, Cycles took 5.41 to 13.89 times as long
as EEVEE. The median of the individual ratios was 9.00. The 48 first
frames are separate. They took a median 0.71 seconds in EEVEE and
6.92 in Cycles. Across the 27 pairs with hair on the scalp, switching
to fine took a median 67% longer in EEVEE and 8% longer in Cycles.
That switch also changes the brows.

### Judge the pictures separately

One AI reviewer saw nine [blind pairs](../../../tools/blender_blind.py)
of fine finishes with two matching crops per side. Take the central
820 pixels across the top 675 rows of the front and one turned view.
Keep native resolution. Cycles won all three short cuts, all three
bobs and the white ringlets. In EEVEE some narrow highlights broke
into specks and some pale locks looked flat. EEVEE won both sets of
dark ringlets. In Cycles the shadows merged neighbouring curls.

Use the same check for choosing a finish. In a separate comparison
of 16 styles on each of three heads, one blind AI reviewer preferred
fine in 42 of 48 matched pairs. All three buzz cuts, two sets of
coils and one long cut tied. The buzz cut already has individual
hairs. This comparison judges the whole look, including the brows.
It cannot isolate the effect of adding fine strands.
