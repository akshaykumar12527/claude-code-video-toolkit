"""Christmas props for a room built from code (runs inside Blender; the palette and the sums read without it).

A tree with fairy lights and a star, presents, stockings, a garland, a wreath, a fire for a hearth and snow
falling behind a window. Each is a function that builds its prop in real metres for a 1.75 m person, under a
`parent` (an Empty the room scales) at a place in the parent's space, and returns a `Prop`: its root, its
meshes, its lights, what a room can switch on (`emitters`, lists for `kit.Lamps.add`), and the box round
whatever moves on purpose (`region`, in the root's space), so a render check can leave that box out.

    lamps = kit.Lamps()
    t = festive.tree(room, (1.9, 2.2, 0))
    for bank, things in enumerate(t.emitters.values()):   # string0, string1, ... then the star
        for thing in things:
            lamps.add(bank, thing)

What moves, and how it stays clear of the flicker check:

- Fairy lights twinkle through the bulb object's colour (the material reads it with an Object Info node), not
  through the material. `kit.Lamps` turns every curve of a material it keys into steps, so a twinkle keyed on
  the material's own emission colour would jump once the room banks it.
- The fire's light wanders by a few percent between keys 4 to 7 frames apart, eased, never more than a tenth
  of its mean from one key to the next. To make it brighter or dimmer use `scale_light`, which moves the keys.
- Snow is a few meshes that fall one window height and loop; the flake material hides whatever is above or
  below the pane, so nothing shows outside the box.

Lights inside a tree or a hearth cast no shadow (docs/blender/sets.md, "A lamp inside its own shade").
"""
from __future__ import annotations

import math
import random

try:
    import bmesh
    import bpy
    from mathutils import Matrix

    from kit import R, box, color, cyl, empty, fcurves, glow, mat, media, mesh_obj, n, sphere
except ImportError:  # read without Blender: the palette, the shapes' sums and the key times still work
    bpy = None

    def n(frames24: float) -> int:
        return max(1, int(round(frames24)))

PALETTE = {
    "tree": "#1F4D36", "trunk": "#5B3F2A", "pot": "#8C3B3B",
    "lights": ["#FFD27A", "#FF6B5A", "#6FB7FF", "#7BE08A"],
    "star": "#FFD86B", "bauble": ["#B5332E", "#D9B45A", "#E8E1D2"],
    "paper": ["#B5332E", "#2F6B4A", "#E8E1D2", "#D9B45A"], "ribbon": "#D9B45A",
    "stocking": "#B5332E", "cuff": "#F2EEE6", "garland": "#2A5A3E",
    "fire": "#FF8A2A", "ember": "#FF4A12", "log": "#3A2618",
    "snow": "#F4F7FB", "night": "#16233F",
}

BULB = 0.02          # a bulb's radius in metres: small on purpose (4 cm across)
FIRE_WANDER = 0.12   # the fire's light stays within this share of its mean
FIRE_STEP = 0.10     # and moves no more than this share of its mean from one key to the next


class Prop:
    """What every prop function returns."""

    def __init__(self, root=None):
        self.root = root            # an Empty at `loc` under `parent`; everything of the prop hangs from it
        self.objects: list = []     # every mesh object made
        self.emitters: dict = {}    # name -> list of glowing materials and lights for kit.Lamps.add, in order
        self.lights: list = []      # every light Object made
        self.region = None          # ((x0, y0, z0), (x1, y1, z1)) in the root's space round what moves, or None
        self.notes: list[str] = []  # worth telling whoever builds the room

    def tris(self) -> int:
        return sum(len(p.vertices) - 2 for o in self.objects for p in o.data.polygons)


# ---------------------------------------------------------------- sums that need no Blender
def merged(palette: dict | None = None) -> dict:
    """The warm default with a caller's colours over it. A single colour given for a list is taken as a list."""
    P = {**PALETTE, **(palette or {})}
    for k, v in PALETTE.items():
        if isinstance(v, list) and isinstance(P[k], str):
            P[k] = [P[k]]
        if isinstance(v, list) and not P[k]:
            P[k] = list(v)
    return P


def mix(a: str, b: str, t: float) -> str:
    """Two hex colours, `t` of the way from a to b."""
    pa, pb = (tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) for h in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(pa, pb))


def tree_shape(height: float = 2.2, tiers: int = 5) -> dict:
    """The tree's measures: where the foliage starts and ends, its widest radius, and each tier as
    (radius at its foot, the foot's height, the tier's own height)."""
    k = height / 2.2
    z0, top, r0 = 0.20 * height, height - 0.2 * k, 0.29 * height
    span = top - z0
    out = []
    for i in range(tiers):
        zb = z0 + span * i / tiers
        out.append((r0 * (1 - i / tiers) ** 0.85, zb, (top - zb) if i == tiers - 1 else span / tiers * 1.75))
    return {"k": k, "z0": z0, "top": top, "r0": r0, "tiers": out, "height": height}


