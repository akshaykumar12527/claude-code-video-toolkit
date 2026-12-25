# Does a hand really hold the handle?

**Observed in Blender 5.3.0 on macOS, Cycles CPU.** A close shot of a hand
taking a ceramic cup needed both a readable silhouette and a steady hold.
A centre line through each finger gave a quick first pose. It missed the
rounded ends of the handle and the change in finger thickness after subdivision.
The smallest finger cleared the handle by 0.0147 scene units even though the
centre line estimate was 0.0075. Adjusting the approach to clear the cup then
put that finger about 0.042 units inside the handle *before* the grasp.
A still at full grip missed the problem.

**Recommended.** Check the approach, closure, lift and hold separately.
Move the open fingers behind the handle before curling them. Once closed,
express the wrist pose in the cup's coordinate system and keep it there
through the lift. Inspect the shot from the render camera too. A thumb can
disappear behind a palm even when the joints are right.

Run this inside Blender with the toolkit root on the Python path. Supply the
object names and the first and last locked frames, both inclusive. Use a deforming mesh
with stable vertex order for the finger and a rigid prop.

```python
import bpy
from lib.blender.contacts import Surface, geometry, relative_drift

def inspect_grip(finger, handle, body, start, contact_start, contact_end, end):
    scene = bpy.context.scene
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        points, _ = geometry(finger, graph)
        grip = Surface(handle, graph).measure(points)
        cup = Surface(body, graph).measure(points)
        matrix = handle.evaluated_get(graph).matrix_world
        if frame == contact_start:
            anchors = [matrix.inverted() @ point for point in points]
        drift = None
        if contact_start <= frame <= contact_end:
            drift = max(relative_drift(matrix, point, anchor)
                        for point, anchor in zip(points, anchors, strict=True))
        print(frame, grip, cup, drift)
```

**Verified.** Run `uv run python -m unittest discover -s tests/python -p test_blender_contacts.py`
with Blender on PATH. The test measures a scaled and mirrored cube, an evaluated subdivision
modifier, a bevelled curve and a landmark on a moving prop. It skips without Blender.

The minimum sampled gap can be close to zero even with a deep crossing.
For a separate rigid patch in a still, [bracket the exit from the prop](contact-bracket.md)
when a face cuts through between vertices. For a worktop or a second obstacle, [check the
fingers at the lowest point](finger-clearance.md). To key a wrist to a moving grip, [fit the controls
first](pose-fit.md). To see which moved first, [look at exact frames](contact-frames.md).

Check depth separately. It estimates inward distance using the nearest face
normal. Open ends, reversed normals and sparse sampling can mislead it.
Drift includes intentional deformation. All three distances use world scene
units. Set tolerances from the size of the contact patch and inspect any
outliers visually. These are diagnostics for a specific shot and supplement
the character checks for grip and tilt.

## Which hand and which side of the thumb?

**Observed, Blender 5.3.0, macOS, 14 December 2026.** A reversed pair of
hands passed the grip test. Mirroring the finger order corrected the hands
but left a thumbnail on the pad. The skin still touched the handle. Rotating
the nail reference around the distal segment corrected the visible error.

**Verified for the grip below.** Use world vectors from the evaluated pose.
Take forward from wrist to middle knuckle, palm towards the pads, across from
little to index knuckle, and nail from the distal segment centre to the centre
of the thumbnail. Use the actor's side. The signed triple product of the
first three directions is negative on the left and positive on the right.
The test assumes the nail faces the index side and away from the palm.
A fully opposed thumb can need a different test.

```python
from lib.blender.contacts import check_hand

scores = check_hand("left", middle - wrist, pad - back, index - little,
                    nail_centre - thumb_centre, contact_normal=handle_normal)
```

Use the outward normal at the contact patch. A fixed world up vector stops
working when the handle tilts. Before closure omit the contact normal.
The independent fixtures in test_blender_contacts.py turn both hands,
swap the knuckles, flip each nail direction separately and reverse the
prop normal. Reject zero length directions. Positive margins say nothing
about the wrist bend or how hard a finger presses into the handle.

