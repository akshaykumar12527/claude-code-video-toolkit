# Verify which frames the flicker check read

An empty list of flashes can mean the decoder delivered no pictures. In one
test a missing file, an invalid MP4 and a six-frame movie supplied for a
twelve-frame shot all produced the same clean report as the complete movie.

## Use the film's frame numbers

The [render command](../../../tools/blender_render.py) reads the camera tracks
in `still_points.json` and the pictures from the encoded video. Each track
has an inclusive frame range. The first decoded image of a clip can be at
frame 31 of a film. For a shot at frames 31 to 42, pass 31 with the twelve
frame clip or 1 with the complete film. Both checks need the picture at 42.
The first and last frames provide neighbours for the ten interior frames.

The decoder passes through the pictures it receives. Filling time gaps with
copies could let a short sequence reach the expected count. A control kept
the original first and last timestamps but dropped six pictures from the
middle. Only six came through. Check the timestamps and the actual order of
the [poses at cuts](held-playback.md) separately. A file with an extra copy
in place of a lost picture can still have the expected frame count.

## Stop at the last neighbour

When checking a shot inside a longer movie, ask FFmpeg for at most
`last - first + 1` pictures. Here `first` is the frame number at the
start of the file. Count the lead in and the final neighbour. Read
the pipe to the end and check the return code. This limits the output.
It does not check the rest of the film for damage.

Closing the pipe after reading a picture beyond the requested shot
made FFmpeg report a broken pipe. The reader also missed the exit
status on that path. On three 48-frame turns we measured a shot at
frames 34 to 47 in clips starting at frame 31. Limiting the output
to 17 pictures kept all twelve samples in each clip and removed the
write errors.

## Include the loop boundary

The last frame of a loop can have a flash that only shows on replay.
For a silent 144-frame loop, make a temporary file with two passes.
Use a new output path and check that it decodes to 288 frames.

```bash
ffmpeg -nostdin -v error -n -stream_loop 1 -i loop.mp4 -map 0:v:0 -c copy twice.mp4
ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames twice.mp4
```

With the first picture at 0, request frames 0 through 145. Place
tracks on 1 through 144 inclusive. Frame 143 now has frame 0 of the
next cycle as its right neighbour. Frame 144 repeats the first picture
with frame 143 as its left neighbour. Wrap the tracking coordinates as
well as the pictures. For an animated camera, use a real point on the
surface and check its projection at those three times.

A test at 1080 by 1620 used 132 stationary samples on lettering and a
backdrop. Both readers recorded 19,008 samples. The bounded read
finished without the pipe errors. Checking both passes in full gave
37,752 samples on 286 interior frames. Many of those triples repeat.
Measure the motion separately. A title can hold perfectly steady over
a jump in the moving cast.

## Read the report

- A missing track, a missing video, a decode failure or an incomplete frame
  range fails the check. Look for `flicker_error` in `render_checks.json`.
  The failure replaces an earlier successful report. The sound timing check
  uses the same decoder and records a read failure under `hit_error`.
- Check `flicker_coverage` for each requested shot. It records the frame range,
  the number of frames with at least one measured point and the total samples.
  Five points on one frame count as five samples and one measured frame.
- A close-up can fill the frame without exposing a single patch of wall.
  Zero samples on a fully decoded shot means the surface check was skipped.
  A skip alone does not fail the render. Inspect the shot separately. The
  same applies when a deliberate change of light excludes all eligible points.
- With a moving camera, track one physical point on the set across three
  consecutive pictures. It needs a clear patch in all three. Exclude points
  behind an actor, a title or a moving shadow. Discard triples that cross a
  cut. A constant screen coordinate can slide across a pattern and give
  a false flash. See [the camera measurements](../../../lib/blender/cameras.py).

Run `uv run python -m unittest discover -s tests/python -p test_blender_flicker.py -v`.
Install FFmpeg for the missing-picture test. The tests run without Blender.

## Find a patch between the cheek and the shoulder

For a custom camera rig, a single outline around each figure can hide a
patch of wall that the camera can still see. Inspect the close-ups with
no samples. If the set is visible through a gap, test the projected faces
of the figure. The standard [camera check](../../../lib/blender/cameras.py)
already uses scene rays. Keep using that where it can see the full set.

The optional [backdrop mask](../../../lib/blender/backdrop_mask.py) takes
two arrays per occluder. Use the evaluated mesh at the current pose.
For a collection instance include the instance transform. For a curve,
a title or a thick line, supply the triangles that the camera actually
sees. Work with a rectilinear camera. Clip faces against the near plane
before projecting if they could cross it.

```python
import numpy as np
from lib.blender.backdrop_mask import uncovered

# The same wall samples in the same order on every frame.
# xy and probes use a unit rectangle with the origin at top left.
# Each faces array has one row of three vertex indices per triangle.
valid = uncovered(probes, [(xy, faces)], margin=0.019)
```

Choose the margin for the size of the image. Include at least the radius
of the measurement, pixel rounding and filtering, on both axes. At 1920
by 1080 a margin of 0.019 protects over 36 pixels horizontally and 20
vertically. Omit samples near the edge of the actual wall as well. If the
projection starts at bottom left, use `1 - y` on all the projected points.

For every group of three consecutive frames in one shot, intersect the
three masks by **wall point**, with a fresh projection at each frame.
If one point is hidden in any of the three pictures, leave it out. The
row for a wall listed first in `objects` uses object index zero.

```python
# Each argument holds (projected points, clear mask) for one frame.
def wall_rows(frame, previous, current, following):
    a, b, c = previous, current, following
    for i in np.flatnonzero(a[1] & b[1] & c[1]):
        yield [frame, 0, *b[0][i].tolist(), *a[0][i].tolist(), *c[0][i].tolist()]
```

For each face the helper widens its projected rectangle by the margin.
Four signed corners per rectangle and two cumulative sums give a mask
on a 512 by 512 grid. Every touched cell counts as covered. Long thin
triangles can exclude more wall than necessary. All supplied faces count
as opaque and in front of the set. This leaves lighting changes, moving
shadows, motion blur, displacement and defocus to check separately.

Run `uv run python -m unittest discover -s tests/python -p test_blender_backdrop_mask.py -v`.

### Check a missed flash

A test covered five shots on three figures. Checking one outline per
mesh left 21 of the 110 interior frames without samples. Checking the
face rectangles gave at least 32 points on each interior frame. We
compared 4,204 projected positions with a direct test of the rectangles
before keeping the new tracks.

In the complete 600-frame film we retained the earlier 16,625 samples
and filled only the 21 gaps. That added 672 samples. All 572 frames
with neighbours in the same shot now had coverage. The other 28 were
the ends of the 14 shots.

For a positive control we changed a 10 by 10 patch to white in seven
decoded pictures, each in a gap. The old tracks missed all seven. The
new ones found all seven. Leave at least two ordinary pictures between
flashes for an exact count. In the first trial the two flashes that
were two frames apart also made the darker frame between them count.
The check looks for a jump in either direction.
