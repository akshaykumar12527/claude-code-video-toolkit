# Put several animated portraits in one shot

Use [append_portrait](../../../lib/blender/portrait_cast.py) for a disposable Blender 5.3
set. Start with one trusted, self-contained rig per file. Match the rates or set the source step.
Pack its textures. Include all the rig controls and any hair that moves with the face.
Remove the scenery and any spare objects first. The helper brings in every object
except lights and cameras, even objects outside the active view layer.

```python
from math import radians
from lib.blender.portrait_cast import append_portrait, placement

left = append_portrait("speaker.blend", "Speaker")
right = append_portrait("listener.blend", "Listener", delay=2.5)
left.handle.matrix_world = placement((0, -0.10, 1.7), (-0.6, 0, 1.6), yaw=radians(12))
right.handle.matrix_world = placement((0, -0.09, 1.5), (0.6, 0.1, 1.6), yaw=radians(-12))
```

The two triples in each placement are a landmark in the source file and its mark on
the new set. Use world coordinates from one reference pose. A point between the eyes
works for portraits. For a full figure on the ground, use the bottom of the feet. To
match head sizes, set `scale` to the desired width divided by the measured width.

## Keep the rig together

- Save an independent list of the source object names. Blender replaced the names in
  the list assigned to `loaded.objects` with object references. A lookup by the old
  name then failed. The returned `objects` map keeps the names from the file even when
  Blender adds a suffix to the second rig.
- Keep the appended objects in a collection outside the scene tree. Put one instance
  of that collection in the shot. Translating this handle leaves the original
  parenting, rig constraints and local shape drivers intact. Linking the collection to
  the scene too draws the character twice.
- Delay only the new actions. A material shared by two meshes or an action with more
  than one slot must move once. Shift the handles as well as the keys. Test a pose
  between keys with free handles. The delay uses source frames and can be fractional.
  Limit it to directly keyed motion and expressions driven by the pose. Bake other
  animation first. NLA, curve modifiers, sampled curves, simulations, timed materials
  and drivers that read the clock are outside this method. The helper rejects several
  of these cases. It cannot infer the timing dependencies of an arbitrary rig.
- For a reverse view on a one-sided set, turn the figures on their marks. Carrying
  the camera around them put it behind the wall in the first test.

## Stretch a turn into a shot

Set the frame rate of the destination first. The clock uses source frames,
including fractions of frames. A 24 fps action advances by 0.8 source frames
per output frame at 30 fps. For half speed use 0.4. Choose the pose at frame
one with `source_start`. Delay individual figures by a few source frames if
they should react at different times.

```python
from lib.blender.portrait_cast import append_portrait

lead = append_portrait("speaker.blend", "Speaker", source_start=31.5, source_step=0.4)
friend = append_portrait("listener.blend", "Listener", source_start=31.5, source_step=0.4, delay=2.2)
```

At output frame `f`, read the original at
`source_start + (f - 1) * source_step - delay`. This is a linear change of
time with a positive step. To continue the same performance after a cut, start
the next shot at the source time of the first frame after the cut. For a shot
of 30 frames the next start advances by 30 steps. Advancing by 29 repeats a
pose. The helper leaves the output frame range and the original extrapolation
of each curve alone.

For a stretch, take a copy of every key and its two handles before editing
the curve. Map all three times. Keep all three values. Free the handles to
retain their positions when the distance between keys changes. This supports
Bezier, linear and constant interpolation. Check that key times remain distinct
at Blender's precision. Work on a disposable set and discard a failed import.
Verify intermediate poses as well as keyframes, before and after reopening the
shot. Retiming baked movement also stretches the lag at the tips of the hair.
For a new performance at a different speed, measure the hair movement again.

## Check the shot

At a fractional time use `scene.frame_set(int(t), subframe=t-int(t))` for positive
`t`. Project evaluated vertices with the camera projection, inverse camera world
matrix, instance world matrix and evaluated object world matrix, in that order.
Divide by the homogeneous coordinate. Measure the bun, loose tips and lettering as
well as the face. Keep intentional detail crops separate from the wide shot.

For a cut between two treatments of the same rig, keep one performance clock across
the cut. Record the source time of each person after its offset. A viewer can then
pause the finished film and open the nearest comparison pose, even in slow motion.

In a three-person check, the neck angles agreed with the original readings to within
0.005 degrees at all 48 samples per figure, before and after reopening the combined
file. The reference readings were rounded to two decimal places. The test included
a fractional delay. This measures timing and placement. It says nothing about hair
collisions or the quality of the acting. Run the independent regression with
`python -m unittest discover -s tests/python -p test_blender_portrait_cast.py` with
Blender on PATH.

In a separate timing check the source advanced by 0.43 frames per output
frame. Three fitted figures started from 31.2 with delays of 2.8, 5 and 0.
At 120 output frames per figure, the check sampled the neck and head matrices,
the body and every hair piece. The maximum absolute difference in these
matrix entries and source-space vertex coordinates from the original
fractional poses was below 0.0000005, both before and after reopening.
The sample used 33 vertices per mesh. It does not cover every vertex.

## Make the edit portable

Use one scene per shot. Give each scene its own camera and keep the first local
frame at one. Use the same output rate throughout. Add each scene to the master
sequencer in camera mode. For a zero-based list of frame intervals, put a shot
covering `[a, b)` at master frame `a + 1` with a duration of `b - a`. Put the
score at frame one. Open the saved file on the sequencer with the preview visible.

- Check every cut from both sides. Compare the output of the master with the
  same frame rendered directly from the source camera. Cover the moving camera,
  the rig and the evaluated mesh of each moving part. An object transform alone
  misses a changed facial key or a stationary tip.
- Keep the set self-contained. Pack the images and sound. Outlining a title
  left a reference to the original system font in a test. Check all remaining
  text and curve users before removing unused font data from the disposable copy.
  Reopen from another directory with file scripts off and the original assets
  unavailable. Check for linked libraries too.
- Render a mix from the reopened edit. Compare each channel at sample zero,
  confirm gain and measure any lag. A 20 second stereo signal at 48 kHz has
  960,000 samples per channel. One Blender 5.3 mix returned 960,512. The extra
  512 were exactly silent and the start was aligned. Check for silence before
  trimming a tail. A duration difference alone cannot tell you where an error is.
- Use the original score at its verified gain for encoding. Decode the finished
  file, measure the start, duration and channel alignment again and watch the
  final cut with sound.
