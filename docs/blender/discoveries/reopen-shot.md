# Resume a local render and check a reopened shot

For a managed job use the [Blender studio](../../blender-cloud-studio.md).
For a custom script that writes a sequence on one machine, two questions
come up after a restart. Which frames can I keep? Is this still the same shot?

## Share one queue

A check that renders a thumbnail needs the GPU too. Have the batch, preview
and test commands take the same exclusive lock before starting Blender.
Keep it until the process exits, including on an error. For an example of a
nonblocking file lock see [the session controller](../../../tools/blender_session.py).
Its server lock is local to one session directory. Independent directories
need their own shared outer lock to take turns on the same GPU. Keep the
lock file in place. Replacing it while it is held can let a second job in.

Check separately for unrelated renders before starting. Looking for a
pattern in the entire process command line matched the waiting command
itself. Check the executable and process identity from a script. Only stop
processes that belong to the job. A process listing alone cannot prevent
two waiting clients from starting together.

An exclusive lock can still leave one job waiting. Two render batches
kept taking new turns while a shorter request waited over 20 minutes.
In a separate trial, five launchers entered in arrival order with a
queue in front of the same kind of lock. A single dispatcher is enough.
If using tickets, keep one per request and let only the oldest live
waiter ask for the lock. Retire its ticket once it holds the lock.
A crashed waiter must not block the rest. Treat a process ID as a hint.
Check process identity and start time before acting on a stale entry.

Record the time of the request, first frame and last frame separately.
Keep the exact scripts used by running jobs. Editing a sourced shell file
in place left a waiting shell trying to execute a fragment of a line.
Three waiting jobs stopped. The completed groups still verified.
Use a new version of the script for the next job.

## Decide what to keep

1. Before the first frame, record the ordered ranges, resolution, rate,
   renderer, samples, seed, colour settings, Blender version and hashes of
   the source scenes, assets and scripts. Start in an empty output directory.
   Compare this record before resuming. Use a new directory if the inputs
   have changed.
2. Write each picture to a temporary file beside its destination. Wait for
   Blender to finish, decode the picture, check its dimensions and channels
   and replace the destination atomically. Record the frame number and a
   hash against the input record. Write the record atomically too. A
   temporary file, an unrecorded frame or a missing hash needs another
   render or an independent check.
3. At each group boundary, check all expected numbers and hashes. Verify
   the inputs again. Resume only verified work. Before encoding, verify the
   entire range again, including earlier groups. Reject duplicates, gaps
   and unexpected frames. Keep the original frame numbers through the check.
4. Decode the movie. Compare it to the numbered pictures on both sides of
   every cut. Check [pose order](held-playback.md), frame rate, first
   timestamps and audio duration. Set the colour matrix at conversion and
   label the result consistently. Compare an actual decode with that matrix.
   A tag alone cannot repair a conversion with different coefficients.
   For a JSON measurement mixed with FFmpeg messages, parse the object at
   its opening brace and check the fields. In one run extra messages after
   the loudness result caused a valid measurement to fail a whole-log parse.

A matching hash tells you that the bytes you checked are still there. It
cannot tell you whether the camera, expression or seed was right in the first
place. The checks above assume a trusted local folder and stable inputs.
A simulation may need to run from an earlier frame to reconstruct its state.

### Check what the process actually imported

Two scripts can import the same module name from different directories.
In one export the new implementation was earlier on the Python path.
The old file still matched the record on disk. Only a renamed helper
exposed the mix, after the motion checks had run. Check the files that
Blender actually loaded before starting a long batch. Include the
helpers they import. With an ordinary Python source module, a trusted
directory and a digest recorded at the start of the job, use a check
like this inside Blender.

```python
import hashlib
from pathlib import Path


def check_module(module, source, digest):
    actual = Path(module.__file__).resolve(strict=True)
    if actual != Path(source).resolve(strict=True):
        raise RuntimeError(f"Unexpected module path for {module.__name__}")
    if hashlib.sha256(actual.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"Changed module for {module.__name__}")
```

Start a fresh process with a fixed source tree. Changing the search
path after an import leaves the existing module in memory. A file check
cannot detect code already cached in memory or a stale bytecode file.
Keep sources immutable during the job and start from a clean copy if
in doubt. Use the same rule for every part of a resumed batch.

## Reuse a shot after a small repair

A changed source file can affect several cuts. Conversely, rebuilding
every shot can change sampling noise far away from the repair. Keep
the previous render and describe the new one in a separate directory.
Compare the source files, including packed data, and list the shots
that use each changed version.

In one 600-frame sequence a repair changed two of the fitted models.
A close view used both and the ending reused one of them. The two ranges
covered 240 frames. Each of the other 360 pictures had a matching
source set, camera, timing, light, colour settings, render settings
and frame digest. Keep a list of exactly what was reused and where
it came from. Check that the ranges are disjoint and cover the
sequence. Check the [reopened edit](portrait-cast.md) against the new
pictures and listen through the cuts.