def surface_r(shape: dict, z: float) -> float:
    """How far the foliage reaches from the trunk at height z (the outermost tier there)."""
    return max([r * (1 - (z - zb) / th) for r, zb, th in shape["tiers"] if zb <= z <= zb + th] or [0.0])


def string_points(shape: dict, strings: int, turns: float = 7.0, spacing: float = 0.13) -> list[list[tuple]]:
    """Where the bulbs go: one spiral up the tree cut into `strings` lengths from the bottom up, a bulb every
    `spacing` metres (scaled with the tree) along it."""
    k = shape["k"]
    za, zb = shape["z0"] + 0.03 * k, shape["top"] - 0.1 * k
    out = [[] for _ in range(max(1, strings))]
    steps, run, last, due = 4000, 0.0, None, 0.0
    for i in range(steps + 1):
        u = i / steps
        z = za + (zb - za) * u
        r = surface_r(shape, z) * 0.93 + 0.012 * k
        a = 2 * math.pi * turns * u
        p = (r * math.cos(a), r * math.sin(a), z)
        if last is not None:
            run += math.dist(p, last)
        last = p
        if run >= due:
            out[min(len(out) - 1, int(u * len(out)))].append(p)
            due += spacing * k
    return out


def swag_points(a, b, sag: float = 0.12, swags: int = 1, step: float = 0.04) -> list[tuple]:
    """Points every `step` metres along a garland from a to b that hangs `sag` at the middle of each swag."""
    swags = max(1, int(swags))
    out = []
    per = max(2, int(round(math.dist(a, b) / swags / step)))
    for s in range(swags):
        for i in range(per + (1 if s == swags - 1 else 0)):
            t = i / per
            u = (s + t) / swags
            out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u,
                        a[2] + (b[2] - a[2]) * u - sag * 4 * t * (1 - t)))
    return out


def wander(seed: int, first: int, last: int, lo: float = 4, hi: float = 7, swing: float = FIRE_WANDER,
           step: float = FIRE_STEP, loop: float = 480) -> list[tuple[int, float]]:
    """Keys for something that wanders round 1.0: (frame, share), `lo` to `hi` frames apart (at 24 fps), within
    `swing` of 1 and no more than `step` from the key before. It covers `first` to `last`, or `loop` frames (at
    24 fps) if that is shorter, and ends on its first value, so the curve can repeat."""
    rng = random.Random(seed)
    end = min(last, first + n(loop))
    keys, f, v = [(first, 1.0)], first, 1.0
    while True:
        f += n(rng.uniform(lo, hi))
        if f >= end and abs(v - 1.0) <= step:  # (home, in a step no bigger than the rest)
            keys.append((f, 1.0))
            break
        v = min(1 + swing, max(1 - swing, v + rng.uniform(-step, step))) if f < end else v + (step if v < 1.0 else -step)
        keys.append((f, v))
    return keys


def snow_layers(size=(1.4, 1.5), depth: float = 0.6, count: int = 220, layers: int = 4) -> list[dict]:
    """Each layer of snow: how far behind the pane, how many flakes, how big, how many frames (at 24 fps) to
    fall one window height, and how far it sways. Near layers are bigger and faster."""
    layers = max(1, min(int(layers), max(1, count)))
    out = []
    for i in range(layers):
        u = i / max(1, layers - 1)
        out.append({"y": depth * (0.14 + 0.66 * u), "count": max(1, count // layers), "r": 0.015 - 0.006 * u,
                    "loop": 62 + 22 * i, "sway": min(0.045 - 0.015 * u, size[0] * 0.05)})
    return out


# ---------------------------------------------------------------- building blocks (Blender)
def _frames(frames):
    sc = bpy.context.scene
    f0, f1 = frames if frames else (sc.frame_start, sc.frame_end)
    return int(f0), max(int(f1), int(f0) + 1)


def _ico(bm, r, at, sub=2, scale=(1, 1, 1), turn=None):
    m = Matrix.Translation(at)
    if turn is not None:
        m = m @ turn
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, matrix=m @ Matrix.Diagonal((*scale, 1)))


def _add(prop: Prop, ob):
    prop.objects.append(ob)
    return ob


def _curve(owner, thing, path, keys, interp="BEZIER", cyclic=False):
    """Key `thing.path` at [(frame, value)], every key eased (or LINEAR), and repeat the curve when `cyclic`."""
    for f, v in keys:
        setattr(thing, path, v)
        thing.keyframe_insert(path, frame=f)
    for fc in fcurves(owner):
        if fc.data_path != path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()
        if cyclic and not fc.modifiers:
            fc.modifiers.new("CYCLES")


