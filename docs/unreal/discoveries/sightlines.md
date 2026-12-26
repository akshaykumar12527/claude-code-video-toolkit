# Let the audience see what a character misses

Before rendering an occlusion, test the same moving blocker from both eyes and from the camera. A prop can be visible in the wide shot while another character hides it from a scene partner. Check the first and last frames of the hold as well as the turn.

## Offline rehearsal

[check_sightlines.py](../../../examples/unreal-studio/check_sightlines.py) takes matching arrays with one XYZ row per frame. Use a single world space and length unit. Use the actual animated camera position on each frame. For a moving Arc, count handles when converting from story time to the local sequence frame.

For example, from the toolkit root run

```sh
PYTHONPATH=examples/unreal-studio uv run python - <<'PY'
from check_sightlines import check_beat
actor = [[0, 0, 70]] * 3
camera = [[110, 30, 75]] * 3
prop = [[0, 120, 74]] * 3
blocker = [[2, 60, 72], [1, 60, 74], [0, 60, 71]]
print(check_beat(actor, blocker, prop, 12, hidden=True, margin=2))
print(check_beat(camera, blocker, prop, 20, hidden=False, margin=2))
PY
```

The check measures the shortest distance from the blocker centre to the finite segment between viewer and target. Subtract the radius to get signed clearance. A positive gap means the segment misses the sphere. A negative gap means it crosses the sphere. A positive margin excludes a grazing contact. A blocker beyond the prop or behind the viewer may overlap the infinite line without hiding anything.

Use an inner sphere that fits inside the opaque body to check hiding. For a clear view, use a larger sphere around the part that might get in the way. A single sphere rarely covers a whole silhouette with moving limbs. Sample several points on the prop, including any bright detail that might peek out above the blocker. Keep the two eye tracks separate.

In a private 30 fps test, three centreline samples stayed inside the blocker silhouette from both authored eyes for 130 consecutive frames while the wide camera had a clear view during its overlap. The camera looking along the character's sightline also passed for a 53 frame hold. The result only concerns those points and the chosen spherical approximation. It does not check the lens, framing, peripheral vision, depth of field, other geometry or audience comprehension.

## Picture review

Look for protruding edges, light spill and shadows. Include a shot that lets the audience see the concealment happen. Cut to the other character's view and return to the same camera when the obstruction moves away. Review the lead-in without sound or captions before drawing conclusions about the dialogue. Keep first-view responses private.