**Observed in a 168 frame bake.** Rotating the handle about the upright
axis by eight degrees reduced the starting angle between forearm and palm
from 50.2 to 44.5 degrees. A rigid wrist offset held through a 15 degree
tilt. Maximum sampled drift was below 0.000002 scene units. Thumb skin
penetrated by up to 0.00214 and the nail stayed at least 0.0996 away.
These are measurements for one model. Inspect the shot before setting limits.

A level liquid surface can still spill. In the first pose the low rim fell
0.0135 below the surface. For a circular cup, transform world up into cup
coordinates and solve the plane equation for each surface vertex's height.
Lower the fill as the sip starts. Compare the lowest rim with the highest
liquid point in world coordinates every frame. In this bake the minimum
clearance rose to 0.0037. This approximation ignores waves and acceleration.

## When the wrist folds during a lift

A receiver reached the ear with the palm fixed to its side. In profile, the
forearm met the hand at almost a right angle. Turning the entire receiver
also moved the microphone. A round handle allows a separate adjustment.

Start with the unadjusted world pose for this frame. Supply the wrist as a
Vector, the hand orientation as a Quaternion and two points on the handle
axis. Keep the receiver fixed while turning the wrist and all its fingers.

```python
from math import degrees, radians
from lib.blender.contacts import swivel_grip

wrist, rotation = swivel_grip(wrist, rotation, lower, upper - lower, radians(25))
# Solve the elbow again using the new wrist position.
elbow = solve_elbow(shoulder, wrist)
bend = degrees((wrist - elbow).angle(rotation @ local_hand_forward))
```

Use the rig's own elbow solver and wrist-to-knuckle direction. Inspect the
approach as well as the hold. A changing angle means the fingers slide around
the shaft. For a locked grip, choose one offset before contact and hold it.
Check the finger pads against the evaluated surface, especially near flared
ends. A flat or keyed handle may give no room for this adjustment.

## A fixed wrist can hide a clipped thumb

**Verified on macOS with Blender 5.3.0, 15 December 2026.** The contact suite
builds a moving shaft with a 45 degree flare and two opposed spherical pads.
The initial wrist check passed with zero drift while the thumb crossed the
flare on frame 5. Lowering the thumb onto the straight shaft cleared it.
The index stayed in place. All distances below are in scene units.

| Pad radius | Thumb depth at frame 5 | Corrected depth | Separate slide along shaft |
| --- | --- | --- | --- |
| 0.10 | 0.09994 | 0 | 0.08000 |
| 0.15 | 0.11458 | 0 | 0.08000 |

The tolerance of 0.005 is 5% of the smaller pad radius. It covers the
faceting of the 64 sided shaft and sampled pads. The larger pad centre
sits farther from the slope, so the expected penetration is its radius
minus the perpendicular distance to the slope. The sliding pad stayed on
the shaft with zero depth. A small gap alone passed even the clipped pose.

The embedded variant starts contact with the thumb already inside the
flare. It detects penetration on frames 4 through 6 at both sizes while
maximum drift stays below 0.000001. A drift check alone misses all three
frames. Frame 6 is the last locked frame and frame 7 starts release.

From the toolkit root, run the suite and print the measurements directly
with the second command. Both use factory Blender and synthetic geometry.

```bash
.venv/bin/python -m unittest discover -s tests/python -p test_blender_contacts.py -v
blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P tests/fixtures/blender-contacts/flared_grip.py
```

For a shot with separate finger meshes, supply a rigid handle and a map
such as `pads = {"thumb": thumb, "index": index}`. Set the limits for that
shot. This example uses the fixture timing and tolerance.

```python
import bpy
from lib.blender.contacts import grip_samples

phases = ["approach", "approach", "closure", "closure", "hold", "hold", "release", "release"]
for row in grip_samples(bpy.context, handle, pads, enumerate(phases, 1),
                        contact_start=4, contact_end=6):
    if row["depth"] > 0.005:
        print("penetration", row)
    elif row["drift"] is not None:
        if row["gap"] > 0.005:
            print("missed contact", row)
        elif row["drift"] > 0.005:
            print("possible slip", row)
```