This works for independently evaluated shots. Include shadows, reflections,
indirect light, motion blur, linked actions, transitions, effects that
sample other frames and any simulations in the list of dependencies.
A model can affect the picture even when the camera cannot see it.
If the dependency is unclear, render that range again.

## Diagnose a changed picture

Open the packed shot in a fresh Blender with file scripts off. Check the
camera, lights, visibility, evaluated world vertices, active materials and
textures. A matching object transform alone misses a shape key. Compare the
first and last poses and a point between keys. Inspect the same pixels at
the same output resolution, view transform and exposure.

In one test of three portraits at 480 by 480 with 16 Cycles samples, the
screen flagged a change of more than eight levels in any eight-bit RGB
channel on over 1.5% of the pixels. The white curls just missed. The
evaluated positions, lights and camera agreed. Turning off persistent data
left a similar difference. Two renders of the saved shot at the same seed
and one with the seed incremented gave the following controls.

| Subject | Original vs reopened | Same seed twice | Change only the seed | Mean channel difference on reopening |
| --- | ---: | ---: | ---: | ---: |
| Ponytail | 0.7591% | 0% | 0.7214% | 0.455 |
| White curls | 1.5082% | 0% | 1.5048% | 0.685 |
| Beard | 0.4536% | 0% | 0.4327% | 0.379 |

Zero here means no pixel exceeded the threshold. Smaller differences remained.
The controls put the change in the range of sampling variation. They cannot
establish what changed during saving. Keep the original miss on record. If
a feature moved, compare geometry and masks at that location before accepting
a noisy frame. A global average can hide a lost catchlight or a thin gap.

### Separate a change of face order from a change of shape

A camera retake failed a geometry comparison in Blender 5.3. Reopening
the original twice gave matching bytes. Rebuilding it changed 453 of
480 corner indices and 64 of 128 polygon sizes on a small UV sphere.
It was a drop of sweat at zero scale. All vertex coordinates, shape
keys, colour attributes and evaluated positions still matched.

Start with an exact check per object and per array. For this one prop
the next question was whether the same oriented faces survived in a
different order. With the vertex numbering fixed, a polygon can start
at any of its corners. Rotate its indices to the smallest tuple. Keep
the direction, repeated faces, material slot and smooth flag.

```python
def oriented_faces(mesh):
    def record(face):
        ring = tuple(face.vertices)
        cycle = min(ring[i:] + ring[:i] for i in range(len(ring)))
        return cycle, face.material_index, face.use_smooth

    return sorted(record(face) for face in mesh.polygons)
```

This small check suits triangles and quads. Reversing the corners of
one triangle must fail it. A set of sorted vertex IDs would miss the
reversal and could hide a duplicate face. In 32 saved scenes for each
of three figures, the prop had 10, 11 and 11 raw face orders, with
one oriented result per figure.

For the retake, check that the evaluated world transform really
collapses the prop at every sampled time. All nine entries of its
linear part were zero on each of 48 frames in both takes. The other
meshes still had to match in their original order. Check subframes too
when the shutter is open.

This test only compares connectivity and the two face properties.
UVs, split normals, colours on corners, material assignments behind
the slots, triangulation and geometry nodes that read indices can
all affect the result. A visible object needs those checks and a
picture comparison. Keep the original order when comparing an
animation with a single shared index buffer.

## Check what the reviewer downloads

A ZIP can pass its CRC check and still contain unreadable settings.
In one study the writer put a backslash and the letter n after the JSON
object. A reader rejected all 108 downloads, including 12 retakes. Each
archive opened and its six images and one movie were intact.

For a small group of files, use
[`save_bundle`](../../../lib/blender/portrait_bundle.py) from a regular
Python process. Supply the actual settings used to make the shot. Pick the
media explicitly so an unrelated file in the render folder cannot slip in.

```python
from pathlib import Path
from lib.blender.portrait_bundle import check_bundle, save_bundle

folder = Path("out")
settings = {"lens_mm": 85, "fps": 24, "frames": [31, 78]}
names = ["front.png", "side.png", "turn.mp4"]
media = {name: (folder / name).read_bytes() for name in names}
path = save_bundle(folder / "study.zip", settings, media)
check_bundle(path, settings, media)
```

The writer creates a new file, opens it again and checks every member.
It refuses an existing file. The last line shows how to repeat the
check on a downloaded copy with the same filename. Keep the original
settings object, including key order, and media bytes for that check.
The expected folder is `study`, with one UTF-8 `settings.json` and the
listed files. Use short names with letters from A to Z, digits, dots,
hyphens and underscores. Start with a letter or digit. The reader
rejects extra and repeated members and checks the exact JSON encoding
as well as parsing it. Across the 108 archives it rejected each earlier
copy and matched every member of each repaired copy.

Use this for small downloads from your own build. It holds the files
in memory. It does not test the image or video decoders. Inspect the
decoded media before packing. Review the settings and embedded metadata
for private information before sharing anything.
