# Inspect a generated character before filming

These experiments used standing, front-facing models with the arms held away from the body.
The tests describe how to diagnose a fit. The experimental readers and motion solver used here
are separate from the [standard character commands](../characters.md).

For a skirt, coat or apron, see [how to fit a hem around both legs](garment-sections.md).

## Start with the picture and the weights

Keep the original model and compare the same poses under the same lights. Render the walk from
straight ahead as well as the film camera. A three-quarter view hid crossed knees. Ask separately
about the character's appearance and movement. In a blind comparison the preferred model changed
between the two questions.

Inspect the head and body from six angles. For hands, compare rest, point, hold, open and typing
from both sides. Raise both arms, put both hands on the head, reach across the chest and sit.
Check each body part on a crop beside a known failure. Save failed views as well as successes.
A static pose and a movement clip can fail in different ways on the same fit.

If a cheek, ear or curl follows an arm, count vertices whose weights total more than 1.0001 first.
Inspect the individual groups too. Normalised weights can still point at the wrong bone.
When replacing groups, save their integer indices before removing any. Blender can shift live
entries as groups are removed. A copied list of those entries left arm weights on the head.
Across nine fits the count went from 891 to 9,448 per body before the change to zero afterwards.

For each pose record the frame and the 99.9th percentile of posed edge length divided by rest
length. In these tests we excluded the head and its collar join and edges up to 2 mm long.
We investigated ratios above four. Report hand views and body poses separately. A good number
can hide a finger spike or a whole arm passing through a shirt.

## Read the outline with care

- A wrist can lie inside the torso and still pass a test for joints outside the mesh. Compare with
  the outline. A difference over 12 percent of body height revealed a bad fit. A wide cuff makes
  the narrowest part of the arm an unreliable wrist marker.
- At shoulder height a horizontal arm can be mistaken for part of the head. Trace the arm to the
  elbow. Compare the height above its centre with the thickness below it. On a toy, check for hair
  above bare skin and an ear above a sleeve. Compare colour proportions so shadows on an arm still
  read as skin. Inspect the result with arms up. Leave room beside the widest part of the head,
  including a hat, and take that extra width out of the height of the reach.
- On an apron, coat and dress the first solid row above the shoes was the hem. A starting estimate
  for hidden hips was at least 56 percent of the distance from ankle to shoulder, with knees halfway
  from ankle to hip. A cut just above the last gap split the apron. Cutting only below the gap with
  two percent of body height to spare left it intact. All six thighs ended within 8.2 degrees of
  level facing forward. The coat still went through the seat. A grey board makes that fault easy to see.

## When the sleeve gets neck weight

Start by adding up the weights. If they are sound, look at the ends of the
most stretched edges in the pose that failed. Inspect the copied weights as
well as the final ones. The shoulder blend protects points with at least
one percent on the neck. The final skin pass can then remove all that neck
weight, leaving a fixed patch of sleeve beside the part that bends.

In the fitted laptop scene the shoulder tore as the hand reached for the lid.
The two worst edges touched points with 4.95 and 6.17 percent of their weight
on the neck before the blend and zero after it. Correcting a shortfall on the
fingers left the stretch at 4.05. Widening the blend from 0.35 to 0.45 sleeve
thicknesses gave 4.02. Both exceed the limit of four. The warning used to round both readings
to 4.0. It now shows the two decimals from the skin report.

With `"use_fitted_collar": true` the solver measures the final collar before
blending the shoulders and uses it again for the neck. If a texture seam
splits a point, a collar weight of at least one percent on either copy protects
both. Preserve the weights on each protected copy when writing them back.
On a test strip a shared row incorrectly gave an untouched point 25 percent
of the arm weight from its twin. On the laptop reach the new boundary
released 593 sleeve points. The stretch fell to 3.56 and the dent
from 3.3 to 2.9 degrees. We left the blend width and the test limits unchanged.

We tested five more bodies in Blender 5.3.0. For the sleeve we measured edges
longer than 2 mm with neither end on the head or collar. The midpoint had to be
within 0.72 upper arm lengths of either shoulder. The figure is the 99.9th
percentile of posed length divided by resting length. The scene check measures
the whole body.

