# Fit the controls before checking a pose

[pose_fit.py](../../../lib/blender/pose_fit.py) works in Blender on one pose at a
time. Use scene units throughout. After changing a parent, call
`bpy.context.view_layer.update()` before reading world matrices.

## Keep a wrist on a moving prop

Choose an empty for the desired grip on the prop and another at the contact
point on the hand. Bind the second empty once in the hand control's local
coordinates. Reusing the prop's world position as the hand origin loses this
offset as soon as the prop rotates.

```python
from lib.blender.pose_fit import contact_matrix, fit_elbow

socket = hand.matrix_world.inverted() @ fingertip.matrix_world.copy()
previous = None
for frame in frames:
    scene.frame_set(frame)
    goal = contact_matrix(grip.matrix_world, socket)
    wrist = goal @ wrist_local
    elbow = fit_elbow(shoulder.matrix_world.translation, wrist,
                      pole.matrix_world.translation, upper, lower)
    hand.matrix_world = goal
    q = hand.rotation_quaternion.copy()
    if previous is not None and q.dot(previous) < 0:
        q.negate()
    hand.rotation_quaternion = previous = q
    elbow_control.location = elbow
    for control in (hand, elbow_control):
        control.keyframe_insert("location", frame=frame)
    hand.keyframe_insert("rotation_quaternion", frame=frame)
```

This example assumes unparented, unconstrained controls, a hand in quaternion
mode, a local wrist point and rigid transforms. Use a separate pole on each
side of the body. The solver rejects unreachable targets and ambiguous pole
directions. At the reach limits it accepts rounding up to a millionth of the shorter link. Adjust the shoulder or staging before trying again. A point fit
can still leave a sleeve gap. Inspect the bent elbow, cuff and fingers from
the shot camera. Use [surface checks](grasp-contact.md) on evaluated meshes.

## Leave room for an accessory

Sample the top of the hair and underside of the brim in a common space. Pick
a direction along the head axis. Move the entire hat by the normalized axis
times `lift_needed(hair, brim, axis, gap=0.002)`. Sample only opposing bands.
A distant curl can push the whole hat too high. Recheck at the deepest bow.
A decorative overlap can be deliberate, so use the patch that needs clearance.

## Check the bottom corners

For a camera with unit world scale and a horizontal floor, use
`left, right = floor_hits(camera, scene, z=floor_height)`. Compare both hits
with the floor boundary at each wide pose. A simple check against a rectangle
works for a rectangular set. Inspect any visible side edges and holes too.
The function covers the bottom edge of an uncropped frame when both corner
rays reach the floor within the camera clip range. It ignores scenery that
might obscure the floor.

The [factory tests](../../../tests/python/test_blender_pose_fit.py) project
the hits back into a shifted portrait camera in perspective and orthographic
modes. They also move a rotated grip through three poses and check mirrored
elbows, clearance along a sideways axis and invalid inputs.