def _bulb_mat(name, strength):
    """A glowing material whose colour is the object's own colour, so one material serves a string of many
    colours and the twinkle is keyed on objects (see the module's note on kit.Lamps)."""
    m = glow(name, (1, 1, 1), strength)
    nt = m.node_tree
    info = nt.nodes.new("ShaderNodeObjectInfo")
    nt.links.new(info.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Emission Color"])
    return m


def _twinkle(ob, c, f0, f1, rng):
    """A slow shimmer of a bulb object's colour between 60% and 100%, keys 9 to 16 frames apart, repeating."""
    keys, f = [], f0 - n(rng.uniform(0, 12))
    end = f + n(rng.uniform(100, 150))
    while f < end:
        keys.append((f, rng.uniform(0.6, 1.0)))
        f += n(rng.uniform(9, 16))
    keys.append((f, keys[0][1]))
    _curve(ob, ob, "color", [(f, (c[0] * v, c[1] * v, c[2] * v, 1.0)) for f, v in keys], cyclic=True)


def _bulbs(prop, name, root, points, colours, m, twinkle, f0, f1, rng, r=BULB):
    """Bulbs at `points`, their colours cycled along the string: one mesh for each colour (three when there is
    one colour), so neighbours breathe out of step."""
    groups = len(colours) if len(colours) > 1 else 3
    for g in range(groups):
        mine = points[g::groups]
        if not mine:
            continue
        bm = bmesh.new()
        for p in mine:
            _ico(bm, r, p, sub=2)
        ob = _add(prop, mesh_obj(name, bm, m, root))
        ob.visible_shadow = False
        c = color(colours[g % len(colours)])
        ob.color = (*c, 1.0)
        if twinkle:
            _twinkle(ob, c, f0, f1, rng)


def _point_light(prop, name, root, at, energy, c, size=0.1):
    light = bpy.data.lights.new(name, "POINT")
    light.energy, light.color, light.shadow_soft_size = energy, color(c), size
    light.use_shadow = False  # among branches or in a hearth: a shadow drawn from there shimmers
    ob = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent, ob.location = root, at
    prop.lights.append(ob)
    return ob


def _mean(colours) -> tuple:
    cs = [color(c) for c in colours]
    return tuple(sum(c[i] for c in cs) / len(cs) for i in range(3))


def _bow(bm, size, at=(0, 0, 0), tails=True):
    """A bow in the XZ plane, seen from -Y: two loops, a knot and two tails, `size` across."""
    s = size
    for sx in (-1, 1):
        _ico(bm, 0.5, (at[0] + sx * 0.27 * s, at[1], at[2] + 0.03 * s), sub=2, scale=(0.46 * s, 0.2 * s, 0.3 * s),
             turn=Matrix.Rotation(R(-18 * sx), 4, "Y"))
        if tails:
            _ico(bm, 0.5, (at[0] + sx * 0.14 * s, at[1], at[2] - 0.3 * s), sub=1, scale=(0.16 * s, 0.1 * s, 0.5 * s),
                 turn=Matrix.Rotation(R(22 * sx), 4, "Y"))
    _ico(bm, 0.5, at, sub=2, scale=(0.2 * s, 0.24 * s, 0.2 * s))


def _foliage(bm, points, r, rng, front=0.0):
    """Lumps of greenery along `points`: overlapping soft blobs, each a little off the line."""
    for p in points:
        rr = r * rng.uniform(0.82, 1.15)
        j = r * 0.28
        _ico(bm, rr, (p[0] + rng.uniform(-j, j), p[1] + front + rng.uniform(-j, j), p[2] + rng.uniform(-j, j)), sub=2,
             scale=(1, 1, rng.uniform(0.8, 1.0)))


def scale_light(light_ob, k: float):
    """Make a prop's light k times as bright, its keys too (the fire's energy is keyed, so setting it is undone
    on the next frame). A room scaled for a taller presenter calls this with its scale squared."""
    light = light_ob.data
    light.energy *= k
    for fc in fcurves(light):
        if fc.data_path == "energy":
            for kp in fc.keyframe_points:
                kp.co.y *= k
                kp.handle_left.y *= k
                kp.handle_right.y *= k
            fc.update()


# ---------------------------------------------------------------- the props
def tree(parent, loc, height=2.2, palette=None, seed=3, strings=4, twinkle=True, frames=None) -> Prop:
    """A Christmas tree in a pot, `height` to the tip of its star: tiers with ragged hems, baubles, `strings`
    strings of fairy lights wound up it and a star. `emitters` is string0 (lowest) to stringN, then star."""
    P, rng = merged(palette), random.Random(seed)
    f0, f1 = _frames(frames)
    S = tree_shape(height)
    k = S["k"]
    prop = Prop(empty("festive_tree", parent, loc))
    root = prop.root

    pot = mat("festive_pot", P["pot"], 0.6)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.19 * k, radius2=0.25 * k, depth=0.27 * k)
    _add(prop, mesh_obj("festive_tree_pot", bm, pot, root, (0, 0, 0.135 * k)))
    _add(prop, cyl("festive_tree_pot_rim", 0.265 * k, 0.04 * k, pot, root, (0, 0, 0.27 * k), seg=28, smooth=False))
    _add(prop, cyl("festive_tree_trunk", 0.05 * k, S["z0"] + 0.12 * k - 0.2 * k, mat("festive_trunk", P["trunk"], 0.8), root,
                   (0, 0, (S["z0"] + 0.12 * k + 0.2 * k) / 2), seg=12, smooth=True))

    # the tiers: cones whose hems are cut into points that droop, each turned and nudged so the outline is uneven
    bm = bmesh.new()
    for r, zb, th in S["tiers"]:
        pts = max(7, int(round(8 + 9 * r / S["r0"])))
        seg, phase = pts * 2, rng.uniform(0, 2 * math.pi)
        ox, oy = rng.uniform(-0.012, 0.012) * k, rng.uniform(-0.012, 0.012) * k
        wob = [rng.uniform(-0.05, 0.09) for _ in range(seg)]
        drp = [rng.uniform(0.02, 0.06) * k for _ in range(seg)]
        rings = []
        for t, jag in ((0.0, 1.0), (0.2, 0.5), (0.5, 0.12), (0.8, 0.0)):
            ring = []
            for i in range(seg):
                a = phase + 2 * math.pi * i / seg
                tip = i % 2 == 0
                rr = r * (1 - t) * (1 + jag * ((0.08 + wob[i]) if tip else -0.2))
                ring.append(bm.verts.new((ox + rr * math.cos(a), oy + rr * math.sin(a),
                                          zb + th * t - (drp[i] * jag if tip else 0))))
            rings.append(ring)
        for lo, hi in zip(rings, rings[1:]):
            for i in range(seg):
                bm.faces.new((lo[i], lo[(i + 1) % seg], hi[(i + 1) % seg], hi[i]))
        apex, under = bm.verts.new((ox, oy, zb + th)), bm.verts.new((ox, oy, zb + 0.1 * th))
        for i in range(seg):
            bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], apex))
            bm.faces.new((rings[0][(i + 1) % seg], rings[0][i], under))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _add(prop, mesh_obj("festive_tree_tier", bm, mat("festive_tree", P["tree"], 0.85), root))

    # baubles on the hems, apart from each other
    spots, tries = [], 0
    while len(spots) < round(16 * min(k, 1.5)) and tries < 600:
        tries += 1
        z = rng.uniform(S["z0"] + 0.04 * k, S["top"] - 0.3 * k)
        a, r = rng.uniform(0, 2 * math.pi), surface_r(S, z) * 0.95
        p = (r * math.cos(a), r * math.sin(a), z)
        if all(math.dist(p, q) > 0.3 * k for q in spots):
            spots.append(p)
    for i, c in enumerate(P["bauble"]):
        mine = spots[i::len(P["bauble"])]
        if mine:
            bm = bmesh.new()
            for p in mine:
                bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=0.048 * k, matrix=Matrix.Translation(p))
            _add(prop, mesh_obj("festive_bauble", bm, mat(f"festive_bauble{i}", c, 0.25), root))

    # the strings, bottom to top, each with its own material (what a bank switches) and one small light
    for s, pts in enumerate(string_points(S, strings)):
        m = _bulb_mat(f"festive_bulb_string{s}", 5.0)
        _bulbs(prop, "festive_bulb", root, pts, P["lights"], m, twinkle, f0, f1, rng, r=BULB * min(k, 1.2))
        z = sum(p[2] for p in pts) / len(pts) if pts else S["z0"]
        light = _point_light(prop, f"festive_string_light{s}", root, (0, 0, z), 20.0, _mean(P["lights"]))
        prop.emitters[f"string{s}"] = [m, light]

    star = glow("festive_star", P["star"], 4.0)
    bm = bmesh.new()
    ro, ri, th = 0.13 * k, 0.055 * k, 0.03 * k
    rim = [bm.verts.new(((ro if i % 2 == 0 else ri) * math.sin(math.pi * i / 5), 0,
                         (ro if i % 2 == 0 else ri) * math.cos(math.pi * i / 5))) for i in range(10)]
    for y in (-th, th):
        c = bm.verts.new((0, y, 0))
        for i in range(10):
            bm.faces.new((rim[i], rim[(i + 1) % 10], c))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    zs = height - ro
    _add(prop, mesh_obj("festive_star", bm, star, root, (0, 0, zs), smooth=False))
    light = _point_light(prop, "festive_star_light", root, (0, -0.08 * k, zs), 8.0, P["star"])
    prop.emitters["star"] = [star, light]

    pad = S["r0"] * 1.12 + BULB * 2
    prop.region = ((-pad, -pad, S["z0"] - 0.08 * k), (pad, pad, height + 0.01)) if twinkle else None
    prop.notes += [
        "the twinkle is keyed on each bulb object's colour, which the bulb material reads (Object Info): kit.Lamps "
        "makes steps of every curve on a material it banks, so a twinkle on the material itself would jump",
        "string and star lights are 20 W and 8 W points with no shadow, on the trunk's line: scale `data.energy` "
        "before `Lamps.add`, which reads it as full",
        f"the pot is {0.53 * k:.2f} m across at its rim and the foliage {2 * S['r0']:.2f} m across at its foot, "
        f"{S['z0']:.2f} m up: keep the trunk's line that far from a wall",
    ]
    return prop