| Body | Sleeve on a reach across, before | After | Worst whole body reading, before | After |
| --- | ---: | ---: | ---: | ---: |
| 1 | 6.96 | 6.96 | 6.90 | 6.90 |
| 2 | 3.68 | 2.88 | 2.87 | 2.87 |
| 3 | 5.62 | 5.57 | 5.54 | 5.54 |
| 4 | 4.54 | 3.88 | 4.28 | 4.28 |
| 5 | 6.35 | 4.40 | 4.92 | 4.12 |

The whole body column takes the worst of standing, arms up, reaching across
and sitting. The sleeve improved on three reaches by at least 0.6. A better
reach can still leave an arm raise outside the limit. On body 3 the count of
sleeve edges over four, added across the poses, went from 490 to 498. Keep
the switch off by default. Check the paint and height of the collar before
using it and inspect every pose the scene needs.

## Hands, wrists and elbows

For a flat hand with four joined but distinct fingertips and a separate thumb, three narrow cuts
between the tips let five models use their own fingers. Check the finger count on both hands
after cutting. On a four-digit reading, tracing again from inside the palm can find the fifth.
Reject a broken side before mirroring. This approach assumes visible tips and gaps to cut towards.
For a hand taken from a different model, compare the colour at the cuff in the same light.

A free gesture can use the wrist's measured twist limits. A hand on a handle has to meet the
handle. In a reach across a shirt, limiting roll alone reduced stretch from 6.27 to 3.76 while
the elbow remained 9.9 cm behind the front of the shirt.

For a front-facing reach, exclude the arms from the body surface and cast rays from the front
through five points from elbow to wrist. Record signed depth ahead of the first hit. A missed ray
gives no reading. Bring the elbow forward and out. Try aiming the wrist forward by 60 percent of
arm length and down by 17 percent, with at most 65 percent across. Leave room for the elbow to bend.

| Adult fit | Elbow depth before | After | Reach stretch before | After |
|---|---:|---:|---:|---:|
| Waistcoat | −4.8 cm | 10.9 cm | 4.04 | 2.71 |
| Short sleeves | −7.4 cm | 9.7 cm | 3.25 | 2.43 |
| Checked shirt | −9.9 cm | 6.5 cm | 6.27 | 3.25 |

All fifteen points cleared on these adults. On two short-armed toys the forearm still passed
through clothing by up to 9.8 and 7.3 cm. Inspect sleeve thickness even when the bone clears.
The checked shirt still reached 4.72 times stretch at the waist and wrists when seated.

### Check a wrist limit by turning the hand

A fixed limit of 130 degrees rejected a fitted lecture scene even though the cuff
passed its stretch check. After a refit the left hand could roll to −131.5 degrees.
The stretch there was 2.996 times the rest length. One degree further it was 3.016.
The solver stops at three. The separate limit of four for the posed body still applies.

Check the sums of bone weights first. An earlier fit of the same model had 5,621
vertices over 1.0001 and a lower wrist limit. The skin check uses a percentile of
edges across the body and excludes those touching the head. Changes to the fit can
move the measured limit even with the same hand model.

Hold every other joint still, mute the constraints and roll one hand at a time about
its local Y axis. Measure the 99.9th percentile of posed length divided by rest length
on edges longer than 2 mm. Leave the head and its join to the collar out of the sample.
Allow for rounding by checking a tenth of a degree inside the reported angle. Step
one degree out to check that the stretch passes three. Stop at the search cap of 170
degrees. At the cap there is only an inside reading.

We checked four bodies in Blender 5.3.0. All sixteen directions stayed within the
limit on the inside. Ten crossed it on the outside and six reached the cap. A test
with a stale limit of −120.9 degrees and another with −135 degrees both failed on
the refitted lecture model. The first would restrict a safe turn. The second would
let the cuff stretch too far. Keep checks for finger spikes and bent wrists in the
actual poses as well.

### Keep a full share of weight on each finger

Inspect the fitted mesh again after grafting the hands. The earlier check on the
body alone misses the new vertices. A cutoff of 0.001 per bone at the graft dropped
small shares from the hand, fingers and forearm. The smallest total in four fits
was 0.99839. Keep the cutoff and divide the remaining weights at each vertex by
their sum before joining the meshes. Preserve the ratios and reject an empty set.

