# Add poses where a held frame drifts from the action

A short finger lift can pass through most of its travel between two regular
samples. A long pause may need only one picture. Use
[pose_starts](../../../lib/blender/cadence.py) to keep authored beats and add
poses only when the motion exceeds a chosen tolerance.

Sample each control at every output frame before rendering. In this example
the first channel measures travel in pixels and the second measures finger
curl from zero to one. The second shot begins at frame index four.

```python
from lib.blender.cadence import pose_starts

rows = [(0, 0), (1, 0), (5, 0), (6, .5), (6, .5), (7, .5)]
starts = pose_starts(rows, (3, .25), anchors=[0, 4])
assert starts == [0, 2, 3, 4]
frames = [i + 1 for i in starts]
lengths = [b - a for a, b in zip(starts, starts[1:] + [len(rows)])]
assert lengths == [2, 1, 1, 2]
```

Use the one-based frames when requesting poses. Write the lengths as a JSON
array for batch assembly with `--hold-lengths`. Declare all cuts in the shot
spec and pass their zero-based starts as anchors along with mandatory beats.
The assembler still validates the shot boundaries.

Each comparison uses the last selected pose. Comparing only to the preceding
sample misses accumulated drift. Reaching a limit exactly stays within bounds.
Use continuous angles and include camera travel when it matters. The planner
only bounds the supplied channels. It does not check collisions, predict the
cost of rendering or smooth the underlying performance.
