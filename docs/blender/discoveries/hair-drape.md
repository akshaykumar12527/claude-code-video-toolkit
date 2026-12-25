# Let hair clear the shoulders in a turn

A high collar can reach a jaw-length cut in front of the ears. A wide shoulder
can reach loose hair behind the head at one end of a turn. A single side
picture can miss both. The optional [profile helpers](../../../lib/blender/hair_drape.py)
run in ordinary Python with NumPy. They leave the character and the animation alone.

## Measure after posing

Start from an animated [fitted character](../characters.md). Check that its collar stays
in shape as the head moves. If the hair is part of the same mesh, inspect the
[scalp under the original hair](painted-scalp.md) first.

For each frame, read the evaluated body vertices. Include any separate clothes and
leave out the scalp. Move the points into the frame of the head. X runs between the
ears, Y towards the back and Z up. Centre X and Y on the skull and put zero height
at the eyes. Divide all three coordinates by the half width of the skull. Keep the
upper body, from just above the ears to just below the ends of the hair.

```python
import numpy as np
from hair_drape import Clearance, hem, spring

angles, heights = hem(np.vstack(poses))
profile = Clearance(poses)
shapes, margin = profile.changes()
base = profile.room + margin
frame = 0
line = base.copy()
for coefficients, displacement in shapes:
    line += coefficients[frame] * displacement
rear = np.interp(tip_height, profile.depth, line)
```

- Each entry of `poses` holds a nonempty array of points with three columns.
  Vertex counts can differ. The angles are absolute radians from the forehead.
  For a short cut, lift the tips above the hem at their angle. Check the result
  around the ears and the front corners of the collar.
- For long hair the profile gives the furthest depth across the back in each
  height bin. Start behind the base profile. Add room for the radius of the lock,
  waves, lateral swing and the cloth between sample points. The helper uses a
  fixed search region extending 1.86 skull half widths to either side. It assumes
  the ends stay inside that region. Inspect the bounds on the actual character.
- In Blender, use one relative shape key per pair in `shapes`. Interpolate each
  displacement at the vertex heights and apply it along Y. Key the corresponding
  coefficient at each frame. Allow negative values. Keep the roots fixed and
  restrict this motion to the long locks. The margin covers approximation error
  at the sampled bins, even when keeping fewer shapes.
- For follow through, pass the world positions of a rigid tip and the frame rate to
  `spring`. Project the returned offsets onto the head's lateral axis in each frame.
  Limit the movement and ease it in from the tie or the shoulders. Keep short
  locks over the cheeks still. Recompute after changing the timing.
- Finally test the evaluated hair triangles against the body and clothes on every
  frame. Omit only the intentional attachment to the scalp. Include any finer
  strands and accessories that move with the tips. Inspect both profiles in motion.

## What changed in three fits

A bob with separate waves draped over the back left a seam at the crown and a gap in
profile. Carry the same locks from the parting, around the ears and over the collar.
Leave the shorter tips in front of the ears and turn the ends of a bob in at the nape.
Keep the scalp tint above them. On pale hair it can show as a second hairline underneath.

A fixed profile for the whole turn held the ends away from one back even at rest.
Before allowing for the moving tips and the narrower front of the collar, one long
cut touched a shirt on two of twelve sampled frames and another touched a high wrap
on ten. Measure the profile per frame. Use a singular value decomposition to express
the difference from the widest profile in a few shapes. On three heads, a bob, a
fringe and loose waves then cleared the body in all 432 frames of the nine tests.
The turns ran from the front to 32 degrees each way and back in two seconds at
24 frames per second in Blender 5.3. The lateral offset at the free ends of the
long cuts reached 12.5 to 22.5 mm. A side view can still show space over a shoulder.

These are guide estimates for a turn. A hand, a prop, a changing costume or a
different action needs a new check. The helpers do not simulate contacts, gravity,
friction between locks or the behaviour of wet hair.

## Start a loop in motion

For a shot that starts at rest, use the default spring. For a repeating
turn, pass `spring(points, fps, loop=True)` the world positions of a
rigid tip over one cycle. Include the step from the last sample to the
first by leaving out the extra copy of the first frame. Use positive
damping. The solver rejects motion it cannot close reliably.

Starting at rest can create a twitch at the cut even when the head
repeats exactly. Over a six second turn at 24 fps, we tried all 144
places to cut. At the worst one, starting at rest changed the lag by
5.06 mm before projection onto the head axis. A second test used the
last pass of three ordinary cycles as a reference. The loop option
matched it within a millionth of a millimetre at every cut.

The solver uses the same small steps as an ordinary shot. In each
axis, track position and velocity divided by angular frequency. One
cycle takes this state from `s` to `M @ s + b`. Multiply the step matrix
over a cycle to get `M`. A pass from zero gives `b`. Solve
`(I - M) @ s = b` and start the final pass there. Both position and
velocity repeat without choosing a number of warmup frames.

For a fitted cut, [key the neighbouring poses](fitted-hairstyles.md#loop-a-turn)
and inspect the actual meshes between frames too.