For a comparison in Blender 5.3.0 we fitted four bodies twice with the same inputs,
tool versions and thread count. Before the change 1,881 vertices fell below 0.9999.
Afterwards every total was within a millionth of one. The resting vertex positions,
edges and measured wrist limits matched. Across fourteen hand shapes on each body
the largest movement between the two runs was below 0.001 mm.

Check the mesh order before subtracting vertex positions. An earlier set of fits
had different edge lists. Comparing by index suggested a change of 19 cm. Measuring
nearest vertices in both directions found differences up to 3.4 mm, also present
when refitting with the original code. Use matched runs to isolate a small change.

### Spread the turn over a bare wrist

When an exposed wrist creases where a fitted hand meets the arm, try
`"blend_bare_wrist": true` inside the fit file's `hands` object and refit the model.
The option is off by default. It applies only on a side where the fitter found a bare
arm to join to the hand. A sleeve keeps its existing treatment.

The fitter measures each forearm from elbow to wrist and uses a fifth of that length
on either side of the joint. A smooth transition shares the existing forearm and hand
weight between those two bones. Finger weights stay the same. Both meshes use the same
distance along the forearm, so two points meeting at the seam get the same share.

In a test we held the other bones at rest and rolled both hands 90 degrees each way.
The table shows the worse of the two stretch readings on each fit. We measured the
99.9th percentile of edge length divided by rest length for edges longer than 2 mm.

| Fit | Before | With the wrist blend |
|---|---:|---:|
| Checked shirt | 4.69 | 2.14 |
| Short sleeves | 2.42 | 1.43 |
| Apron | 4.76 | 2.68 |

Check the actual poses as well. On the checked shirt, stretch in the seated pose went
from 4.72 to 3.80. On the apron, stretch across the hand views went from 3.45 to 3.55.
A gesture can turn farther once the skin allows it. Check the point from both sides for
creases and inspect the palm and thumb. This option cannot correct a misplaced wrist,
a sleeve that the fit mistook for skin or a fold at the waist.

### Check that hands on the head reach the head

A wrist can reach its target under the chin and pass the skin checks. In a separate
Blender review scene with `lib/blender` on the Python path, start with a fitted
`ClayPerson` called `p` standing upright, facing forward, with the head at rest.
Use a fit with face landmarks and articulated fingers on both hands.

```python
from temple_pose import fit_temples

p.pose(10, 22, "hands_on_head")
gaps = fit_temples(p, 22)
if gaps is None:
    raise ValueError("No fit for both hands")
print(gaps, p.contacts([22])["hand_in_body"])
```

The helper writes keys even on failure. Use a disposable scene. It covers the end
pose only. Inspect the path separately before using a pose in motion.

Use the eyes to locate the temples and aim the open fingers upwards. A ray from
each side finds the skin or hair near the wrist. Just adding the hand thickness
left a palm sample 54 mm inside one head. After each turn, check two points on
the palm and the five fingertips and adjust the wrist sideways. The helper
returns the smallest sample gap in metres for each hand. Both must be between
zero and 2 mm. Inspect the result from the front and side because the samples
can miss a fold or leave some fingers clear of the hair.

On three adult fits the original pose put a hand sample 3, 31 and 47 mm inside
the body. The revised pose cleared the contact check on all three. Check the
hand position against the picture as well as the distance to the wrist target.

## A walk, a turn and a seat

Pin the ball of the foot during stance and ease the correction across neighbouring frames.
Measure movement on the bones after solving. For crossed knees, project the resting knee into
the forward plane through hip and ankle. Give it at least two percent of the leg length forward
of the line. Set the pole angle with the foot raised by 30 percent of leg length. With the leg
nearly straight, the first attempt selected a backwards bend. Ankle spacing alone missed it.

Measure both shoulder positions and each upper arm and forearm in the rest pose. Scale each
side from the corresponding source limb. After moving a hanging wrist clear of the hip, limit
the distance from its own shoulder to 99.2 percent of that arm's length. Repeat after each
contact correction. Move the elbow target by half the actual wrist displacement.

