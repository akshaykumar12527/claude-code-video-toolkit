"""Look at lib/blender/festive.py and measure its flicker (not a test: unittest does not collect it).

In Blender, stills of each prop alone and of all of them in a dark room with the lights off and on:

    blender -b --factory-startup --python tests/python/festive_preview.py -- stills OUT [name ...]

In Blender, 36 small frames of the fire lighting a wall and floor, and of the lit tree against a wall:

    blender -b --factory-startup --python tests/python/festive_preview.py -- flicker OUT [fire|tree|room]

Outside Blender, the worst one-frame spike in those frames, away from the prop's own region:

    uv run python tests/python/festive_preview.py measure OUT

A spike is a frame brighter or darker than both its neighbours: the smaller of the two differences, in levels
of 255, of the mean of a 5 by 5 patch. The render check fails a still surface at 4.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib" / "blender"))

try:
    import bpy
except ImportError:
    bpy = None

GRID = (24, 13)
FRAMES = (20, 55)


# ---------------------------------------------------------------- outside Blender: read the frames
def spikes(series: list[float]) -> float:
    worst = 0.0
    for a, b, c in zip(series, series[1:], series[2:]):
        if (b > a and b > c) or (b < a and b < c):
            worst = max(worst, min(abs(b - a), abs(b - c)))
    return worst


def measure(out: Path) -> dict:
    from PIL import Image
    report = {}
    for meta_path in sorted(out.glob("flicker_*/meta.json")):
        meta = json.loads(meta_path.read_text())
        files = sorted(meta_path.parent.glob("f_*.png"))
        frames = [Image.open(f).convert("L") for f in files]  # (L is Rec. 601 luma of the 8-bit picture)
        w, h = frames[0].size
        pad = 6
        boxes = [(x0 * w - pad, y0 * h - pad, x1 * w + pad, y1 * h + pad) for x0, y0, x1, y1 in meta["regions"]]
        worst, where, step, used, level = 0.0, None, 0.0, 0, 0.0
        inside, swing = 0.0, 0.0
        for gy in range(GRID[1]):
            for gx in range(GRID[0]):
                x, y = int((gx + 0.5) * w / GRID[0]), int((gy + 0.5) * h / GRID[1])
                series = []
                for im in frames:
                    px = im.crop((x - 2, y - 2, x + 3, y + 3)).getdata()
                    series.append(sum(px) / len(px))
                s = spikes(series)
                swing = max(swing, max(series) - min(series))
                if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes):
                    inside = max(inside, s)
                    continue
                used += 1
                level = max(level, max(series))
                step = max(step, max(abs(b - a) for a, b in zip(series, series[1:])))
                if s > worst:
                    worst, where = s, (x, y)
        report[meta_path.parent.name] = {"frames": len(frames), "points": used, "worst_spike": round(worst, 2), "at": where,
                                         "largest_step": round(step, 2), "brightest_point": round(level, 1),
                                         "worst_spike_inside_region": round(inside, 2), "widest_swing_anywhere": round(swing, 1)}
    return report


# ---------------------------------------------------------------- in Blender
def new_scene(res, exposure=-0.9, samples=16, world=(0.012, 0.013, 0.018)):
    import kit
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.setup_render(24, res, samples=samples, exposure=exposure, world=world)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 60
    return sc


def camera(at, look, lens=40):
    from mathutils import Vector
    cam = bpy.data.cameras.new("cam")
    cam.lens = lens
    ob = bpy.data.objects.new("cam", cam)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    ob.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


def soft(at, energy, size=2.5, c=(1.0, 0.93, 0.85), look=(0, 0, 1)):
    import kit
    return kit.area_light("soft", at, energy, size, c, kit.empty("soft_aim", None, look))


def shell(wall_y=None, floor="#3B3A3D", wall="#4A4744"):
    import kit
    kit.box("floor", (14, 14, 0.02), kit.mat("floor", floor, 0.8), loc=(0, 0, -0.01))
    if wall_y is not None:
        kit.box("wall", (14, 0.1, 5), kit.mat("wall", wall, 0.9), loc=(0, wall_y + 0.05, 2.5))


def hearth(x=0.0, wall_y=0.0):
    """A chimney breast with an opening and a mantel, for the fire to sit in. Returns the fire's place."""
    import kit
    brick, wood = kit.mat("breast", "#6A5548", 0.9), kit.mat("mantel", "#4A3222", 0.6)
    front = wall_y - 0.4
    kit.box("breast_l", (0.4, 0.4, 2.6), brick, loc=(x - 0.6, wall_y - 0.2, 1.3))
    kit.box("breast_r", (0.4, 0.4, 2.6), brick, loc=(x + 0.6, wall_y - 0.2, 1.3))
    kit.box("breast_top", (0.8, 0.4, 1.9), brick, loc=(x, wall_y - 0.2, 0.7 + 0.95))
    kit.box("soot", (0.8, 0.02, 0.7), kit.mat("soot", "#0A0908", 0.95), loc=(x, wall_y - 0.02, 0.35))
    kit.box("mantel", (1.7, 0.2, 0.07), wood, loc=(x, front - 0.06, 1.3), bevel=0.012)
    return (x, wall_y - 0.2, 0.0), front, 1.3


