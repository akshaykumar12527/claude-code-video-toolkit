# Keep the same framing across a portrait comparison

If the camera moves back for a tall bun, the face gets smaller too. Fit the camera
once for the original, the bare scalp and all the replacements. Keep the target,
lens, rotations and distance fixed as you switch versions. The slider can then
cross the eyes without the eyes changing position.

## Choose the points and views

Use the evaluated world coordinates in each version. Include the chin, ears, the
old hair patch and the tips of every new lock. For a moving comparison include
the poses you plan to show. A selection of poses only bounds those samples.
Leave out objects that can leave the frame, such as a shoulder in a close-up.
If you use [collection instances](portrait-cast.md), apply the instance matrix
as well as the object's evaluated world matrix.

Pick one target. The midpoint between the minimum and maximum along each world
axis is a useful starting place. Move the target for composition before fitting
the distance. Use a perspective camera without a parent, constraints or scale.
The projection needs the actual delivery dimensions and pixel aspect.

```python
import bpy
import numpy as np
from mathutils import Matrix, Vector
from lib.blender.portrait_frame import common_distance

# points is an N by 3 NumPy array with the combined world coordinates.
target = 0.5 * (points.min(axis=0) + points.max(axis=0))
directions = [(0, -1, 0.08), (1, -1, 0.1), (1, 0, 0.08), (0, 1, 0.08)]
rotations = [np.asarray((-Vector(v)).to_track_quat("-Z", "Y").to_matrix()) for v in directions]
scene = bpy.context.scene
camera = scene.camera
render = scene.render
graph = bpy.context.evaluated_depsgraph_get()
projection = camera.calc_matrix_camera(
    graph, x=render.resolution_x, y=render.resolution_y,
    scale_x=render.pixel_aspect_x, scale_y=render.pixel_aspect_y,
)
clip = camera.data.clip_start, camera.data.clip_end
distance = common_distance(points, target, rotations, projection, clip=clip, margin=0.045)
for rotation in rotations:
    pose = Matrix(rotation.tolist()).to_4x4()
    pose.translation = Vector(target + rotation[:, 2] * distance)
    camera.matrix_world = pose
    bpy.context.view_layer.update()
    # Check and save this view of each version before moving to the next.
```

[The solver](../../../lib/blender/portrait_frame.py) uses a fraction of the full
image width on the left and right and of the full height at the top and bottom.
An edge close to the camera needs more room than the same edge near the back.
In camera axes with the origin at the target, a point at height `y` and depth
coordinate `z` has projected height `p11 * y / (distance - z) - p12` for a
standard Blender lens. Both signs of the height and both sides of the width
give a minimum distance. Keep the largest across all points and views. Check
the near and far planes for every view and for the target. An extreme shift
can put the target outside the requested margins at every distance.

## Check the registration

Project the points again using the actual camera matrices after placement.
Allow for Blender's precision. Leave a small reserve inside the clipping range
and round a minimum distance up only if the far plane still clears the set.
Look for occlusion, including the wall behind the camera when turning all the
way around a one-sided set. The bounds cover the points supplied. Hair width
from a shader, motion blur, cropping and lens effects can extend beyond them.

Compare fixed facial landmarks on both sides of the split at the same pose.
Keep lighting, seed and colour management unchanged. If a fitting step changed
the neck weights, use the same weights throughout. For a view of the old hair
on that rig, restore every original vertex and shape key after fitting. Verify
the restored arrays before rendering. Label a mask as the selected area.
Smoothing the seam can also change the surrounding points.

A check in Blender 5.3 used three figures, six angles and between 439,782
and 820,310 world points per figure. For each of the three figures the smallest
margin over all angles was within 0.000001 of 0.045 at 768 by 768, 1920 by
1080 and 1080 by 1920. At square resolution the rounded field sizes reproduced
all 18 camera matrices from an independent fit. The 777, 1,583 and 658 selected
points near the eyes and mouth kept their world positions across versions at
the reference pose. To exercise the geometry without a Blender installation,
run `python -m unittest discover -s tests/python -p test_blender_portrait_frame.py`.

## Place lettering behind a portrait

Drawing a title on the same plane as the faces can cut through a head.
Move it behind the cast and keep its place in the picture by moving it
along the rays from the lens. With a perspective camera, a point further
away needs a larger sideways offset. This also applies to the width of
a word and the control points of a curve.