A buried fingertip may be nearest the inner thigh. Pushing it there can bury the palm. Sample
the palm and fingertips. For a point inside, cast from outside on that hand's side towards the
body. Move towards that first surface when it lies outward from the point. Spread the correction
in time, turn the wrist again and recheck. Test crossed arms separately.

In six 213-frame trials, the largest joint miss against the revised targets was under 0.07 mm.
When both sides used the left arm’s measurements, the largest miss was 70 mm.
One wrist moved up to 117 mm between trials.
Such a change can miss a fixed prop. Five bodies had no measured hand penetration. One fingertip
still entered a raincoat by 2.4 mm. Check the pictures and the intended contact as well as the
distance to the revised target.

## Face, hair and clothes

- Compare keeping the original painted face with replacing its features. Remove baked lighting
  where possible. On three toys, sampling skin from the hands located the face above the shoulders.
  Look for two matching dark, round marks level with each other. Remove their old paint before
  projecting the moving marks onto the head. Glasses can hide brows, sculpted brows stay visible
  after repainting and a moustache can hide speech.
- After enlarging eyes, rebuild the lids around the finished eyeballs. Use a closed shape and an
  intermediate arc to keep the lids off the eye. Inspect the whole blink. On nine enlarged eyes
  eight closed completely and one showed 0.4 square millimetres of white. Check for bulging in profile.
- Pose a known mesh before wrapping it to a new shape. Expressions and teeth survived a wrap onto
  stylised bases, but folds remained at toes and thumbnails. Swapping in a face and hands left
  problems in the original clothing. Compare with building from a parametric body before committing.
- Follow the scalp with locks and fade a broken edge of hair colour into the skin. An 11 mm fade
  worked on three heads. Uneven rows alone did little. Root curls and beard hairs on moving skin.
- When growing clothes from a body shell, smooth before cutting and restore sleeve length afterwards.
  Remove buried inner cloth away from exposed edges. Inspect cuffs, collars and hems after bending.
  A solid sheet from wrist to wrist in the source model may need a new model.

## Read a generated face

Start with the sentence and an unlit model. Record which details the sentence gives and keep the
generator's choices for the rest. A request for round glasses says nothing about eye shape.
Record an age range such as 50 to 59 as a range. A midpoint can set the strength of a painted
fold, but it does not measure age. Keep the whole sentence with the source model in private.

The small English vocabulary in [face_brief.py](../../../lib/blender/face_brief.py) recognises
age words, several skin tones and common details of the face. Check the returned traits when a
sentence uses different wording. After three misses on mixed clauses we limited exclusions to a single
phrase or a short list of familiar accessories joined by "or", such as "no hat, beard or glasses".
Write separate phrases for everything else. A later choice between two colours once erased an
explicit request for a skin tone. The reader cannot interpret relationships or complex negation. Its
height is a measuring convention. Explicit ages below 13 use a 1.25 m frame. All other
faces use a 1.70 m frame. Three attempts to infer stature from prose confused the length
of hair, a beard or a garment with a person's height. Keep stature in the source description
and choose a world scale separately when staging a scene. The model maker supplies the geometry. The reader
expects one subject. For age use "aged 42", "in their forties", "aged 40 to 49" or "about 42".
Use "or" between several excluded accessories. Mention each trait once, separated by commas.
Use a single explicit age phrase and avoid descriptions of the age of possessions or other
people. A bare "about" followed by a number can be ambiguous. Check longer clauses and words
with several meanings in the returned request.

```python
from lib.blender.face_brief import model_prompt, request

brief = request("A painter in her fifties with a narrow nose and wire glasses", "feature")
print(brief["traits"], brief["from_model"])
print(model_prompt(brief))
```

[face_profile.py](../../../lib/blender/face_profile.py) reads geometry back from the model with
NumPy. Supply the original fit's face dictionary, vertex positions in metres, one unlit sRGB
triple per vertex in the range 0 to 1 and a sample of skin in the same units. The body stands
upright facing negative Y. The eye centres in the fit must run in order of increasing X.
The sample can come from an exposed cheek or the hand. Inspect both where a glove, coloured
light or a frame could contaminate it.

```python
import numpy as np
from lib.blender.face_profile import measure

profile = measure(fit["face"], points, colours, skin, mouth_source="landmarks")
tip_metres = profile["origin"] + profile["spacing"] * np.asarray(profile["nose"]["tip"])
```

