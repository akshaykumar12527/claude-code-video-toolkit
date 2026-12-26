"""Bake a line on a clean kitchen check. Run inside Blender, see README.md."""

import argparse
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from acting import talk_cues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cues", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--first", type=int, default=450)
    parser.add_argument("--character", default="mara")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.output.exists() or args.output.suffix != ".blend":
        parser.error("Choose an unused .blend path beside the original scene")
    scene = bpy.context.scene
    person = SimpleNamespace(
        body=scene.objects[args.character + "_body"],
        mouth=scene.objects[args.character + "_mouth"],
    )
    if "talk" in person.mouth.data.shape_keys.key_blocks:
        parser.error("Use a fresh checked scene without speech keys")
    fps = scene.render.fps / scene.render.fps_base
    cues = json.loads(args.cues.read_text())["cues"]
    talk_cues(person, cues, args.first, fps)
    scene.frame_set(args.first)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()), copy=True)


if __name__ == "__main__":
    main()
