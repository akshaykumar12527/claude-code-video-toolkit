"""Build, check and preview a ten second carry in Blender. See README.md."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
import acting
import carry_check
import cast
from character import ClayPerson
import kit
from kitchen import Kitchen
import mug_grip

TOP = 0.905  # height of the two stands


class Mug(Kitchen):
    """The kitchen's mug without its room, with a handle two of these fingers fit through."""

    MUG_H, MUG_LOOP = .13, .055

    def __init__(self):
        self.m, self.kp, self.mug_cfg = {}, {"accent1": "#D9482B"}, {}


def build(plan, fit, take):
    change = plan["takes"][take]
    if set(change) - {"curl", "slide"}:
        raise ValueError(f"Unknown change in take {take}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.setup_render(plan["fps"], plan["resolution"], engine="eevee", exposure=-.5, view="Standard",
                     samples=16, world=(.30, .33, .36), raytracing=False)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, plan["frames"]
    scene.render.image_settings.file_format = "PNG"

    kit.box("floor", (12, 12, .02), kit.mat("floor", "#8C9AA3", .8), loc=(0, 0, -.01))
    kit.box("wall", (12, .1, 5), kit.mat("wall", "#B9C6C9", .9), loc=(0, 1.6, 2.5))
    wood = kit.mat("stand", "#E9DFCB", .6)
    stands = {name: kit.box(name, (.18, .18, TOP), wood, loc=(*plan[key], TOP / 2), bevel=.006)
              for name, key in (("stand A", "from"), ("stand B", "to"))}

    who = ClayPerson("mara", cast.resolve({"id": "mara", "from": "mara.json"}, fit))
    who.place("stand", (plan["stand"], 0), plan["facing"])
    room = Mug()
    held, standing = room._mug("cup_hand"), room._mug("cup_table")
    held.scale = (0, 0, 0)
    held["handle"] -= plan["hold"]["deeper"]
    held["hold_drop"] -= plan["hold"]["lower"]
    z = TOP + room.MUG_H / 2 + .001
    standing.location = (*plan["from"], z)
    # Breath first. The hand is solved on the chest as it is at the pickup and the
    # release, so a breath added afterwards moves the mug off the stand.
    who.breathe(1, plan["frames"])
    acting.take_up(who, held, standing, *plan["reach"], "left")
    who.walk(*plan["walk"], (plan["arrive"], 0), facing=plan["facing"])
    acting.put_down(who, held, standing, Vector((*plan["to"], z)), *plan["set_down"], "left")
    f0, f1 = plan["reach"]
    route(who, f0, f1, True)
    route(who, plan["set_down"][1] + 3, plan["set_down"][1] + 18, False)
    acting.blinks(who, 1, plan["frames"], plan["fps"], seed=4)
    acting.mug_handoffs(held, standing)
    grip = {**plan["grip"], "curl": {**plan["grip"]["curl"], **change.get("curl", {})}}
    mug_grip.calibrate(who.rig, who.hand_t, held, standing, who.events, grip)
    pour = held.children[0]
    for f, z in change.get("slide", []):
        kit.key(pour, "delta_location", f, (0, 0, z))

    focus = kit.empty("focus", loc=(plan["stand"], .1, .84))
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    kit.link(camera)
    camera.data.lens = 42
    scene.camera = camera
    ahead = math.copysign(1, plan["arrive"] - plan["stand"])
    start, end = plan["stand"] + .12 * ahead, plan["arrive"] + .12 * ahead
    for f, x in ((plan["walk"][0], start), (plan["walk"][1] + 8, end)):
        kit.key(focus, "location", f, (x, .1, .84))
        kit.key(camera, "location", f, (x + .9 * ahead, -4.3, 1.35))
    aim = camera.constraints.new("TRACK_TO")
    aim.target, aim.track_axis, aim.up_axis = focus, "TRACK_NEGATIVE_Z", "UP_Y"
    middle = kit.empty("middle", loc=(0, 0, 1))
    kit.area_light("key", (-2.5, -3.5, 4), 330, 3, (1, .92, .82), middle)
    kit.area_light("fill", (3.5, -3, 2.5), 160, 3, (.82, .9, 1), middle)
    kit.area_light("rim", (1.5, 1.2, 3.6), 160, 2, (1, .95, .85), middle)
    scene.frame_set(1)
    return who, stands