- The midpoint between the eyes fixes X and Z. Nearby cheeks set depth. Express the other
  lengths in units of eye spacing so that a change in the model's height leaves them comparable.
- On three toy heads the centre between the eyes missed the actual nose. Sample the front of
  the skin below the eyes. Report width at half the projection from the cheeks. Place the cheek
  strips by face width for both the origin and the width. Fixed distances from close-set eyes
  sampled the sides of a broad nose and understated its projection. Measure both cheeks on
  their near surface. A patch of hair at the back can match the face in colour. Missing support
  leaves width or projection unknown.
- A painted mask can end at white whiskers. Look below that break for the chin. Taking the
  lowest point of the right colour picked up a coat button on one toy. The lowest continuous
  band that spans both sides of the face kept the button out on all three. Where a beard
  covers the entire chin, leave the measurement unknown. A collar can sit close to a chin
  that has already curved away from the camera.
- Mark a mouth as `paint`, `landmarks`, `estimate` or `covered`. An estimated centre can guide a
  rig while the real mouth stays hidden. An exposed width under a beard measures the visible
  patch alone. Compare both profiles and the front before trusting the measurements.

## A forward gaze on painted eyes

A generated head facing forward can look at its own nose. To ease this at fit time, use
`"paint": "keep"` and `"centre_gaze": true` together in the fit's `face`. Leave the second
setting out for a deliberate near focus. Check the original image, the fitted face and an
off-centre glance under the same light.

- Read each iris from the middle of its own opening. Where both sit towards the nose, slide
  them apart equally in fractions of the opening. This keeps the mean direction across eyes
  of different sizes. Stop at a slight convergence, the nearer centre or half an iris radius.
  Missing measurements and pairs looking to the same side receive no correction.
- The eye material needs a clean white behind the moving iris. An edge read from the dark
  centre left a second rim behind. Fill a wider area in the white's own shade. When white
  shows on only one side, a lid curve through it can cut off the foot of the iris. Use the
  full dark outline only when compact and separate. A joined lash would widen the opening.
- In blind comparisons of six unlit eye crops the forward gaze won all six. The wider fill
  helped five and tied one. The separate outline helped one further pair and tied five.
  Thin arcs remained visible in close views after three trials. Check the edges at full size.
  These comparisons concern the resting eyes. They do not measure eyelid closure or expression.
- The saved face records the two shifts in metres under `paint.rest_offsets`. Original measured
  eye positions still describe the source. Existing fits keep their original behaviour.

Separate gaze direction from the quality of the eye surface. In a set of nine heads with
painted eyes the correction moved eight pairs and left one alone. The six unlit pairs
above were useful for comparing direction. In the lit close views a dark crescent remained
next to an iris. On another head, a patch was large enough to look like a second pupil.
A small preview hid it.

1. Save and reload the fitted figure. Draw the front and both three-quarter views at the
   size you intend to use. In this test the head filled most of a 640 by 640 image.
2. Keep the same lens and lighting. Compare the original fit and the adjusted fit at full
   size. For one comparison check where both eyes point. For another inspect each edge
   for a second outline, a dark patch or a clipped iris. Repeat with a sideways glance
   before relying on the result for movement.
3. Keep the match to the description as a separate question. A blind reviewer preferred
   the intended character in all 36 same-style pairs across three angles. A second crop
   limited to the centre of each front view used a different alternative in the same style.
   The same reviewer preferred the intended character in those twelve pairs too. Glasses
   and facial hair can still identify a character with a damaged eye.

## Count both high and low weight totals

After fitting, add up the weights from deforming bones only. In twelve generated bodies no vertex
exceeded 1.0001 but twelve vertices across three bodies fell below 0.9999. The lowest total was
0.999812. A cutoff applied twice discarded small weights after the head mask blended the neck
into the collar. Filter noise before normalising. Keep every positive weight in the final blend.
The three affected fits then summed to one within a millionth. This small loss has a different
cause from the earlier excess weights on the head.

## Measure unlit paint before fitting