Sample every frame in order. Include first contact and end the interval
on the last locked frame. The helper leaves Blender on each sampled frame.
It measures maximum vertex displacement relative to the handle, so stable
vertex order is essential. Finger flexion can also produce drift. Inspect
the affected patch before calling it slip. Sparse vertices can miss a
crossing between samples and nearest face normals can mislead near seams
or on open meshes. The fixture checks framing and casts camera rays to
both corrected pad centres on frames 4 through 6. This checks visibility
at those points only. Review the full silhouette in the shot.

## Fingers on a single fitted mesh

**Observed on macOS with Blender 5.3.0 at 7ad41e6.** A mug stayed level
while the ring and little fingers cut through its handle. The larger
crossing happened earlier, while the mug was still on the table.
The laptop hid the worst frame in the kitchen closeup.

Use the [kitchen setup](../../../examples/blender-studio/README.md)
to build a checked scene. Run from the toolkit root.

```bash
blender -b --factory-startup --disable-autoexec scratch/studio-kitchen/out/scene.blend \
  --python-exit-code 1 -P examples/blender-studio/mug_contact.py -- mara_body 364 467 468 523
```

The four frame numbers are the first table sample, pickup, first
locked grip and last locked grip. The example prints one CONTACT JSON
row per finger, frame and surface. The mug on the table disappears at
pickup. Measure the carried copy from that frame. Sampling a copy scaled
to zero raises an error. Read pickup from events.json and check the
finger keys before choosing the locked interval. Use separate intervals
for a release or a second pickup.

Inside Blender, use `pads = fitted_fingers(body, "left")` from
`lib.blender.contacts` in place of the pad map above. Omit both contact
limits for the table interval. Depth and gap still apply there. The
helper assigns each vertex to its strongest weight and groups the two
segments of each finger. A palm or other bone can win near the web.
Check the returned names. The example expects five. A vertex count
change fails the check. Reordering the same number of vertices can
still corrupt drift.

The following measurements come from ad512f9, before the seated release changed.

| Scene | Ring finger inside mug body before pickup | Ring finger inside handle from pickup |
| --- | --- | --- |
| Kitchen example | 52.61 mm on frame 454 | 7.55 mm on frame 467 |
| Second fitted hand | 52.73 mm on frame 43 | 7.46 mm on frame 128 |

The first sample over 0.1 mm inside the mug body for the kitchen ring
finger was on frame 367, four frames after put down. Even vertices weighted
only to the palm crossed the wall. Finger curl alone could never
clear them. The 0.1 mm threshold filters numerical noise.
The mug body is a capped cylinder. Depth describes the modelled solid,
including the volume below the drink surface.

In the original kitchen the ring finger was the worst
of three crossing the mug body. The little finger reached 48.02 mm on
frame 405 and the middle finger 29.60 mm on frame 454. The little finger
also registered 14.08 mm on the open handle on frame 376. Near an open
end the nearest normal can report an inward offset beyond the tube radius.
Check the surface before interpreting that number as penetration.

The largest drift was 23.66 mm on frame 504. The thumb produced that
reading while its nearest sample was 83.39 mm from the handle. The mug
tips during the sip. A moving reference and finger flexion can both
change the measured offset. Diagnose slip only on a patch that should
remain in contact.

### Seated release in the kitchen

When the mug occupies the hand's usual place, the hand draws back and
rests its fingers on the near edge. The knuckles stay outside the desk.
Checking the middle fingertip for support keeps the hand in place as the
other arm opens the lid. On the way back to the mug the hand stays a
radius away from the bar until the fingers start to close.

On this fit the closest sampled finger was 5.60 mm from the mug body on
frame 466. The [kitchen regression](../../../tests/fixtures/blender-contacts/kitchen_release.py)
checks the palm and five fingers against the mug body, tabletop, lid and
laptop base on frames 364 through 466. It also checks that the hand stays
near the tabletop halfway through. Recheck that edge position for other
hand sizes and set layouts.