def route(who, first, last, up):
    """Take the empty left hand over the edge of a stand: up before out, back before down."""
    scene, target = bpy.context.scene, who.hand_t[1]
    ends = []
    for f in (first, last):
        scene.frame_set(f)
        ends.append(target.location.copy())
    early, late = (lambda u: acting._ease(u / .6)), (lambda u: acting._ease((u - .3) / .7))
    across, height = (late, early) if up else (early, late)
    for f in range(first + 1, last):
        u = (f - first) / (last - first)
        at = ends[0].lerp(ends[1], across(u))
        at.z = ends[0].z + (ends[1].z - ends[0].z) * height(u)
        kit.key(target, "location", f, at)


def measure(who, stands, frames):
    objects = bpy.data.objects
    return list(carry_check.sample(bpy.context, who.body, who.rig, objects["cup_hand"], objects["cup_table"],
                                   stands, frames, watch={"prop": None, "character": who.body}, look_every=8))


def body_failures(who, stands, frames):
    """The limits the shot compiler uses for the same report, in metres."""
    report = who.contacts(frames, [(ob, 0.0) for ob in stands.values()])
    limits = {"under_floor": .02, "hand_in_body": .02, "through": .03, "foot_slide": .03, "snap": .06}
    return {k: report[k] for k, most in limits.items() if report[k]["m"] > most}, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fit", type=Path, help="directory with mara.json and mara-fitted.blend")
    parser.add_argument("output", type=Path, help="new directory for the scene, report and frames")
    parser.add_argument("--plan", type=Path, default=Path(__file__).with_name("carry.json"))
    parser.add_argument("--take", default="clean")
    parser.add_argument("--frames", help="first-last to check and render, the whole shot by default")
    parser.add_argument("--stills", help="comma separated frames to render small, close on the hand")
    parser.add_argument("--render", action="store_true", help="render the frames after the checks pass")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    clock = time.monotonic()
    plan = json.loads(args.plan.read_text())
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    first, last = map(int, args.frames.split("-")) if args.frames else (1, plan["frames"])
    who, stands = build(plan, args.fit.resolve(), args.take)
    scene = bpy.context.scene
    scene.render.filepath = str(out / "frames" / "carry-")
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "carry.blend"))
    built = time.monotonic()
    rows = measure(who, stands, range(first, last + 1))
    whole = (first, last) == (1, plan["frames"])
    failures = carry_check.judge(rows, goal=(*plan["to"], TOP + Mug.MUG_H / 2 + .001) if whole else None)
    wrong, body = body_failures(who, stands, range(first, last + 1))
    failures.update(wrong)
    digest = hashlib.sha256(json.dumps([rows, body], sort_keys=True, default=str).encode()).hexdigest()
    checked = time.monotonic()
    if args.stills:
        closeup(scene, out, [int(f) for f in args.stills.split(",")])
    stills = time.monotonic()
    report = {"take": args.take, "failures": failures, "digest": digest,
              "seconds": {"build": round(built - clock, 2), "check": round(checked - built, 2),
                          "stills": round(stills - checked, 2)},
              "body": body, "rows": rows}
    (out / "report.json").write_text(json.dumps(report, indent=1, default=str))
    print("CARRY", json.dumps({k: report[k] for k in ("take", "failures", "digest", "seconds")}, default=str))
    if args.render:
        if failures:
            raise SystemExit("The checks failed, so nothing was rendered")
        scene.frame_start, scene.frame_end = first, last
        bpy.ops.render.render(animation=True)
        print("CARRY rendered in", round(time.monotonic() - stills, 1))
    elif failures and not args.stills:
        raise SystemExit(3)


def closeup(scene, out, frames):
    """A tight still of the hand from the shot's side, small enough to compare takes quickly."""
    prop = {True: bpy.data.objects["cup_hand"], False: bpy.data.objects["cup_table"]}
    camera = bpy.data.objects.new("close", bpy.data.cameras.new("close"))
    kit.link(camera)
    camera.data.lens = 85
    render = scene.render
    was = scene.camera, render.resolution_x, render.resolution_y, render.filepath
    scene.camera = camera
    scene.render.resolution_x = scene.render.resolution_y = 480
    for f in frames:
        scene.frame_set(f)
        at = prop[prop[True].matrix_world.to_scale().x > .5].matrix_world.translation
        camera.location = at + Vector((.45, -.9, .3))
        camera.rotation_euler = (at + Vector((-.05, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / f"close-{f:04d}.png")
        bpy.ops.render.render(write_still=True)
    scene.camera, render.resolution_x, render.resolution_y, render.filepath = was


if __name__ == "__main__":
    main()