Use an emission material, a standard colour transform and no bounce lighting to read the
paint. We used two Cycles samples to run the flat pass without a display. Keep the model's
colour values in sRGB for comparisons. On twelve upright generated figures we checked that
projection against an independent unlit rasterisation. The measured face origins agreed
within 1.2 mm. Check positions after every change of axes, scale or UV convention.

A thin smile had a gap in one projection. The reader kept 33 samples of a stroke that
spanned 70. Erasing and replacing just that part broke the smile. Growing the mask one sample in
each direction before labelling restored the width to 70, against 71 in the independent view.
Eroding it again before labelling lost a one-pixel line that changed row across the gap. Two other figures had
no painted line, and neither gained one. Those are negative controls. Check more examples
before relying on this for a different style.

Use [link_thin_paint](../../../lib/blender/facepaint.py) before labelling an isolated line.
It can link different strokes one or two samples apart. Restrict it to the mouth region,
keep the original mask, and leave the eye and brow masks alone. With SciPy installed the
measurement looks like this.

```python
import numpy as np
from scipy import ndimage
from lib.blender.facepaint import link_thin_paint

labels, count = ndimage.label(link_thin_paint(ink), structure=np.ones((3, 3), bool))
for index in range(1, count + 1):
    samples = ink & (labels == index)
    if samples.any():
        colour = np.median(pixels[samples], axis=0)
        rows, columns = np.nonzero(samples)
        width = np.ptp(columns) + 1
```

## Colour and age on an existing texture

[portrait_paint.py](../../../lib/blender/portrait_paint.py) works on invented, painted figures.
It accepts a model in the same standing pose and coordinate system as the face measurements.
The age comes from the description. It controls the strength of painted folds. It says
nothing about the age of a person in an image.

1. Read the original colour without scene lighting. Use one RGB image in sRGB, with eight bits
   per channel. Supply a UV pair per vertex, split at every seam, with V increasing upwards.
   Supply the uncentred Blender coordinates in metres and the same face and joints used by
   the fitter. A glTF reader with Y up needs its positions converted first.
2. Sample the model position at the centre of each texel. Keep the tests for skin and the
   marks in model space. They then meet at the edges of texture islands. In the margin outside
   each island, extend the colour difference by three texels to avoid a seam under filtering.
   A texel shared by distinct surfaces is ambiguous. Leave isolated conflicts alone and
   reject extensive overlap. An atlas tiled outside the unit square needs its own pass.
3. Match skin by relative colour and brightness around the head, neck and arms.
   Keep the variation in the original paint. A broad colour match when darkening can avoid
   a pale rim at a hairline. The same match when lightening washed out a blond beard.
   Tighten it for lightening and protect neutral whites. Hair, sleeves and glasses close
   to the colour of the skin can still change. Check those edges at full size.
4. Work in units of eye spacing for the folds. A mouth hidden by hair or positioned by
   estimate supplies no evidence for a smile line. Keep the paint independent of the blink,
   mouth and brow controls. This is a surface treatment. The generator supplies the shape.

```python
from lib.blender.face_brief import finish_settings
from lib.blender.portrait_paint import paint

finish = finish_settings(brief, skin)
new_rgb, coverage = paint(rgb, uv, points, triangles, fit, profile, **finish)
```

The example continues the face measurement above. Keep the same vertex and triangle order
when replacing the image. Compare the UV coordinates as well as the positions. On twelve
models the same index and position buffers came back after export. We checked UVs to
two millionths of a tile. None of the twelve needed an individual numeric override.
A working model with a suitable pose and clear landmarks is still required.

### Check the description independently

Keep a front, three-quarter and profile view under one lens and one set of lights, then
render the opposite side and the back. Shuffle pairs of heads of the same style and angle
beside a short description. Hide their names and labels. Ask which is the weaker match and
which cue made the difference. Decode the answers after review. One independent comparison
preferred the requested head in all 36 pairs but still found weak age and weather cues.
Hair or a hat can give the answer away. Recognition against one alternative cannot establish
a precise age or certify that every part of the description is present.

### Let the colour reach the collar

A fixed cutoff below the jaw left a horizontal line in three open collars. Extend the
match towards the shoulder height in `fit["clothes"]["below"]`. Narrow the mask across
the upper chest and taper it at the bottom. In the unlit views a straight edge across
each neck disappeared, while two closed collars stayed the same in the sample strip.