The handle still registered crossings on frames 364, 365 and 466. The
ring finger crossed it throughout the next 57 frames. During the second
fit's 198 sampled frames in hand the ring finger also crossed throughout,
but the middle finger stayed at least 5.94 mm away. Check the gaps as well
as the depths before choosing which fingers to move.

For the second fit use the mug pickup and two sips from
`test_a_mug_is_taken_by_its_handle_drunk_from_and_put_down_level` in
`tests/python/test_blender_spec.py`. Keep its checked scene and pass
`conal_body 25 49 50 246`. A November fit failed the lid and skin checks.
Refitting removed the lid failure but skin stretch still reached 5.47
on frame 148. Treat these numbers as diagnostic evidence only. A curl
adjustment that cleared the first handle left gaps up to 2.15 mm.
Recheck both penetration and separation on each fit.
Applying the same offsets on the fresh second fit increased maximum ring
finger depth from 7.46 to 7.67 mm. Keep any correction specific to the
measured hand until it passes on another one.

### One full size mug through pickup and release

**Verified on macOS with Blender 5.3.0, 15 December 2026.** On d2bdc77
the kitchen switched between a mug attached to the wrist and another on
the table by interpolating their scales. Both appeared at reduced size
between frames. Stepping those keys alone still left a jump. In two
fitted trials the largest change across a switch was 4.59 mm and 3.69
degrees, measured 0.002 frames to either side.

After keying the actor, sample the world pose of the hand mug's
pour pivot halfway between the adjacent keys. This includes any tilt
from a sip. Key the table mug there, using the Euler turn closest to
its resting turn. Keep the original table pose on both surrounding
frames. Switch scale in a single step at the midpoint. This preserves
the wrist animation. The two paths meet, though their speeds can differ.

Run the synthetic pickup and release without a character asset.

```bash
uv run python -m unittest discover -s tests/python -p test_blender_handoff.py -v
```

The test samples both transitions in steps of 1/128 frame, including a
turn across 180 degrees. It also checks the visible pose on either side
of the switch and compares every whole frame with the original. The
[kitchen check](../../../tests/fixtures/blender-contacts/kitchen_release.py)
repeats the switch probes after a source build and reload.

**Observed on two edited fits.** Across four transfers the largest change
fell to 0.0421 mm and 0.037 degrees or less at the same sample spacing.
Moving the probes ten times closer reduced those bounds to 0.0041 mm and
0.0037 degrees. For a small turn use the relative
quaternion and compute `2 * atan2(hypot(q.x, q.y, q.z), abs(q.w))`.
Reading its angle directly rounded these turns to zero.

The original whole frame reports matched on all 799 samples. The gripping
hand cleared the mug and furniture on 2,887 additional fractional samples.
These trials used edited finger poses. The compiler change alone leaves
existing finger intersections and skin stretch for separate work. Recheck
both fits after changing the grip or wrist path.

### Calibrate a fitted grip

**Verified with Blender 5.3.0 on macOS, 15 December 2026.** Refit the
two public kitchen bodies on 9377128. With face checks on, the ring finger
crossed the handle on all 57 sampled hold frames after the first character
picked up the mug and all 198 on the second. The second little finger
crossed on 177. The baseline wrist stayed fixed relative to the grip.