def presents(parent, loc, count=5, palette=None, seed=1, spread=0.7) -> Prop:
    """Wrapped boxes on the floor within `spread` metres of loc, each with a ribbon both ways and a bow; one
    that finds no floor is put on top of the biggest."""
    P, rng = merged(palette), random.Random(seed)
    prop = Prop(empty("festive_presents", parent, loc))
    papers = {c: mat(f"festive_paper{i}", c, 0.55) for i, c in enumerate(P["paper"])}
    ribbons: dict = {}
    placed = []  # (x, y, reach, top, w, d)
    start = rng.randrange(len(P["paper"]))
    for i in range(max(0, int(count))):
        w, d, h = rng.uniform(0.22, 0.42), rng.uniform(0.2, 0.32), rng.uniform(0.14, 0.3)
        reach, z, at = math.hypot(w, d) / 2, 0.0, None
        for _ in range(80):
            a, r = rng.uniform(0, 2 * math.pi), spread * math.sqrt(rng.uniform(0, 1))
            x, y = r * math.cos(a), r * math.sin(a)
            if max(abs(x), abs(y)) + reach <= max(spread, reach) and all(math.hypot(x - q[0], y - q[1]) > reach + q[2] + 0.015 for q in placed):
                at = (x, y)
                break
        if at is None:
            if not placed:
                at = (0.0, 0.0)
            else:  # (no floor left: a small one on the biggest)
                big = max(placed, key=lambda q: q[4] * q[5])
                w, d, h = big[4] * 0.6, big[5] * 0.6, min(h, 0.16)
                reach, z, at = 0.0, big[3], (big[0], big[1])
        paper = P["paper"][(start + i) % len(P["paper"])]
        tie = P["ribbon"] if paper.upper() != P["ribbon"].upper() else P["paper"][0]
        if tie not in ribbons:
            ribbons[tie] = mat(f"festive_ribbon{len(ribbons)}", tie, 0.4)
        g = empty("festive_present", prop.root, (at[0], at[1], z), (0, 0, rng.uniform(-0.6, 0.6)))
        if reach:
            placed.append((at[0], at[1], reach, z + h, w, d))
        lift = 0.0007 * (i + 1)
        # (each box a hair higher than the last: undersides in one plane are read as faces that will flicker)
        _add(prop, box("festive_present_box", (w, d, h), papers[paper], g, (0, 0, h / 2 + lift), bevel=0.012))
        band = min(w, d) * 0.16
        # (each ribbon a little taller than the one it crosses and than every other present's: two faces in one
        # plane take turns being drawn, the tops where two ribbons cross and the undersides of any two presents)
        over = 0.006 + 0.0012 * i
        _add(prop, box("festive_present_ribbon", (band, d + 0.006, h + over), ribbons[tie], g, (0, 0, h / 2 + lift), bevel=0.002))
        _add(prop, box("festive_present_ribbon", (w + 0.006, band, h + over + 0.0006), ribbons[tie], g, (0, 0, h / 2 + lift), bevel=0.002))
        bm = bmesh.new()
        _bow(bm, min(w, d) * 0.62, tails=False)
        _add(prop, mesh_obj("festive_present_bow", bm, ribbons[tie], g, (0, 0, h + min(w, d) * 0.07),
                            (0, 0, rng.uniform(-0.5, 0.5))))
    prop.notes.append(f"the boxes lie within {spread} m of loc each way, on the floor at loc's height: put loc beside "
                      "the tree's pot, not under it")
    return prop