Check the sides of a wide neckline as well as the centre. Extending just the middle
of the neck left a step at the sides. Blend the full head width into the narrower
neck from the jaw down. Follow the arms up to the shoulder where that joint is known.
The side joints use distances from `centre_x`. Apply each `joints_right` override to
a copy of the left joints before mirroring. Replacing the complete set of joints with
a single wrist measurement skipped the right arm entirely.
Fade the colour with distance from the bones. In a test on exposed arms, stopping at
the elbow left a step of 70 in one eight-bit colour channel. We checked both transitions
on three scales. With no shoulder joint, only the lower arm and hand are covered.
Check bare shoulders, deep necklines and clothing close in colour to the skin by eye.
The mask does not attempt to colour exposed legs or the whole torso.

Check the whole figure after a change to the head. In one test a tan jacket became
olive near the arms. Compare the colour proportions with the fitted clothing samples
in `fit["clothes"]["colours"]` below the jaw. Fade the correction where a sample
explains the colour better than skin. This kept the jacket tan. Identical swatches
cannot distinguish fabric from skin.

A soft edge of painted eyeliner can tint a colour sampled immediately above an eye.
For a kept painted face, set `fit["face"]["lid_colour"] = finish["target"]` before
fitting the new texture. The lid colour follows the new swatch on both sides,
including after a gaze correction. Omit the field for the original sampling behaviour.

We compared two levels of age marks on eight heads. In the blind comparison, stronger
folds and weathering won seven times and tied once. A long line on a short cheek and a
hook at the inner eye were too strong. Taper both ends of a smile line and fade out the
lower fold before the bridge of the nose. A threshold on a wave pattern left scratches
where small freckles were intended. Use soft, separate dots in face coordinates.

## Save an assembled portrait

A fitted body may have part of its face painted out. The rig puts the eyes and other
moving parts back when the character joins the scene. For a reviewer, save a copy
after assembling the face and lighting it. Keep the fitted body for the compiler.

Start a disposable still scene in Blender. Use one unparented camera with a fixed
lens, XYZ rotation and no animation or constraints. Hold the pose throughout the
views. In the example the face looks along negative Y and the head is centred at
`(0, 0, 1.5)`. Adjust the distance to frame it. Start Blender from the toolkit root.
If you opened Blender from the desktop, use the full path to the root in place of
`Path.cwd()` below.

```python
import sys
from math import cos, radians, sin
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path.cwd()))
from lib.blender.portrait_file import save_portrait

centre = Vector((0, 0, 1.5))
views = []
for name, degrees in [("Front", 0), ("Three quarters", 40), ("Profile", 90)]:
    a = radians(degrees)
    location = centre + Vector((sin(a), -cos(a), 0.06))
    rotation = (centre - location).to_track_quat("-Z", "Y").to_euler()
    views.append((name, location, rotation))
save_portrait("portrait.blend", views)
```

The helper changes the open scene. It packs ordinary file textures and binds one
camera per frame starting at the current frame. The first view uses the existing
camera. The others share its lens. An occupied marker track, linked data or an
existing destination stops the export. For a match to a sheet, collect
`camera.location.copy()` and `camera.rotation_euler.copy()` after framing each
still. A live reference can follow the last camera move.

We tried rejecting every scene with a library record. That stopped three exports
on a rented worker before a single file came back. In Blender 5.3.0 even appending
local data left a record with a positive user count. Inspect `library.users_id`
for actual linked data. Exercise both cases with a small local model first.

A packed image can still contain the wrong pixels. On three faces, erasing a
painted feature and adding its moving replacement looked right in memory. After
saving and reopening, the original mark came back under the new one. Blender's
Pack All skipped the already packed file. In Blender 5.3.0 we counted 14,236,
16,697 and 25,446 changed texels. Calling `image.pack()` on each edited file
image before saving preserved every eight-bit texel in all three textures.
The portrait helper does this when `image.is_dirty` is true. It leaves the
original file on disk alone.

Reopen the copy with automatic scripts disabled, out of reach of the inputs.
Step through the markers and check the active camera, lens, face pieces and packed
images. With twelve characters we checked six cameras per file. Compare the
render of each view against its original at full size. The material preview can
differ from the render. This procedure assumes a held pose and ordinary still
textures. It does not collect simulations, movie textures or external caches.