Use the camera and projection above. Coordinates run from the bottom
left of the full frame. For an image with its origin at the top left,
the centre of pixel `(i, j)` is `((i + 0.5) / width, 1 - (j + 0.5) / height)`.
Depth is distance along the camera's forward axis. Points on the same
front-facing card share a depth even though the corners are further
from the lens than the centre.

```python
from lib.blender.portrait_frame import camera_points, frame_bounds

# Place two ends of a rule and one raised point between them.
uv = [[0.10, 0.92], [0.20, 0.94], [0.30, 0.92]]
depth = [8.0, 7.9, 8.0]
local = camera_points(uv, depth, projection, clip=clip)
world = [camera.matrix_world @ Vector(row) for row in local]
```

For a flat word, place the left and right ends at one depth. Use the
distance between them as the width. Align the middle of the visible
letters with the midpoint. The object's origin may lie on the baseline.
After setting the position, scale and bevel, measure the evaluated mesh.
For example, use the following on a text object linked to the scene.

```python
def letter_bounds(obj):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    current = obj.evaluated_get(graph)
    to_camera = camera.matrix_world.inverted() @ current.matrix_world
    mesh = current.to_mesh()
    try:
        coords = np.empty(3 * len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        m = np.asarray(to_camera)
        points = coords.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        return frame_bounds(points, projection, clip=clip)
    finally:
        current.to_mesh_clear()
```

The result gives left, bottom, right and top. Values below zero or above
one show how much falls outside the picture. Both helpers check near and
far clipping. They need a perspective camera without scale or shear.
Repeat the projection calculation after a change to the lens, shift,
aspect or format. For instanced geometry include the instance transform.

In a 3000 by 4500 print, four title anchors and 840 curve points sat
about five scene units behind the reference plane, which was 22.63 units
from the camera. Moving them straight back displaced one point by 378
pixels. Following the rays put all 844 within 0.002 pixels of their marks
in Blender. An independent projection with `world_to_camera_view` also
checked 200 points in each of six camera setups, including a shifted
lens and non-square pixels.

