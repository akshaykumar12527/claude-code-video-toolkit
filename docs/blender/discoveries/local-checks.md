# Local Eevee checks on a Mac

A background Blender process can load a startup add-on, print a Python error, then abort when Eevee tries to initialise Metal. On a restricted Apple silicon session with Blender 5.3.0, the add-on error was the only line in the exception. Removing the add-on from startup cleared that message. The process still exited with signal 6.

Check the full `blender-check.log` in the output directory. If Blender reports `no default Metal device available`, test a small factory scene in the same execution environment.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python-expr "import bpy; s=bpy.context.scene; s.render.engine='BLENDER_EEVEE'; s.render.resolution_x=s.render.resolution_y=64; bpy.ops.render.render()"
```

In that session the 64 × 64 factory render also failed with the Metal warning. It completed on the same machine in a session with GPU access. A successful CPU Cycles render alone cannot establish that Eevee can use the GPU.

To isolate saved startup preferences when running toolkit tests on macOS, point Blender at an empty temporary configuration directory for that command. This leaves your normal configuration in place.

```sh
config=$(mktemp -d) || exit 1
BLENDER_USER_CONFIG="$config" uv run python -m unittest discover -s tests/python -p 'test_blender*.py' -v
```

This changes where Blender looks for user configuration. GPU access depends on the environment running Blender. If the factory render succeeds, inspect the spec error and the full log for the failing scene before changing its settings.