### Keep render destinations separate when delivering scenes

The helper sets `//renders/portrait-` as the prefix for the sequence. Blender
resolves the two slashes from the folder that holds the open scene. Renaming
the Blender files leaves that prefix in place. In a collection of twelve
portraits with six views each, saving the scenes side by side gave 72 frames
only six destinations. Rendering a second scene could overwrite the first.

Put each scene and its settings in their own folder before making the archive.
Open the extracted copies from a fresh directory. In Blender 5.3.0 this gave
the same files 72 distinct destinations without changing a camera or a pixel.

For these still sequences, check the paths before rendering. Run this in a fresh
background Blender process with automatic scripts disabled. Set `collection` to
the extracted directory. Opening a scene replaces the current one. The check
compares paths within the collection and does not check for existing renders.

```python
from pathlib import Path
import bpy

collection = Path("portraits").resolve()
scenes = sorted(collection.rglob("*.blend"))
if not scenes:
    raise ValueError(f"No Blender files under {collection}")

destinations = {}
for path in scenes:
    result = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    if "FINISHED" not in result:
        raise RuntimeError(f"Could not open {path}")
    scene = bpy.context.scene
    for frame in range(scene.frame_start, scene.frame_end + 1, scene.frame_step):
        filename = scene.render.frame_path(frame=frame)
        output = Path(bpy.path.abspath(filename)).resolve()
        if output in destinations:
            raise ValueError(f"{path} frame {frame} shares {output} with {destinations[output]}")
        destinations[output] = (path, frame)
print(len(scenes), "scenes,", len(destinations), "distinct output files")
```

This checks the main output for each frame. Check any compositor file outputs
separately. On a case-insensitive disk keep folder names distinct even when
folded to lower case.

## Check the seam when the head turns

A passing weight total can hide a sharp join. On one high coat, one end of a 2.3 mm edge was
entirely on the neck. Its neighbour was on the spine and shoulder. At a 32 degree turn, edges
on the coat reached 86 times their rest length. Making a smoother transition between copied
weights at the shoulder still leaves this problem if the top of the sleeve is later pinned to
the neck by height.

Try [collar_turn.py](../../../lib/blender/collar_turn.py) on a copy of the fitted body.
`repair(points, edges, weights, neck, width, protected)` takes rest positions in metres, pairs of
vertex indices, one column per deform bone, the neck column index, a distance and a Boolean
mask of vertices to keep fixed. It returns new weights and a mask of the strip it solved.
Use a welded mesh. Separate copies of an edge at a texture seam may move apart.

For a fitted Blender person in Object Mode, call `collar_turn.adjust(person, protected, width=0.062)`
once before posing. Keep the face and any rigid hair attachments fixed in `protected`. The
helper finds large changes in neck weight and measures out from them along the surface. It
spreads the weights of all affected bones inside that strip, giving shorter edges more influence.
A narrow gap between a sleeve and the body cannot carry a weight across it. Non-bone masks
keep their values. Use the existing fit for comparison and inspect the arms and face again.

We tested a 62 mm strip each side of the change, pinning the rigid front of the face.
The table reports the worse of turns 32 degrees each way at a pitch of seven degrees.
For both ends of each edge we required a vertex colour within 0.16 of a clothing sample in
sRGB space and a height up to 425 mm below the eyes. We took the 99.9th percentile of
posed length divided by rest length for edges longer than 2 mm at rest.

| Fit | Before | After | Most edges over four in one turn, before and after |
| --- | ---: | ---: | ---: |
| A | 6.66 | 2.13 | 98 to 2 |
| B | 20.96 | 2.58 | 530 to 0 |
| C | 11.12 | 2.25 | 241 to 0 |
| D | 19.42 | 1.73 | 1,387 to 0 |
| E | 5.68 | 2.06 | 108 to 0 |

All five fits still had weights within 0.0001 of one. The two remaining long edges on A
also stretched with the head straight ahead. A colour test can include hair of the same
shade as a coat. Look at the pictures as well as the numbers. This experiment covers a
standing turn. Test other poses separately. The default fitter is unchanged.
