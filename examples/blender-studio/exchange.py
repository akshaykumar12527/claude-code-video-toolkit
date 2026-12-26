"""Build and check a silent two-person timing test in Blender. See README.md."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
import acting
import cast
from character import ClayPerson
import kit


def build(fit, broken):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.setup_render(24, (640, 360), engine="cycles", exposure=-.6, world=(.18, .21, .23))
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 72
    scene.cycles.samples = 4
    scene.cycles.device = "CPU"
    scene.render.resolution_percentage = 60
    scene.render.image_settings.file_format = "PNG"

    mara = ClayPerson("mara", cast.resolve({"id": "mara", "from": "mara.json"}, fit))
    dev = ClayPerson("dev", cast.resolve({"id": "dev", "seed": 8, "clothes": {"top_color": "#297986"}}, fit))
    mara.place("stand", (-.39, 0), 50)
    dev.place("stand", (.39, 0), -50)
    dev.root.scale = (.665,) * 3  # Bring the two eye lines to similar heights.
    scene.frame_set(1)
    mara.look_at(9, 21, dev.head.matrix_world.translation.copy(), chest=.15)
    start = 46 if broken else 34
    dev.look_at(start, start + 12, mara.head.matrix_world.translation.copy(), chest=.15)
    mara.expression(25, "happy" if broken else "content", 5)
    dev.expression(1, "worried", 4)
    dev.expression(36 if broken else 55, "content", 7)
    acting.talk_cues(mara, [[0, "R"], [.125, "A"], [.25, "M"], [.5, "A"], [.75, "W"], [1, "R"]], 25, 24)

    scene.frame_set(68)
    focus = (mara.head.matrix_world.translation + dev.head.matrix_world.translation) / 2
    target = kit.empty("focus", loc=focus)
    kit.area_light("key", (-2, -3, 4), 310, 3, (1, .84, .68), target)
    kit.area_light("fill", (3, -1, 2), 160, 2, (.67, .82, 1), target)
    kit.area_light("rim", (1, 2, 4), 320, 2, (1, .8, .55), target)
    for frame, name, offset in [(1, "Speaker", (.46, -2.35, .07)), (50, "Listener", (-.91, -2.16, .07))]:
        bpy.ops.object.camera_add(location=focus + Vector(offset))
        camera = bpy.context.object
        camera.name = name
        camera.data.lens = 48
        camera.rotation_euler = (focus - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.timeline_markers.new(name, frame=frame).camera = camera
    scene.frame_set(1)


def gaps(mouth):
    """Signed vertical gaps in mm across the middle nine columns of face.mouth."""
    mesh = mouth.evaluated_get(bpy.context.evaluated_depsgraph_get())
    vertices = mesh.data.vertices
    if len(vertices) != 660:
        raise ValueError("Expected Mara's two 33-column lip rings, mouth interior and teeth")
    # Eight points per ring. Upper ring starts after the lower ring and two strips.
    upper = 33 * (8 + 2 + 2)
    transform = mesh.matrix_world.to_3x3()
    return [1000 * (transform @ (vertices[upper + i + 4].co - vertices[i].co)).z
            for i in range(12 * 8, 21 * 8, 8)]


def look(objects, who, other):
    head = objects[who + "_head"].matrix_world
    direction = head.to_3x3().inverted() @ (objects[other + "_head"].matrix_world.translation - head.translation)
    target = math.degrees(math.atan2(direction.x, -direction.y))
    # Invert ClayPerson.glance for each pupil.
    eyes = [math.degrees(math.asin(objects[who + "_pupil" + suffix].location.x / .05))
            for suffix in ("", ".001")]
    return {"neck": math.degrees(objects[who + "_neck"].rotation_euler.z),
            "chest": math.degrees(objects[who + "_spine"].rotation_euler.z),
            "eyes": eyes, "error": max(abs(target - eye) for eye in eyes)}


def sample(scene):
    objects = scene.objects
    mouth = objects["mara_mouth"]
    frames = {}
    for frame in range(1, 73):
        scene.frame_set(frame)
        frames[frame] = {
            "camera": scene.camera.name,
            "mara": look(objects, "mara", "dev"),
            "dev": look(objects, "dev", "mara"),
            "gap_mm": gaps(mouth),
            "speech": [mouth.data.shape_keys.key_blocks[k].value for k in ("talk", "talk_round")]
                      + [objects["mara_body"].data.shape_keys.key_blocks["talk_jaw"].value],
            "frown": objects["dev_frown"].scale.x,
            "smile": objects["dev_smile"].scale.x,
        }
    return frames


def check(frames):
    failures = []
    for who, start, sign in [("mara", 9, 1), ("dev", 34, -1)]:
        end = start + 12
        poses = {f: row[who] for f, row in frames.items()}
        turn = sign * poses[end]["neck"]
        if max(abs(poses[f]["neck"]) for f in range(1, start + 1)) > 1 or turn < 20:
            failures.append(who + " turn timing")
        # At three frames the pupils have travelled but the neck has barely moved.
        lead = poses[start + 3]
        if (max(abs(eye) for f in range(1, start + 1) for eye in poses[f]["eyes"]) > 1
                or min(sign * eye for eye in lead["eyes"]) < 20 or abs(lead["neck"]) > 3):
            failures.append(who + " eye lead")
        if max(poses[f]["error"] for f in range(end, 73)) > 5:
            failures.append(who + " horizontal aim")
        if not (1 < turn - sign * poses[end + 5]["neck"] < 4
                and .2 < sign * (poses[end + 5]["chest"] - poses[end]["chest"]) < 1
                and max(abs(poses[f]["neck"] - poses[72]["neck"]) for f in range(end + 13, 73)) < .2):
            failures.append(who + " follow-through")

    if max(map(abs, frames[31]["speech"])) > .001:
        failures.append("speech controls at M")
    if min(frames[31]["gap_mm"]) < -2 or max(frames[31]["gap_mm"]) > 0:
        failures.append("lip contact at M")
    if max(frames[49]["gap_mm"]) > 0 or min(frames[49]["gap_mm"]) < -2:
        failures.append("lip contact at rest")
    if (min(min(frames[f]["gap_mm"]) for f in (28, 37)) < 12
            or min(frames[43]["gap_mm"]) < 6 or frames[43]["speech"][1] < .6):
        failures.append("open and rounded vowels")
    if not (all(frames[f]["frown"] > .9 and frames[f]["smile"] < .1 for f in range(6, 56))
            and all(frames[f]["smile"] > 1 and frames[f]["frown"] < .1 for f in range(62, 73))):
        failures.append("listener response")
    if any(row["camera"] != ("Speaker" if f < 50 else "Listener") for f, row in frames.items()):
        failures.append("reaction cut")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fit", type=Path, help="directory with mara.json and mara-fitted.blend")
    parser.add_argument("output", type=Path, help="new directory for scene and measurements")
    parser.add_argument("--broken", action="store_true", help="demonstrate a failing take")
    parser.add_argument("--render", action="store_true", help="render the 72 frames after checks pass")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    build(args.fit.resolve(), args.broken)
    scene_path = str(out / "exchange.blend")
    bpy.context.scene.render.filepath = str(out / "frames" / "turn-")
    bpy.ops.wm.save_as_mainfile(filepath=scene_path)
    bpy.ops.wm.open_mainfile(filepath=scene_path, use_scripts=False)
    frames = sample(bpy.context.scene)
    failures = check(frames)
    (out / "checks.json").write_text(json.dumps({"failures": failures, "frames": frames}, indent=2))
    if failures:
        raise ValueError(", ".join(failures))
    if args.render:
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