def window(x, z, size, wall_y, depth=0.6):
    """A hole in the wall is more than this preview needs: a frame on the wall's face, the snow just behind it
    in a box cut out of nothing (the preview wall is left out where a window is shown)."""
    import kit
    W, H = size
    wall = kit.mat("wall_w", "#4A4744", 0.9)
    frame = kit.mat("frame", "#E9E4DA", 0.6)
    for name, sz, at in (("wl", (5, 0.1, 5), (x - W / 2 - 2.5, wall_y + 0.05, 2.5)), ("wr", (5, 0.1, 5), (x + W / 2 + 2.5, wall_y + 0.05, 2.5)),
                         ("wb", (W, 0.1, z - H / 2), (x, wall_y + 0.05, (z - H / 2) / 2)),
                         ("wt", (W, 0.1, 5 - z - H / 2), (x, wall_y + 0.05, (5 + z + H / 2) / 2))):
        kit.box(name, sz, wall, loc=at)
    for dx in (-W / 2, 0, W / 2):
        kit.box("frame_v", (0.05, 0.06, H), frame, loc=(x + dx, wall_y, z))
    for dz in (-H / 2, 0, H / 2):
        kit.box("frame_h", (W + 0.05, 0.06, 0.05), frame, loc=(x, wall_y, z + dz))
    return (x, wall_y + 0.1, z)


def render(path, frame):
    sc = bpy.context.scene
    sc.frame_set(frame)
    import kit
    kit.set_output(path, video=False)
    bpy.ops.render.render(write_still=True)


def one(name, out: Path, res=(640, 360)):
    import festive
    import kit
    new_scene(res)
    parent = kit.empty("room")
    if name == "tree":
        shell(1.0)
        p = festive.tree(parent, (0, 0, 0))
        camera((0.9, -5.0, 1.5), (0, 0, 1.12), 42)
        soft((-2.5, -3.5, 3.2), 420)
    elif name == "presents":
        shell(1.2)
        p = festive.presents(parent, (0, 0, 0))
        camera((0.5, -2.6, 1.1), (0, 0, 0.12), 40)
        soft((-2, -2.5, 2.6), 260)
    elif name == "stockings":
        shell(0.0)
        kit.box("mantel", (1.7, 0.2, 0.07), kit.mat("mantel", "#4A3222", 0.6), loc=(0, -0.1, 1.12), bevel=0.012)
        p = festive.stockings(parent, (0, -0.2, 1.085))
        camera((0.3, -2.6, 1.0), (0, 0, 0.9), 50)
        soft((-2, -3, 2.4), 260)
    elif name == "garland":
        shell(0.0)
        kit.box("mantel", (1.9, 0.2, 0.07), kit.mat("mantel", "#4A3222", 0.6), loc=(0, -0.1, 1.12), bevel=0.012)
        p = festive.garland(parent, (-0.9, -0.2, 1.12), (0.9, -0.2, 1.12), swags=2)
        camera((0.3, -2.8, 1.2), (0, 0, 1.05), 50)
        soft((-2, -3, 2.4), 260)
    elif name == "wreath":
        shell(0.0)
        p = festive.wreath(parent, (0, 0, 1.5))
        camera((0.25, -1.9, 1.5), (0, 0, 1.45), 50)
        soft((-2, -3, 2.6), 260)
    elif name == "fire":
        shell(0.0)
        at, _, _ = hearth()
        p = festive.fire(parent, at)
        camera((0.4, -2.6, 0.8), (0, 0, 0.55), 40)
        soft((-2, -3, 2.6), 60)
    elif name == "snow":
        shell(None)
        at = window(0, 1.5, (1.4, 1.5), 0.0)
        p = festive.snow(parent, at)
        camera((0.5, -3.4, 1.5), (0, 0, 1.5), 40)
        soft((-2, -3, 2.6), 160)
    else:
        raise SystemExit(f"no prop called {name}")
    render(str(out / f"{name}.png"), 24)
    return {"tris": p.tris(), "objects": len(p.objects), "lights": len(p.lights), "emitters": list(p.emitters), "region": p.region,
            "notes": p.notes}


