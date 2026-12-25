"""Measure the saved scene and render the live selection or rebuilt pose for replay.py."""

from contextlib import ExitStack
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from contacts import Surface, fitted_fingers
from session_worker import changes, render, temporary


def flat(matrix):
    return [v for row in matrix for v in row]


def main():
    directory, center, key, values = sys.argv[sys.argv.index("--") + 1:]
    out = Path(directory)
    selected = range(int(center) - 1, int(center) + 2)
    edits = json.loads(values)
    neck = key.split(".")[0]
    scene = bpy.context.scene
    kitchen = neck == "mara_neck"
    if kitchen:
        pads = fitted_fingers(scene.objects["mara_body"], "left")
        handle = scene.objects["cup_hand_handle"]
    frames = {}
    for frame in range(1, scene.frame_end + 1):
        scene.frame_set(frame)
        with ExitStack() as stack:
            if frame in selected:
                for item in changes(scene, edits):
                    stack.enter_context(temporary(*item))
            bpy.context.view_layer.update()
            cam = scene.camera
            row = {"cam": cam.name, "lens": cam.data.lens, "camera": flat(cam.matrix_world),
                   "neck": flat(scene.objects[neck].matrix_world)}
            if kitchen and 467 <= frame <= 523:
                graph = bpy.context.evaluated_depsgraph_get()
                bar = Surface(handle, graph)
                row["handle"] = flat(handle.matrix_world)
                points = [p for pad in pads.values() for p in pad.points(graph)]
                row["fingers"] = [list(p) for p in points]
                row["depth"] = bar.measure(points)["depth"]
            frames[frame] = row
    (out / "samples.json").write_text(json.dumps(frames, allow_nan=False))
    for frame in selected:
        render(scene, dict(frame=frame, mode="inspect", edits=edits, seed=17), False, out / f"{frame}.png")
    if kitchen and edits:
        # Isolate a relative versus absolute rotation on the same fitted mesh.
        # These keys exist only in this process, after the live images are saved.
        for frame in selected:
            scene.frame_set(frame)
            actor = scene.objects[neck]
            actor.rotation_euler.x = math.radians(2)
            actor.keyframe_insert("rotation_euler", frame=frame)
        for frame in selected:
            render(scene, dict(frame=frame, mode="inspect", edits={}, seed=17), False, out / f"absolute-{frame}.png")


if __name__ == "__main__":
    main()
