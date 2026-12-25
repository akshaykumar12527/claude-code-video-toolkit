"""Measure geometry creation in a disposable, factory-startup Blender process."""

import sys
import time
from pathlib import Path

import bpy

if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
    raise RuntimeError("Run in background with --factory-startup and no blend file")

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib.blender.kit import sphere  # noqa: E402


def measure(mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for i in range(400):
        sphere("base", 1, None, loc=(i, 0, 0), seg=8)
    bpy.context.view_layer.update()
    start = time.perf_counter()
    for i in range(120):
        if mode == "operator":
            bpy.ops.mesh.primitive_uv_sphere_add(
                segments=8, ring_count=4, radius=1, location=(i, 3, 0)
            )
        else:
            sphere("drop", 1, None, loc=(i, 3, 0), seg=8)
    bpy.context.view_layer.update()
    elapsed = time.perf_counter() - start
    objects = bpy.context.scene.objects
    vertices = sum(len(o.data.vertices) for o in objects)
    if len(objects) != 520 or vertices != 13520:
        raise RuntimeError(f"Unexpected totals: {len(objects)} objects, {vertices} vertices")
    print(f"{mode} {elapsed:.4f} s, {vertices} vertices")


if __name__ == "__main__":
    for method in ("operator", "kit", "kit", "operator"):
        measure(method)