A clear border around every object still let one person hide another's
mouth. A second pose hid the length of a ponytail behind the neck.
Compare the silhouettes as well as the numbers. For a print with
outlined type, [pack and reopen the scene](portrait-cast.md#make-the-edit-portable)
and compare a second print at delivery size. In this example the three
hair bounds and ten lettering and curve bounds held on reopening.
The average absolute channel difference was 0.0011 on a scale of 0 to 255.

For moving type, [animate an ornament behind the cast](moving-type.md) and
check the evaluated curves throughout the shot.

## Restore a saved camera from rows

Store which matrix you measured. A world transform puts the camera in
the scene. A view matrix goes the other way and needs inverting before
placement. A projection matrix also depends on the lens, sensor, shift,
clipping and output settings. Check it separately.

For a free camera, save the rows from its evaluated world transform.
Here `source` is the camera to copy. Use an unparented destination
`camera` without animation, constraints or a parent inverse.

Construct a `mathutils.Matrix` when reading those rows back. Passing
a nested list straight to `camera.matrix_world` in Blender 5.3.0
transposed the rotation and lost the translation in all nine trials
across three cameras and three figures. The lens still matched. Wrapping the same rows in a matrix
restored all nine world transforms within 0.00000013 per entry.

```python
import bpy
import numpy as np
from mathutils import Matrix

graph = bpy.context.evaluated_depsgraph_get()
rows = [list(row) for row in source.evaluated_get(graph).matrix_world]

# On the destination camera, before setting keys
camera.matrix_world = Matrix(rows)
bpy.context.view_layer.update()
graph = bpy.context.evaluated_depsgraph_get()
actual = camera.evaluated_get(graph).matrix_world
np.testing.assert_allclose(np.asarray(actual), rows, rtol=0, atol=2e-6)
```

For a camera that tracks a moving target at a constant offset,
key the location each frame and keep the rotation fixed.
Choose how the location changes between keys. Save, reopen and
check every frame again. Include the first
and last frames, the current playhead and the active camera. Markers
bound to cameras can change the active view during playback.

On three 213-frame walks, each scene had two fixed views and one that
followed the hair. Reopening all three scenes gave 1,917 checks of
the world and projection matrices. The largest absolute difference
in any entry was below 0.00000012. Rendering frames 1, 92 and 213
again gave 27 pictures. Compared with the original 480 pixel
square renders, the largest mean absolute RGB difference was 0.451 on
the 0 to 255 scale. Projections can still match while materials
or lights change. Check the pictures too.

## Measure both versions before rendering either

In a comparison of 48 pairs, 47 gave the same camera distance when
framed independently. On the last pair, long hair needed a field
6.999936 skull half widths across with one finish and 7.004630 with
the other. Rounding up to tenths gave 7.0 and 7.1. Both versions kept
the promised border. The face changed size across the split.

A turn can have six still angles at the first pose and just one view
for the rest. There is no need to fit an angle you never show, or
keep every vertex of every pose in memory. Give `comparison_range`
one pair of world points and rotations per pose. It takes the highest
minimum and lowest maximum across all versions, including the limits
on the depth. Use a single world target and one projection throughout.

```python
from lib.blender.portrait_frame import comparison_range

# Each take yields one array of world coordinates per frame.
# all_views includes the turn camera as well as the six still cameras.
def samples(takes, all_views, turn_view):
    for take in takes:
        for i, world_points in enumerate(take):
            yield world_points, all_views if i == 0 else [turn_view]

low, high = comparison_range(
    samples(takes, all_views, turn_view), target, projection, clip=clip
)
```

Use the camera rotations and projection convention above. Choose a
distance between the two bounds. A rounded distance can exceed the
far limit even when the exact minimum fits. Leave a small reserve and
check the final projection again. If each take needs a different scene,
keep ordinary numbers and arrays between loads. Loading a new scene
discards references to the previous one. Recheck the timing and fixed
landmarks when reloading the measured takes.

A Blender 5.3 check used two long cuts per head on three people, with
48 frames per turn and 145,777,248 vertex samples in total. The first
pose used seven views. The remaining poses each used the turn camera.
The minimum fields agreed with an independent fit within 0.000004
skull half widths. After applying the same minimum field and rounding
once per head, all 21 camera positions matched within 0.002 mm on each
axis in scenes using metres. Checking the saved pairs across the full
set found 48 matches for the turn camera after the one retake.

## Follow a moving detail

The front and oblique views of a turn both hid the braid where
it crossed the shoulder. Keep those views to see the action. Add a
rear camera that follows the ties. Track the middle of the two bands
and check the whole length, including the tips that stick out beyond
the lower band. A visible tip and a hidden root can both be in frame.

Use one orientation. Sample the target every frame, smooth its path
and fit one distance to all the moving geometry. On three people, fitting
each pose separately would have varied the distance by 19%, 23% and
27% from the closest positions. A
distance that works for the widest pose can also put a narrow pose
beyond the far plane. For example, take a centred lens with both
projection coefficients equal to two, zero margin and clipping from
0.1 to 10.1. A point eight units behind the target permits at most
2.1 units of camera distance. A later point 1.5 units to one side of
the target needs at least three. These poses fit individually. They
have no common distance.

The following uses the camera, projection and clip range from the first
example. Supply a function `pieces(frame)` that sets the frame and
returns four arrays of evaluated world coordinates. The first two are
the upper and lower bands, each with a symmetric mesh. The others are
the locks and fine strands. Each array has one XYZ row per vertex.

```python
from math import cos, radians, sin

import bpy
import numpy as np
from mathutils import Vector
from lib.blender.portrait_frame import smooth_targets, tracking_range

# The camera looks towards the target along its negative Z axis.
yaw, pitch = radians(132), radians(4)
direction = Vector((-sin(yaw) * cos(pitch), -cos(yaw) * cos(pitch), sin(pitch)))
rotation = (-direction).to_track_quat("-Z", "Y").to_matrix()
frames = range(scene.frame_start, scene.frame_end + 1)
aims = []
for frame in frames:
    upper, lower, *_ = pieces(frame)
    aims.append(0.48 * upper.mean(axis=0) + 0.52 * lower.mean(axis=0))

targets = smooth_targets(aims)
clouds = (np.vstack(tuple(pieces(frame))) for frame in frames)
minimum, maximum = tracking_range(
    clouds, targets, rotation, projection, clip=clip, margin=0.063
)
distance = minimum + 0.001
if distance >= maximum:
    raise ValueError("Check clipping before rounding the distance")
for frame, target in zip(frames, targets):
    scene.frame_set(frame)
    pose = rotation.to_4x4()
    pose.translation = Vector(target) + distance * rotation.col[2]
    camera.matrix_world = pose
    bpy.context.view_layer.update()
    # Check and render this frame, or key the transform on an unanimated camera.
```

The example reads the mesh twice so it can keep just one pose in
memory during the fit. Use the same Blender evaluation and timing on
both passes. If computing the target is cheap, skip the rest of the
geometry on the first pass. Do the smoothing on each shot separately.
The weights are 1, 2, 3, 4, 3, 2, 1 divided by 16. The filter looks
three samples ahead and repeats the end positions when a neighbour
is missing. This can move the endpoints. Pass the original targets
directly to `tracking_range` for exact alignment.

For three people at different scales, divide both bounds of each
range by the corresponding skull half width. Intersect the three
ranges and choose one distance inside the overlap. Multiply it by
each person's half width for the actual camera. Reproject the world
points after placing each camera. Check the near and far planes, the
edges and the visibility of the detail separately.

Three 213 frame actions in Blender 5.3 used a rear view at 132 degrees
with a 68 mm lens. The new targets agreed with all 639 positions from
the original shot plans. The same distance of 8.99 skull half widths
kept all four meshes at least 6.30% inside the image. Smoothing reduced
the root mean square of the second differences of the target positions
by 31% to 34% across the three actions.

Check the sight lines too. From each camera, cast a ray to the centre
of each band. Stop the ray at that centre. Test the evaluated body
including clothes, in its own local space. The front view hit the
body on all 1,278 rays. The view from 21 degrees hit on 1,274. The
rear camera hit on none. This checks only the centres against one
occluding mesh. Hair, other scenery and surface shading can still
obscure a tie. Inspect the pictures.

Run `python -m unittest discover -s tests/python -p test_blender_portrait_track.py`
for the smoothing, shifted lens, changing point counts and clipping checks.

## Turn a portrait freely

A ponytail ran out of the side of a viewer that had room for the head from
the front. In the same viewer a moustache on its own occupied only a few
pixels. A fixed list of camera angles cannot bound every view the reader
can choose. A point can cross a frame edge during a turn even when
both end views fit.

Use `common_distance` for known views. For a free orbit, replace the call
in the example above with the following.

```python
from lib.blender.portrait_frame import orbit_distance

distance = orbit_distance(points, target, projection, clip=clip, margin=0.045)
```

At the fitted distance you can rotate the camera about the same target
without changing the distance as you drag. Include the whole portrait
area you want to keep. To inspect just the hair, collect the vertices of
the visible pieces again, move the target to the middle of those bounds
and refit. Reset any manual pan or zoom when the target changes. To reveal
the bare scalp, use the same camera as the complete head and keep the
replacement skin colour. In one test hiding the locks also removed that
colour and revealed parts of the old painted hair.

The most distant point from the target traces a sphere of radius `r`.
For a frame edge the lower bound on distance is a dot product of the
point in camera coordinates and a vector `(slope_x, slope_y, 1)`. The
largest possible value is `r` times the length of that vector. Use the
largest of the four results and leave room for the near and far planes
at both ends of a diameter. This includes rolled views. The extra space
can be substantial for a portrait with a limited turn. A fresh crop,
another aspect ratio, a zoom or a different lens can all change the bounds.

For a simple check, use a projection with both focal coefficients equal to
two, zero shift and zero margin. Put one point one unit to the right of
the target. A front view and a side view both fit at distance two with
ample clipping range. A rotation between them takes the point out of frame.
The whole orbit needs a distance of at least the square root of five.

A check with three different heads covered 48 portraits and 45 separate
hair pieces or groups. Each had 216 views from 36 compass points and six
elevations. Projecting the vertices of each convex hull through independent
camera matrices gave at least 4.54% clearance for the selected face and
hair points together, and 7.42% for the isolated pieces. The test excluded
shoulders and let the viewer crop in after the initial fit.

## Send a pose to a local 3D viewer

When a strap, braid or sleeve passes behind a shoulder, a screen grab can
hide the gap. Turn the pose by hand. The [orbit exporter](../../../lib/blender/portrait_orbit.py)
writes a clay study to one HTML file with a second colour for the detail.
Use a fresh filename and explicit mesh objects from the active view layer.
Run this in Blender with the repository root on the Python path. In this
example `result` comes from [fitting a hairstyle](fitted-hairstyles.md).

```python
from pathlib import Path
import bpy
from lib.blender.portrait_orbit import save_orbit

bpy.context.scene.frame_set(42)
error = save_orbit(Path("scratch") / "pose.html", [result.body], detail=result.objects)
print("Maximum change in scene units", error)
```

Open the file offline in a browser with WebGL 2 and gzip decompression.
Drag or use the arrow keys to turn, move the light across an edge and
choose **Detail** to check the piece in isolation. Zooming in on a full
figure can put the shoulder outside the frame. Use **Pan** to bring it
back. Reset returns the current selection to its starting view. Omitting
the detail group gives a single view.

**Treat the file like the model.** It contains recoverable geometry,
including meshes you have hidden only for rendering. Show and enable
every selected object in the active view layer first. A disabled object
can return its rest geometry when you ask for the evaluated mesh. This
export rejects invisible and unevaluated objects. By default it exports the
current pose. It omits rigs, textures and materials. Use ordinary mesh
objects. Separate instances and geometry supplied only at
render time are outside this export. The smooth vertex normals can differ
from a shaded render. Check the original scene for measurements and for
parts whose outlines depend on transparency.

### Watch a short action from any angle

Use two inclusive integer frames to study a moving part. The viewer
starts paused. Drag the frame slider while looking along the shoulder,
then play at half speed. Switch between the complete figure and the
detail without losing your place.

```python
error = save_orbit(
    Path("scratch") / "turn.html", [result.body], detail=result.objects,
    first=47, last=63,
)
```

The exporter samples the evaluated viewport at each whole frame, then
restores the original frame and subframe. It uses the scene frame rate
divided by its time base. Each object needs a constant number of used
vertices and triangles. Visibility must hold through the clip. Bake
any simulations first. The file contains all the poses. Keep the range
short and select just the parts you need. Positions and normals alone
take nine bytes per vertex per pose when decoded. Blender needs extra
memory to collect and compress them.

Fit the camera across all the poses. A separate fit per frame can make a
still figure appear to drift when an arm moves. Use one position grid
for the whole clip and store changes between successive samples. Check
a movement that crosses the entire grid in each direction. The signed
difference can wrap even when both positions fit.

Check triangle indices too. A quad can change diagonal as it bends.
The exporter records each change against the first frame so the viewer
can seek backwards or skip frames. A control that changed diagonals
and reversed normals exercised both cases in the same clip.

Start playback on the first animation callback. A callback timestamp
can be earlier than the click that started it. Subtracting the click
time produced a negative frame on replay in a separate viewer. Test a
second play from the end, then seek back to the start.

In three 17-frame actions, each with 211,000 to 245,000 vertices, the
largest position change after packing was under 0.023 mm in scenes
using metres. Compare the coordinates, normals and triangles with the
evaluated meshes. Then read those buffers back from WebGL after seeking.
We checked every frame in Chromium, Firefox and WebKit. The same three
browsers also opened the single poses.

### Pack a small pose without moving a part

Use one origin and scale for the base and detail. For this exporter each
position has three signed 16 bit coordinates. Normals use three signed
bytes. Store successive differences between triangle indices, including
the first difference from zero. Add them back in order and check each
index against the vertex count. Compress the arrays together. There are
no model names, absolute locations or paths in the payload.

Use object identity to check the selection against the active view layer.
Two cast members from different files can have the same object name.
A name lookup can reject a valid selection.

Test the projected size of each layer again after rounding. In a control,
one very small triangle rounded to a line with a nonzero bounding radius.
A check of the box alone accepted the invisible piece. The exporter now
requires a triangle with area in every object. Individual thin triangles
can still disappear. Export a small selection separately for a closer look.

For a family of cuts, sharing a base can save space. A separate colour
viewer reused three heads across 48 styles. First check triangle order,
coordinates and vertex colours at the same pose. Keep each style's scalp
tint with its pieces. When hiding all the hair switch to the bare scalp's
tint. Hiding only the strands revealed old painted hair in one test. Cache
a few recent pieces and check the requested style again before displaying
the result of a slow load.

### Check the controls as well as the file

Three posed figures in Blender 5.3 each had about 196,000 vertices. The
largest position change in the packed meshes was under 0.022 mm in scenes
using metres. The three files opened from disk and the layers, zoom, light,
pan, drag and keyboard controls worked in Chromium, WebKit and Firefox.

A Firefox test with touch enabled sent mouse input without the expected
pointer drag. Listen for both, and let one source claim the drag until
release. Check the angle after an actual drag. A 100 pixel horizontal drag
in this viewer should turn the model by 52 degrees. A test that checks
only for a change would miss double movement. Dragging up 50 pixels
should reduce the pitch by 26 degrees. The near side should follow the
pointer on both axes. With pan selected, the angles should stay fixed.

Run `uv run python -m unittest discover -s tests/python -p test_blender_portrait_orbit.py -v`.
The evaluated pose test needs Blender on the path.

### Save a still without sending the mesh

Use **Save PNG** to keep the current view with a transparent background.
Playing an action? The button pauses it on the selected frame and adds
the frame number to the filename. Selecting **Detail** saves just that
part. Set the angle, light and zoom before saving. The PNG uses the
current canvas size, up to 2,048 pixels on the longer side. The picture
can still identify its subject. Check it before sharing.

Fine strands and other narrow triangles can fall between pixel centres.
The [viewer](../../../lib/blender/portrait_orbit.html) draws the same
pose four times with different offsets inside one pixel. Add twice the
offset in pixels divided by the image dimensions to the camera offset.
In clip space that translation scales with the fourth coordinate. A
fixed translation before perspective division would shift the near
side more than the far side. For a viewer that can identify the
materials, [inspect individual strands](inspect-strands.md) with
separate control over the normals and the sampling positions.

Read the pixels immediately after each draw and restore the centre
view. WebGL starts at the bottom left. Flip the rows for the PNG. The
samples cover transparent black with opaque triangles, so sum the RGB
and alpha values together. Divide the summed colour by the summed
alpha when writing straight colour. Keep fully transparent pixels
zero. Otherwise an edge that looks good on the viewer's dark ground
can show a dark line when laid over a pale page.

For translucent geometry, [check the edge on black and white](inspect-strands.md#check-a-transparent-edge-on-black-and-white).
A feathered brow needs its own alpha in the coverage calculation.

A test on three figures saved the complete pose and the isolated piece
from a still and a moving study in Chromium, WebKit and Firefox. Compare
the pixels in the opaque interior with the live view. A fractional CSS
position can add a row to a screenshot. Keep the keyboard focus in the
same place when checking the corners. The [browser tests](../../../tests/python/test_blender_viewers.py)
use a flat quad to check the edge colour and save during playback to
verify the frame number. A separate static study uses a tall base and a
wide detail. Force the first PNG encoding to fail and check the visible
error message. Then save each part on its own and check the shape
and filename.

### Repeat the browser checks

The four [inspection tests](../../../tests/python/test_blender_viewers.py)
use synthetic meshes, a five frame action, two short sequences of flat
colours and two stills with the coordinates encoded in their pixels.
They run offline after setup. From the repository root, install the locked
Playwright client and its browser together. These tests also use FFmpeg
with H.264 support and ffprobe. They do not need Blender.

```bash
npm ci --prefix playwright
(cd playwright && npx playwright install chromium)
BLENDER_BROWSER=chromium uv run python -m unittest discover -s tests/python -p test_blender_viewers.py -v
```

For another browser, replace `chromium` in the install and test commands
with `webkit` or `firefox`. The browser must support WebGL 2 and H.264.
The [still loupe](matched-stills.md) also checks the position and contents
of two crops after a drag, tap, keyboard move and resize.
Without `BLENDER_BROWSER` the four tests are skipped.

A mismatched Playwright client and WebKit build failed at
`Console.enable` before the page opened. Check the browser that belongs
to the installed client before changing the viewer.

In the 3D test, check all three WebGL buffers after seeks in both
directions. Include a changed diagonal, a return to the original
triangles and a second play from the end. In the split test, inspect
the actual screen at both extremes of the divider and in the middle.
A local video can make the canvas unreadable from page JavaScript.
The browser can still capture the picture for comparison.