def stockings(parent, loc, width=1.2, count=3, palette=None) -> Prop:
    """Stockings in a row along x, hung by their loops from loc's height, their backs on the plane y = loc.y."""
    P = merged(palette)
    prop = Prop(empty("festive_stockings", parent, loc))
    red, white = mat("festive_stocking", P["stocking"], 0.9), mat("festive_cuff", P["cuff"], 0.95)
    count = max(1, int(count))
    for i in range(count):
        x = -width / 2 + (i + 0.5) * width / count
        g = empty("festive_stocking", prop.root, (x, -0.045, 0), (0, R((-5, 4, -3)[i % 3]), 0))
        _add(prop, box("festive_stocking_loop", (0.016, 0.012, 0.06), white, g, (-0.05, 0.03, -0.02)))
        _add(prop, box("festive_stocking_cuff", (0.18, 0.085, 0.1), white, g, (0, 0, -0.09), bevel=0.028))
        _add(prop, box("festive_stocking_leg", (0.145, 0.066, 0.27), red, g, (0, 0, -0.25), bevel=0.03))
        _add(prop, sphere("festive_stocking_foot", 0.5, red, g, (0.06, 0, -0.4), scale=(0.29, 0.07, 0.15), seg=20))
        _add(prop, sphere("festive_stocking_toe", 0.5, white, g, (0.155, 0, -0.405), scale=(0.115, 0.078, 0.135), seg=16))
        _add(prop, sphere("festive_stocking_heel", 0.5, red, g, (-0.03, 0, -0.385), scale=(0.13, 0.068, 0.15), seg=16))
    prop.notes.append("each stocking is 0.48 m from loop to sole and 9 cm deep, in front of the plane y = loc.y: hang "
                      "them from the mantel's front edge, clear of the fire's opening")
    return prop