Use the [kitchen calibrations](../../../examples/blender-kitchen/grips.json)
as starting points for those exact actions. Put one object in
`set.mug.grip` as in the [example](../../../examples/blender-kitchen/README.md#test-a-fitted-grip).
The [revised second profile](#separate-the-fingers-during-the-reach) changes the timings and results below.
The experimental option supports a fitted left hand and one pickup and
release in either order. The uncalibrated action remains the default.

* `curl` gives the change in degrees at the base and tip of each named
  finger from the pose one frame after pickup. Zeroes keep that pose while
  changing when the finger closes. Omit a finger to keep its animation.
* `path` sets three offsets in metres in the table mug's axes. Positive X
  goes out along the handle, Y crosses it and Z lifts the fingers.
  `frames.span` controls how long the wrist follows the grip before
  returning to its original path. By default the outward offset ends at
  1.2 times that span. `delay` postpones the outward motion and `retreat` sets the
  time to reach the side offset. `close` and `open` count frames back
  from pickup and forward from release.
* `align_pickup` corrects the position of the reaching hand after the
  elbow turns. Trying to correct the wrist rotation directly raised the
  second pickup's peak wrist speed from 120 to 539 degrees per second
  over frames 35 to 52, sampled eight times per frame.
* `fold` protects the little finger near the desk. Use the same curl
  convention, then `swing` about the bone's local `axis` and `twist` about
  its Y axis in degrees. At `low` metres above the resting mug centre,
  start relaxing the tuck over `lift` metres. Increasing that distance
  from 85 to 107 mm removed a speed peak before release.
* `ring_tip` lists pairs of mug tilt and extra tip curl in degrees.
  The correction interpolates linearly and holds the end values outside
  the range. One fixed curl cleared both switches but crossed the handle
  during 52 whole frames of the second character's sips.
* `free_hand` moves the opposite hand. Each key gives an absolute frame
  followed by X, Y and Z offsets in metres in the wrist target parent's
  axes. Start and end at zero offset. Recheck these keys after retiming.
  The first example needed 12 cm of clearance while rolling the chair in.
  During the sip that hand crossed the mug on frames 489 through 514.
  Moving it 12 cm still caught the rim. A 16 cm offset cleared it.

For the approach, key the hand target's delta location. Leave the wrist
rotation and the original target curves alone. Hold the selected finger poses until
the half frame switch. A linear offset over the half frame on the table
side kept up with the table mug. Easing that last half frame left
crossings between quarter frame probes.

Run the regressions from the toolkit root with Blender on PATH.

```bash
uv run python -m unittest discover -s tests/python -p test_blender_spec.py \
  -k invented_model -k a_mug_is_taken -v
```

The [probe](../../../tests/fixtures/blender-contacts/fitted_grip.py)
applies each calibration in memory to its original checked scene. It
compares the mug and held wrist matrices and the pairs of intersecting
fingers with the originals. Inside an authored carry move it compares
the handle relative to the wrist. It checks all whole frames from the start of
the study, 127 more samples inside each switch interval and eighth frame
angular speeds across the two transitions separately. To repeat the
denser comparison on a saved original with its events.json alongside,
run the following before applying a calibration.

```bash
blender -b --factory-startup --disable-autoexec examples/blender-kitchen/out/scene.blend \
  --python-exit-code 1 -P tests/fixtures/blender-contacts/fitted_grip.py -- --dense
```

| Measurement | Kitchen example | Two sips |
| --- | ---: | ---: |
| Frames checked | 1 to 662 | 25 to 300 |
| Samples including quarter frames and switches | 2,893 | 1,349 |
| Largest sampled ring gap in hand, mm | 0.166 | 0.652 |
| Peak finger speed around pickup before, degrees/s | 717.5 | 816.6 |
| Peak finger speed around pickup after, degrees/s | 437.4 | 792.1 |
| Peak finger speed around release before, degrees/s | 423.4 | 363.8 |
| Peak finger speed around release after, degrees/s | 326.2 | 363.8 |

The gripping hand cleared the handle, mug body, rim, tabletop, lid and
laptop base at those samples. No new finger pair intersected. The gap
is an upper bound on the nearest ring surface distance, sampled from
both surfaces. It cannot prove a firm hold. The hand travels farther
to get around the mug. Its angular speed can stay the same while its
centre moves faster. On the second release, peak wrist travel rose
from 0.726 to 1.387 m/s over frames 245 to 270. Peak forearm rotation
rose from 217 to 321 degrees per second. Inspect the approach in motion.

The probe checks both hands against the mug and the gripping hand
against furniture. It also checks the free hand against the desk and
laptop from frame 420 in the first example, after opening the lid.
It does not check the two hands against each other. The second fit
retains finger overlaps and fails the compiler's skin check. Peak
stretch rose from 5.47 at frame 148 to 5.57 at frame 106, above the
limit of 4. A trial that shifted the resting wrist 75 mm towards the
actor also put the hand 46 mm inside the body. Removing that shift
cleared the body and kept the hand clear of the desk.

### Correct skin stretch after posing

**Blender 5.3.0 on macOS, 15 December 2026.** The original short two sip study
above passed the grip checks but failed the skin check. At frame 106,
228 of 85,809 measured edges stretched beyond four times their rest
length. The ends of the worst edges had different influences from the
shoulder, spine and forearm. Other stretched edges crossed the cuff and
joined the middle and ring fingers. Moving the wrist would move the mug.

Try `"skin_smooth": 20` on the fitted **cast member**. This gives
Blender's Corrective Smooth modifier 20 iterations after the rig has
posed the body. Omit the field or use zero to keep the original surface.
Start with fewer passes and inspect the silhouette. A positive integer
sets the pass count, up to Blender's limit of 32767.

The mask covers the spine and arms, including the waist where the spine
and thighs share weights. It skips vertices with finger weights and
those with more than one percent neck weight. A mask weight below the
strongest bone weight keeps the contact probe's assignment intact.
Applying the same correction to sleeve and palm pinched the wrist at
the cuff. Reducing the palm mask from 0.5 to 0.15 kept more of its width.
Widening the wrist weight blend by hand had increased stretch. Turning
off volume preservation still gave 4.16 at frame 148.

| Two sip study | Original action | Calibrated grip |
| --- | ---: | ---: |
| Compiler stretch before | 5.47 | 5.57 |
| Compiler stretch with 20 passes | 3.75 | 3.86 |
| Chest dent before, degrees | 5.9 | 5.9 |
| Chest dent with 20 passes, degrees | 6.4 | 6.4 |

The compiler uses the 99.9th percentile of eligible edge ratios and
samples the timeline. Individual edges can still stretch farther.
The corrected grip had 76 edges over four at frame 106. Checking all
300 whole frames gave a peak percentile of 3.954 at frame 227.
Sampling every eighth frame from 90 to just before 111 and 215 to just
before 240 gave 3.966 at 227.25. Keep the existing limit of four.

Inspect the result from both sides. A vertex at the back of the raised
arm moved 92 mm at frame 170. The sleeve looks rounder and the chest
dent increased within its eight degree limit. The finger overlaps and
the faster release described above remain. Smoothing adds work to
each mesh evaluation.

Run the original and corrected cases from the toolkit root.

```bash
uv run python -m unittest discover -s tests/python -p test_blender_spec.py \
  -k a_mug_is_taken -k fitted_skin_smoothing -v
```

For a saved two sip scene compiled with the calibrated grip and 20
passes, run the [probe](../../../tests/fixtures/blender-contacts/fitted_grip.py)
with `-- --check-skin --dense`. It switches the modifier off and on
in memory and checks both hands against the mug. It compares the
gripping finger positions at pickup, frames 106, 148 and 170, and release.

### Separate the fingers during the reach

**Blender 5.3.0 on macOS, 15 December 2026.** On the two sip study at
c58c422 the thumb, index and middle fingers crossed each other at frame
106. The rest mesh had no overlaps between complete finger patches.
Counting each whole frame with any overlap once gave 220 from 25 to 300.
There was also a separate index and middle finger crossing at frame 1.

Test the reach as well as the hold. A pose that cleared the handle
and fingers at 106 still crossed between 41 and 43 as the fingers
closed. In the [second profile](../../../examples/blender-kitchen/grips.json)
start closing 20 frames before pickup. Take 16 frames to open again.
The index bends mainly at the tip. Leave the calibrated ring and little
finger poses alone.

* `initial_curl` optionally adjusts the free first frame. Give two
  angles in degrees per calibrated finger, relative to its original
  first pose. Use only if pickup comes first and the approach starts
  later. Subtracting four degrees at the middle finger base left two
  intersecting face pairs. Eight degrees cleared the crossing.
* `frames.release_span` optionally gives the wrist a different time to
  leave the mug. Like `span`, use an integer above four. Allow 1.2 times
  the span in the shot. For a longer withdrawal the outward motion uses
  the average of the two spans so it ends earlier. Keeping the outward
  offset for the full return pushed the thumb into the torso. Removing
  it as quickly as on pickup caught the handle again.

The [probe](../../../tests/fixtures/blender-contacts/fitted_grip.py)
now starts at frame 1 for both examples. For the second it requires
no overlaps between the gripping finger patches and checks wrist travel
from release through the last frame. Run the two source tests above.
For more samples use `-- --dense` on an original action or
`-- --check-skin --dense` on the corrected build.

| Second fit | Previous grip | Revised grip |
| --- | ---: | ---: |
| Whole frames with intersecting fingers, 25 to 300 | 220 | 0 |
| Peak wrist speed at pickup, m/s | 1.207 | 1.113 |
| Peak wrist speed on release, m/s | 1.387 | 0.703 |
| Largest sampled ring gap, mm | 0.652 | 0.652 |
| Compiler stretch with 20 passes | 3.86 | 3.75 |
| Stretch at frame 227.25 | 3.966 | 3.827 |

The second fit had 1,445 samples including the opening frames and both
switches. The first kept its original profile and 2,893 samples. Wrist
travel was measured every eighth frame over 26 to 51 and 245 to 292.
The revised stretch peaked at 3.831 at 227.125 in the two windows above.

These checks cover complete faces assigned to each finger. A web of
skin between fingers can still look pinched. Inspect the wrist seam
and the silhouette in close shots. Check the torso separately too.
Testing the whole gripping hand against triangles outside the arm mask
found crossings on 125 whole frames, down from 136. These include the
partial sip and the resting palm after release. The compiler's palm
and fingertip distance checks skip a carrying hand and missed the
resting palm crossing. A clean finger report alone cannot certify the pose.

## Clear the chest during a sip

At frame 100 the mug disappeared into the shirt on the second fit. The
resting palm crossed it at 300. Moving the wrist forward alone tipped
the mug. Keeping the hand level while the elbow swung back still gave
a fast twist. Guide the elbow and wrist together.

The second [profile](../../../examples/blender-kitchen/grips.json) uses
two optional controls. Both use absolute frames and distances in metres
along the wrist target parent's axes. Refit them after a timing change.

* Each move in `carry` has `forward` pairs of frame and distance along
  negative Y. Start and finish at zero on existing elbow and wrist keys.
  Keep moves separate, in order and at least two frames inside the hold.
  Give `pause` as the stop frame, resume frame and fraction of the turn
  to complete before stopping. The elbow pole and hand orientation
  ease together. The mug keeps its original tilt relative to the hand.
  Pin the boundary handles first. Automatic smoothing changed the mug
  pose even at 246.75 when the last edited interval ended at 242.
* `rest` gives the start and end frames of a sideways move and its
  signed X offset. Begin after the fingers finish opening. The palm
  moves 23 mm outward here and holds that offset through the last frame.

Run the two sip tests with `-k a_mug_is_taken -k fitted_skin_smoothing`
and repeat the dense probe above. On the second fit it tests the gripping
hand, handle, rim and mug body against faces touching a vertex weighted
most strongly to the spine. It compares the original and revised poses
outside the moves and measures the wrist every eighth frame during the hold.

| Second fit | Previous | Guided carry |
| --- | ---: | ---: |
| Peak wrist rotation during hold, degrees per second | 2055 | 427 |
| Peak wrist travel during hold, m/s | 1.739 | 1.733 |
| Compiler stretch with 20 passes | 3.75 | 3.61 |
| Peak stretch in the two eighth frame windows above | 3.831 | 3.350 |

The chest probe found no crossings in 1,445 samples. The other fit
kept its original calibration. The chest check excludes the head.
A separate check of the mesh outside the arms found rim contact at
165 through 174 and mug body contact at 166 through 172 on the head.
The rim should meet the lips. Inspect the cup wall and face separately
before accepting the close shot.

## Keep the rim at the lower lip

The second fit needs two separate checks during the full sip. The rim
crossed the mouth at frame 163. At 169 the mug wall and rim both cut
into the face above the lip. Later the head lifted away from the cup.
Checking the distance to the mouth alone missed the earlier crossing.

Use the optional `sip` entry in the second
[grip profile](../../../examples/blender-kitchen/grips.json).
Its `peak` is the frame of the single sip event inside the gap between
two consecutive carry moves. Each `path` key gives an absolute frame
and offsets in world Y and Z in metres. Start at the end of the first
move and finish at the start of the next one, both at zero offset.
Refit the path for another face, orientation or timing. Matching the
peak alone cannot catch a change to the head motion.

Lowering the cup 13 mm at 169 cleared the face. The hand then follows
the lower lip as the head lifts. Store the original wrist orientations
before moving the target. Restore them at whole frames after the elbow
has moved. Pin the target handles at both ends first. Otherwise a key
at 187 pulls the wrist forward by another 7.47 mm at frame 197.

Repeat the two sip tests and dense checks above. The
[fixture](../../../tests/fixtures/blender-contacts/fitted_grip.py)
checks the hand, handle, wall and rim against the head and the separate
mouth mesh from 160 through 194. On this fit the lower lip uses the
first mouth material. Measure its vertices against the rim from 165
through 185. The largest sampled gap was 0.942 mm at 167.5. Inspect
the profile view too. A small gap is enough for the image and does
not simulate pressure or deformation of the lip.

At eight samples per frame over 162 to 190, peak wrist travel rose from
0.354 to 0.384 m/s and rotation from 101 to 107 degrees per second.
The peaks over the full hold stayed at 1.733 m/s and 427 degrees per
second. Compiler stretch fell from 3.61 to 3.59 with 20 passes.

## Carry a mug into the room

On the first fit the hand cleared the handle but crossed the shirt on
304 of 662 whole frames. Check the walk, the seated hold, the return
from opening the lid and the second lift. The mug leaves the hand at
363 and comes back at 467. This is the opposite order to the two sip
study.

Use the first [profile](../../../examples/blender-kitchen/grips.json)
as `set.mug.grip` with `skin_smooth` set to 11 on the cast member.
The optional `put_down_first` object has three wrist paths and one
optional elbow pole path. Each key gives the absolute frame and XYZ
offset in metres along the target parent's axes. Refit the keys for
another action or character.

* Start `arrival` on the first frame. End at zero on an existing wrist
  key at least two frames before release. Moving the hand forward in
  the character's own axes keeps it clear as the body turns.
* Start `departure` at zero on a wrist key at least two frames after
  pickup. End on the last frame. Check the wrist orientation at whole
  frames and the grip relative to the handle between frames.
* Use `empty` between the withdrawal and the next approach. Leave both
  ends at zero. A sideways move alone caught the desk. A lift of 45 mm
  at 406 helped clear it.
* Give `pole` the same start and end frames as `empty`, both at zero.
  Lowering the elbow reduced the pull on the shirt. Without compensating
  the wrist rotation, the fingers crossed the handle at 401.125.

The compiler's regular skin samples missed the worst pull at 405. It
now includes every whole frame of the empty hand path. With the new
wrist path alone, stretch reached 5.36 and the shirt dent reached 8.2
degrees. Twelve smoothing passes brought stretch down to 3.71 but
increased the dent to 8.4 degrees. The elbow adjustment and eleven
passes brought both below the limits. Check the cuff in the camera too.
A pinched seam can still show at the wrist.

Run the original and corrected walks with Blender on PATH.

```bash
uv run python -m unittest discover -s tests/python -p test_blender_spec.py \
  -k invented_model -k walking_grip -v
```

For the dense probe above use `-- --dense` on the original action and
`-- --check-skin --dense` on the calibrated build. The probe checks
the shirt against the gripping hand and the mug on both fits.
Eighth frame measurements on the first fit gave these peak speeds.

| Frames | Wrist travel before and after, m/s | Rotation before and after, degrees per second |
| --- | ---: | ---: |
| 1 to 356 | 1.430 to 1.429 | 294 to 281 |
| 349 to 379 | 0.961 to 0.961 | 467 to 467 |
| 394 to 417 | 0.183 to 0.192 | 271 to 263 |
| 452 to 482 | 0.956 to 0.956 | 537 to 537 |
| 474 to 662 | 0.717 to 0.745 | 332 to 332 |