def room(fire_only=False, tree_only=False, fill=45.0, wall="#4A4744", gain=1.0):
    """Everything in one dark room. Returns the props and the Lamps their emitters are banked in."""
    import festive
    import kit
    parent = kit.empty("room")
    props = {}
    lamps = kit.Lamps()
    if tree_only:
        shell(1.0, wall=wall, floor=wall)
    elif fire_only:
        shell(0.0, wall=wall, floor=wall)
    else:
        shell(None)
    if not tree_only:
        at, front, top = hearth(0.0, 0.0)
        props["fire"] = festive.fire(parent, at, frames=(1, 60))
        festive.scale_light(props["fire"].lights[0], gain)
    if not fire_only:
        props["tree"] = festive.tree(parent, (2.3, -0.9, 0) if not tree_only else (0, 0, 0), frames=(1, 60))
        for light in props["tree"].lights:
            light.data.energy *= gain
        for bank, things in enumerate(props["tree"].emitters.values()):
            for thing in things:
                lamps.add(bank, thing)
    if not (fire_only or tree_only):
        props["snow"] = festive.snow(parent, window(-2.2, 1.5, (1.4, 1.5), 0.0), frames=(1, 60))
        props["presents"] = festive.presents(parent, (1.45, -1.3, 0))
        props["stockings"] = festive.stockings(parent, (0, front - 0.16, top - 0.035), width=1.0)
        props["garland"] = festive.garland(parent, (-0.85, front - 0.16, top + 0.035), (0.85, front - 0.16, top + 0.035), swags=2,
                                           frames=(1, 60))
        props["wreath"] = festive.wreath(parent, (0, front, 1.95))
        bank = len(lamps.banks)
        for thing in props["garland"].emitters["garland"]:
            lamps.add(bank, thing)
    if lamps.banks:
        lamps.off(1)
        for b in range(len(lamps.banks)):
            lamps.on(b, 4 + 2 * b, stutter=False)
    if fill:
        soft((-1.5, -4, 2.8), fill, c=(0.75, 0.82, 1.0))
    return props, lamps, parent


def regions_px(props, cam) -> list:
    """Each prop's region as a rectangle of the frame (0 to 1, from the top left)."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    out = []
    for p in props.values():
        if not p.region:
            continue
        (x0, y0, z0), (x1, y1, z1) = p.region
        pts = [world_to_camera_view(sc, cam, p.root.matrix_world @ Vector((x, y, z))) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        out.append([min(q.x for q in pts), 1 - max(q.y for q in pts), max(q.x for q in pts), 1 - min(q.y for q in pts)])
    return out


def flicker(case, out: Path, res=(480, 270)):
    new_scene(res, samples=16)
    # (pale walls and brighter lights than a room would use, so the surfaces sit high where a spike shows most)
    props, lamps, _ = room(fire_only=case == "fire", tree_only=case == "tree", fill=0.0 if case != "room" else 45.0,
                           wall="#D8D0C4" if case != "room" else "#4A4744", gain={"fire": 5.0, "tree": 3.0}.get(case, 1.0))
    if case == "fire":
        cam = camera((1.6, -4.2, 1.5), (0.3, 0, 0.9), 26)
    elif case == "tree":
        cam = camera((1.2, -5.0, 1.5), (0.4, 0, 1.2), 30)
    else:
        cam = camera((0.3, -5.6, 1.5), (0.1, 0, 1.25), 24)
    folder = out / f"flicker_{case}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "meta.json").write_text(json.dumps({"regions": regions_px(props, cam), "frames": FRAMES}))
    for f in range(FRAMES[0], FRAMES[1] + 1):
        render(str(folder / f"f_{f:03d}.png"), f)


def main(argv):
    mode, out, rest = argv[0], Path(argv[1]), argv[2:]
    out.mkdir(parents=True, exist_ok=True)
    if mode == "measure":
        print(json.dumps(measure(out), indent=1))
        return
    if bpy is None:
        raise SystemExit("stills and flicker run inside Blender: see the top of this file")
    if mode == "stills":
        names = rest or ["tree", "presents", "stockings", "garland", "wreath", "fire", "snow", "all"]
        info = {}
        for name in names:
            if name == "all":
                new_scene((960, 540))
                props, lamps, _ = room()
                camera((0.3, -5.6, 1.5), (0.1, 0, 1.25), 24)
                render(str(out / "all_off.png"), 2)
                render(str(out / "all_on.png"), 40)
                info["all"] = {"tris": sum(p.tris() for p in props.values()), "banks": len(lamps.banks)}
            else:
                info[name] = one(name, out)
        old = json.loads((out / "stills.json").read_text()) if (out / "stills.json").exists() else {}
        (out / "stills.json").write_text(json.dumps({**old, **info}, indent=1))
        print(json.dumps({k: {a: b for a, b in v.items() if a != "notes"} for k, v in info.items()}))
    elif mode == "flicker":
        for case in rest or ["fire", "tree"]:
            flicker(case, out)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(args)
