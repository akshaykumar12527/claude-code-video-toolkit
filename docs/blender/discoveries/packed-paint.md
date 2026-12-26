# Check a painted texture after reopening the scene

A material can carry its own pixels even when Blender reports the image source as
`FILE`. In Blender 5.3.0 a generated float image changed to that source after
packing and reopening. Rejecting every file image flagged a portable scene.
Checking only the dimensions also missed a blank texture with the same size.

For a single generated data map, pack the pixels after the last edit. Give the
image a user so the save keeps it. In a fresh process, check the packed data,
dimensions and a few known values. Use a material node as the user in a real
scene. This small example uses a fake user to isolate the image.

Save this as `probe.py` in an empty working directory.

```python
import sys
import bpy

if sys.argv[-1] == "build":
    image = bpy.data.images.new("Ink", 2, 1, alpha=True, float_buffer=True)
    image.use_fake_user = True
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set([0.25, 0.5, 0.75, 1, 0.75, 0.5, 0.25, 1])
    image.update()
    image.pack()
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath("//ink.blend"))
else:
    image = bpy.data.images["Ink"]
    print(image.source, bool(image.packed_file), image.size[:], image.pixels[:])
    assert image.packed_file and image.packed_file.size > 0
    assert image.size[:] == (2, 1)
    assert abs(image.pixels[0] - 0.25) < 0.001
    assert abs(image.pixels[4] - 0.75) < 0.001
```

Run the two processes from the same directory.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P probe.py -- build
blender -b --factory-startup --disable-autoexec ink.blend --python-exit-code 1 -P probe.py -- check
```

This checks one static image. Tiled images and sequences need separate coverage.
A scene can still depend on linked libraries, other images or caches. Reopen
and render the intended material before handing it off.