def garland(parent, a, b, sag=0.12, palette=None, lights=True, seed=2, swags=1, twinkle=True, frames=None) -> Prop:
    """A swag of greenery from a to b (the root is at a), `sag` at the middle of each of its `swags`, with
    berries, a bow where it is pinned and, with `lights`, bulbs along its front (`emitters["garland"]`)."""
    P, rng = merged(palette), random.Random(seed)
    f0, f1 = _frames(frames)
    prop = Prop(empty("festive_garland", parent, tuple(a)))
    d = tuple(b[i] - a[i] for i in range(3))
    pts = swag_points((0, 0, 0), d, sag, swags)
    thick = 0.055
    bm = bmesh.new()
    _foliage(bm, pts, thick, rng, front=-thick)
    _add(prop, mesh_obj("festive_garland", bm, mat("festive_garland", P["garland"], 0.85), prop.root))
    red = mat("festive_garland_red", P["bauble"][0], 0.35)
    bm = bmesh.new()
    for i in range(6, len(pts) - 4, 9):
        p = pts[i]
        for dx, dz in ((0, 0), (0.026, 0.012), (0.01, -0.026)):
            _ico(bm, 0.015, (p[0] + dx, p[1] - 2 * thick - 0.004, p[2] + dz - 0.01), sub=1)
    per = (len(pts) - 1) // max(1, int(swags))
    for s in range(max(1, int(swags)) + 1):
        p = pts[min(len(pts) - 1, s * per)]
        _bow(bm, 0.2, (p[0], p[1] - 2 * thick - 0.02, p[2] - 0.01))
    _add(prop, mesh_obj("festive_garland_trim", bm, red, prop.root))
    if lights:
        m = _bulb_mat("festive_bulb_garland", 5.0)
        spots = [(p[0], p[1] - 2 * thick - 0.006, p[2] + 0.022 * (1 if j % 2 else -1)) for j, p in enumerate(pts[3:-2:4])]
        _bulbs(prop, "festive_bulb", prop.root, spots, P["lights"], m, twinkle, f0, f1, rng, r=BULB * 0.8)
        prop.emitters["garland"] = [m]
        if twinkle:
            lo = [min(0.0, d[i]) for i in range(3)]
            hi = [max(0.0, d[i]) for i in range(3)]
            prop.region = ((lo[0] - 0.14, lo[1] - 0.2, lo[2] - sag - 0.3), (hi[0] + 0.14, hi[1] + 0.06, hi[2] + 0.12))
    prop.notes.append("the garland is 13 cm thick and hangs in front of the line from a to b (toward -y): give a and "
                      "b on the wall or the mantel's front edge; it carries no light of its own, only glowing bulbs")
    return prop


def wreath(parent, loc, radius=0.28, palette=None) -> Prop:
    """A ring of greenery flat on a wall (its back on the plane y = loc.y, loc at its middle), with berries and
    a bow at the bottom."""
    P, rng = merged(palette), random.Random(11)
    prop = Prop(empty("festive_wreath", parent, loc))
    tube = radius * 0.27
    cnt = max(12, int(round(2 * math.pi * radius / (tube * 0.62))))
    ring = [(radius * math.cos(2 * math.pi * i / cnt), -tube, radius * math.sin(2 * math.pi * i / cnt)) for i in range(cnt)]
    bm = bmesh.new()
    _foliage(bm, ring, tube, rng)
    _add(prop, mesh_obj("festive_wreath", bm, mat("festive_wreath", P["garland"], 0.85), prop.root))
    bm = bmesh.new()
    for deg in (22.5, 67.5, 112.5, 157.5, 202.5, 337.5):
        a = R(deg)
        for dx, dz in ((0, 0), (0.024, 0.01), (0.008, -0.024)):
            _ico(bm, 0.06 * radius, (radius * math.cos(a) + dx * radius / 0.28, -2 * tube - 0.004,
                                     radius * math.sin(a) + dz * radius / 0.28), sub=1)
    _bow(bm, radius * 0.95, (0, -2 * tube - 0.025 * radius / 0.28, -radius))
    _add(prop, mesh_obj("festive_wreath_trim", bm, mat("festive_wreath_red", P["bauble"][0], 0.4), prop.root))
    prop.notes.append(f"the wreath is {2 * (radius + tube):.2f} m across and {2 * tube:.2f} m deep, its bow hanging "
                      f"{radius * 1.45:.2f} m below loc")
    return prop


