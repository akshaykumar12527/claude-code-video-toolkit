# A wrist can turn without moving its centre

**Verified with Blender 5.3.0 on macOS, 15 December 2026.** A synthetic
forearm twisted 60 degrees in one frame and reversed on the next. The
wrist centre stayed within 0.00001 scene units of its original location
relative to the upper arm. The elbow bend stayed near zero. Measuring
rotation relative to the parent caught both moves at 1798.2 degrees per
second at 30 / 1.001 fps.

Run from the toolkit root with Blender on PATH.

```bash
.venv/bin/python -m unittest discover -s tests/python -p test_blender_joints.py -v
```

The test turns the parent by 30 degrees on each frame and tries rig scales
0.65 and 1.25. A second fault bends the elbow to 75 degrees on frame 3.
The corrected bend advances from 10 to 18 degrees in two degree steps
at 59.94 degrees per second. The fixture uses 45 degrees of bend and
180 degrees per second as limits for that action. A turn from 179 to
negative 179 degrees also measures two degrees.

## Inspect a checked shot

Build the [kitchen example](../../../examples/blender-studio/README.md)
and open its checked scene. Run this in Blender with the toolkit root
on the Python path.

```python
import bpy
from lib.blender.joints import joint_motion

rig = bpy.data.objects["mara_rig"]
rows = joint_motion(bpy.context, rig, ["fore.L", "hand.L"], 467, 523)
for bone in ("fore.L", "hand.L"):
    track = [row for row in rows if row["bone"] == bone]
    peak = max(track[1:], key=lambda row: row["speed_deg_s"])
    for row in track:
        if abs(row["frame"] - peak["frame"]) <= 1:
            print(row)
```

Use the child bone name. Bend is the unsigned angle between the parent
and child axes, zero when straight. Speed measures the shortest change in
relative orientation including twist. The first frame has no preceding
sample. Each later speed covers the interval ending on the named frame.
The helper restores the original frame and subframe.

Check one continuous action at a time. Choose limits from a comparable
accepted motion and inspect both sides of each outlier from the shot camera.
A fast gesture may be intentional. The measurements assume rigid bones
without shear or animated scale. They cannot resolve more than half a
turn between samples or diagnose finger contact. Check the
[grip](grasp-contact.md) separately.

## Check the turn between keys

Two quaternion keys can describe poses only ten degrees apart and still
send the wrist almost all the way around. A quaternion and its negative
give the same pose. Interpolating their components can take different
paths. This matters when editing some of the keys on an existing action.

The synthetic test above uses a ten degree turn at 30 / 1.001 fps.
Both encodings read 299.7 degrees per second at whole frames. Sampling
halfway reveals two steps of 175 degrees for one encoding and two steps
of five degrees for the other. The corresponding speeds are 10489.5
and 299.7 degrees per second. Check the signs in frame order, including
the untouched keys on either side of an edit.

To check the kitchen pickup at quarter frames, use the same rig as above.

```python
rows = joint_motion(bpy.context, rig, "hand.L", 466, 467, subdivisions=4)
print([(r["frame"], r["speed_deg_s"]) for r in rows])
```

This returns five rows from 466 through 467. The second row covers the
first quarter frame. The default of one interval per frame preserves the
original output. Raise the count over a short suspect interval to look
for a faster turn. A narrow spike can still fall between samples.
Compare peaks at the same sampling rate.

## The pickup and sip overlapped

**Observed on the kitchen example at d919bc8.** The pickup reached the
handle on frame 467. The lift continued for 16 frames, but the sip at
`T6_sip+1.5` started on 479. The position check reported zero snap.
The left wrist turned at 539.1 degrees per second on that frame.

Changing the sip to `T6_sip+1.7` lets the lift finish. Recompile both
timings at 24 fps and compare the rows for `hand.L`.

| Frame | Original speed in degrees per second | Later sip |
| --- | --- | --- |
| 478 | 172.9 | 172.9 |
| 479 | 539.1 | 169.0 |
| 480 | 22.9 | 155.2 |

The peak across frames 467 to 523 fell to 322.1 degrees per second on
frame 516. The rebuilt scene passed the camera and body checks. Carried
tilt reached 9.3 degrees and penetration into furniture reached 0.002 m.
The laptop hides most of the wrist in the closeup on frames 478 to 480.
At frame 495 both eyes and the cup still read with the studio example's
Later settings. The cup sits slightly lower. Older benchmark images use
the original timing.

The timing decision used the change in speed across frames 478 through
480 and the end of the lift. No absolute speed limit was set for this
action. The peak on frame 516 is a measurement for comparison. Inspect
frame 495 too, since the mid shot still can hide the cup behind the laptop.