def _flame_bm(seg=12, rows=9):
    """A teardrop one unit tall and one across, its foot at the origin."""
    bm = bmesh.new()
    rings = []
    for j in range(1, rows):
        t = j / rows
        r = 0.5 * math.sin(math.pi * t ** 0.6)
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), t)) for i in range(seg)])
    foot, tip = bm.verts.new((0, 0, 0)), bm.verts.new((0, 0, 1))
    for i in range(seg):
        bm.faces.new((foot, rings[0][(i + 1) % seg], rings[0][i]))
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], tip))
        for lo, hi in zip(rings, rings[1:]):
            bm.faces.new((lo[i], lo[(i + 1) % seg], hi[(i + 1) % seg], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def fire(parent, loc, width=0.6, palette=None, seed=5, frames=None, energy=90.0, video=None,
         video_size=None, brightness=1.0) -> Prop:
    """A log fire `width` across on the hearth floor at loc, seen from -Y: logs, embers, flames that lick, and
    one warm light in front of them whose `energy` wanders. It burns for the whole of `frames`.

    With `video` (a looping clip of a real fire on black, at the film's fps) the logs and flames are that clip on
    a card standing in the firebox, `video_size` (width, height, m) with its bottom on the hearth, playing round
    and round; the light that wanders is the same. A modelled flame reads as a cartoon beside a fitted face."""
    P, rng = merged(palette), random.Random(seed)
    f0, f1 = _frames(frames)
    s = width / 0.6
    prop = Prop(empty("festive_fire", parent, loc))
    root = prop.root
    if video:
        w, h = video_size or (width * 1.3, width * 1.3)
        m = media("festive_fire_video", video, 2.2 * brightness)
        for node in m.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image.source == "MOVIE":
                node.image_user.use_cyclic = True
        bm = bmesh.new()  # (facing -Y, the picture the right way round for someone in front of the hearth)
        face = bm.faces.new([bm.verts.new(p) for p in ((-w / 2, 0, 0), (-w / 2, 0, h), (w / 2, 0, h), (w / 2, 0, 0))])
        uv = bm.loops.layers.uv.new("UVMap")
        for loop in face.loops:
            loop[uv].uv = (loop.vert.co.x / w + 0.5, loop.vert.co.z / h)
        card = _add(prop, mesh_obj("festive_fire_card", bm, m, root, (0, 0.12 * s, 0), smooth=False))
        card.visible_shadow = False
        light = _point_light(prop, "festive_fire_light", root, (0, -0.3 * s, 0.3 * s), energy, mix(P["fire"], "#FFFFFF", 0.3), 0.25)
        _curve(light.data, light.data, "energy", [(f, energy * v) for f, v in wander(seed, f0, f1)], cyclic=True)
        prop.emitters["fire"] = [m, light]
        prop.region = ((-0.5 * w, -0.2 * s, 0.0), (0.5 * w, 0.2 * s, h))
        prop.notes += ["the fire is a clip on a card: its light wanders as the modelled fire's does"]
        return prop
    log = mat("festive_log", P["log"], 0.9)
    for x, y, z, length, yaw, r in ((0.0, 0.05, 0.055, 0.5, 10, 0.055), (0.02, -0.07, 0.05, 0.46, -14, 0.05),
                                    (-0.01, -0.01, 0.14, 0.36, 4, 0.045)):
        _add(prop, cyl("festive_log", r * s, length * s, log, root, (x * s, y * s, z * s), (0, R(90), R(yaw)), seg=14, smooth=False))
    _add(prop, sphere("festive_ember", 0.5, glow("festive_ember", P["ember"], 2.5), root, (0, 0, 0.025 * s),
                      scale=(0.86 * width, 0.3 * s, 0.07 * s), seg=16))
    core = P.get("fire_core") or mix(P["fire"], P["star"], 0.7)
    mats = (glow("festive_flame_outer", mix(P["fire"], P["ember"], 0.45), 2.0), glow("festive_flame_mid", mix(P["fire"], core, 0.35), 3.0),
            glow("festive_flame_core", core, 4.5))
    top = 0.0
    for i, (x, y, w, h, layer) in enumerate(((-0.15, 0.03, 0.15, 0.3, 0), (0.0, 0.04, 0.2, 0.44, 0), (0.14, 0.03, 0.14, 0.27, 0),
                                              (-0.06, 0.0, 0.1, 0.22, 1), (0.055, 0.0, 0.12, 0.29, 1), (0.0, -0.03, 0.07, 0.15, 2))):
        ob = _add(prop, mesh_obj("festive_flame", _flame_bm(), mats[layer], root, (x * s, y * s, 0.05 * s)))
        ob.visible_shadow = False
        top = max(top, h * s * 1.2 + 0.05 * s)
        keys_s, keys_r, f = [], [], f0 - n(rng.uniform(0, 5))
        end = min(f1, f + n(240))
        while f < end:
            up = rng.uniform(0.82, 1.18)
            keys_s.append((f, (w * s * (1.9 - up) * rng.uniform(0.95, 1.05), 0.5 * w * s, h * s * up)))
            keys_r.append((f, (0.0, R(rng.uniform(-10, 10)), 0.0)))
            f += n(rng.uniform(3, 6))
        keys_s.append((f, keys_s[0][1]))
        keys_r.append((f, keys_r[0][1]))
        _curve(ob, ob, "scale", keys_s, cyclic=True)
        _curve(ob, ob, "rotation_euler", keys_r, cyclic=True)
    light = _point_light(prop, "festive_fire_light", root, (0, -0.3 * s, 0.3 * s), energy, mix(P["fire"], "#FFFFFF", 0.3), 0.25)
    _curve(light.data, light.data, "energy", [(f, energy * v) for f, v in wander(seed, f0, f1)], cyclic=True)
    prop.emitters["fire"] = [m for m in mats] + [light]
    prop.region = ((-0.5 * width, -0.2 * s, 0.0), (0.5 * width, 0.2 * s, top))
    prop.notes += [
        "the fire's light has keyed energy (it wanders): do not put it in a kit.Lamps bank and do not set "
        "`data.energy`; `festive.scale_light(prop.lights[0], k)` makes it k times as bright, keys and all",
        f"it wants an opening at least {width + 0.1:.2f} m wide and {top + 0.08:.2f} m high; the light stands "
        f"{0.3 * s:.2f} m in front of loc with no shadow, so it lights the room through the surround",
        "over 20 s the wander repeats (10 s for the flames); `emitters[\"fire\"]` is there for completeness only",
    ]
    return prop


def snow(parent, loc, size=(1.4, 1.5), depth=0.6, count=220, palette=None, seed=9, frames=None, layers=4) -> Prop:
    """Snow falling behind a window pane `size` (width, height) whose middle is at loc, in the XZ plane, seen
    from -Y: `layers` meshes of glowing flakes between the pane and a night card `depth` behind it, each
    falling one window height and repeating. About `count` flakes are in the window at a time."""
    P, rng = merged(palette), random.Random(seed)
    f0, _ = _frames(frames)
    W, H = size
    prop = Prop(empty("festive_snow", parent, loc))
    root = prop.root
    _add(prop, box("festive_snow_night", (W * 1.3, 0.01, H * 1.3), mat("festive_night", P["night"], 0.9, emit=2.5), root,
                   (0, depth - 0.005, 0)))
    # flakes glow, and are hidden above and below the pane (their height in the root's space decides)
    m = glow("festive_snow", P["snow"], 1.6)
    nt = m.node_tree
    tc, sep, ab, lt = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeMath"))
    tc.object, ab.operation, lt.operation = root, "ABSOLUTE", "LESS_THAN"
    lt.inputs[1].default_value = H / 2
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs[2], ab.inputs[0])
    nt.links.new(ab.outputs[0], lt.inputs[0])
    nt.links.new(lt.outputs[0], nt.nodes["Principled BSDF"].inputs["Alpha"])
    for i, L in enumerate(snow_layers(size, depth, count, layers)):
        bm = bmesh.new()
        half = max(0.0, W / 2 - L["sway"] - L["r"])
        for _ in range(L["count"]):
            x, y, z = rng.uniform(-half, half), L["y"] + rng.uniform(-0.05, 0.05) * depth, rng.uniform(0, H)
            r = L["r"] * rng.uniform(0.75, 1.2)
            for rep in (0, 1):  # (the same flakes one window higher, so the loop has no seam)
                _ico(bm, r, (x, y, -H / 2 + z + rep * H), sub=1)
        ob = _add(prop, mesh_obj("festive_snow", bm, m, root))
        ob.visible_shadow = False
        loop, start = n(L["loop"]), f0 - n(rng.uniform(0, L["loop"]))
        sway = L["sway"] * rng.choice((-1, 1))
        _curve(ob, ob, "location", [(start + round(loop * q / 4), (sway * sx, 0.0, -H * q / 4))
                                    for q, sx in enumerate((0, 1, 0, -1, 0))], interp="LINEAR", cyclic=True)
        for fc in fcurves(ob):
            if fc.data_path == "location" and fc.array_index == 0:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
    prop.region = ((-W / 2, 0.0, -H / 2), (W / 2, depth, H / 2))
    prop.notes += [
        "loc is the middle of the pane; the flake meshes are two window heights tall and the flake material hides "
        "what is above and below the pane, so nothing shows outside the box even through a deep reveal",
        f"the night card is {W * 1.3:.2f} by {H * 1.3:.2f} m at y = loc.y + {depth}: the wall or a frame has to cover "
        "its edges; flakes and card glow by themselves and need no light",
    ]
    return prop
