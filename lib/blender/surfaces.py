"""What a surface is made of, drawn by the material itself (runs inside Blender).

A set's materials are one flat colour each (kit.mat), which is what makes a room read as blocks. Each function
here takes such a material and gives it the small things a real surface has: a grain that catches the light, a
colour that is not the same everywhere, a shine that varies. Nothing is loaded from a file: every pattern is a
procedural texture in the object's own space, so a surface looks the same on any machine and at any size, and a
box needs no UV map.

    leather(m)   pebbled hide, darker in its creases, a shine that comes and goes
    wood(m)      grain along the longest side of whatever wears it, a little ridge to it
    planks(m)    floorboards: boards of different tones with a dark gap between them, grain along each
    cloth(m)     a weave, and the soft edge light of a fabric (curtains, cushions, a blanket)
    pile(m)      a rug or a carpet: tufts, mottled
    plaster(m)   a painted wall: faint patches, the slight orange peel of a roller
    stone(m)     a mantel or a hearth: mottled, pitted
    brick(m)     courses of brick with mortar (a firebox)
    metal(m)     brass that has been handled: a shine that varies

The patterns are kept coarser than the real thing on purpose. A grain finer than a pixel boils from frame to
frame when the camera moves, so the smallest feature here is about 6 mm, and a set calls `dress` once with
names, not each function.
"""
from __future__ import annotations

import bpy

D = bpy.data


def _bsdf(m):
    m.use_nodes = True
    return m.node_tree.nodes["Principled BSDF"]


def _coords(nt, scale=(1.0, 1.0, 1.0), rot=(0.0, 0.0, 0.0)):
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    mp.inputs["Rotation"].default_value = rot
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _noise(nt, vec, scale, detail=2.0, rough=0.5, distortion=0.0):
    t = nt.nodes.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = scale, detail
    t.inputs["Roughness"].default_value, t.inputs["Distortion"].default_value = rough, distortion
    nt.links.new(vec, t.inputs["Vector"])
    return t.outputs["Fac"]


def _math(nt, op, a, b=None):
    t = nt.nodes.new("ShaderNodeMath")
    t.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            t.inputs[i].default_value = v
        else:
            nt.links.new(v, t.inputs[i])
    return t.outputs[0]


def _range(nt, v, lo, hi, a=0.0, b=1.0):
    t = nt.nodes.new("ShaderNodeMapRange")
    t.inputs["From Min"].default_value, t.inputs["From Max"].default_value = a, b
    t.inputs["To Min"].default_value, t.inputs["To Max"].default_value = lo, hi
    nt.links.new(v, t.inputs["Value"])
    return t.outputs["Result"]


def _shade(nt, b, fac, dark=0.8, light=1.1):
    """The base colour, between `dark` and `light` times itself by `fac` (0 to 1)."""
    base = tuple(b.inputs["Base Color"].default_value)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*(c * dark for c in base[:3]), 1)
    mix.inputs["B"].default_value = (*(min(1.0, c * light) for c in base[:3]), 1)
    nt.links.new(fac, mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    return mix.outputs["Result"]


def _bump(nt, b, height, strength=0.2, distance=0.002):
    t = nt.nodes.new("ShaderNodeBump")
    t.inputs["Strength"].default_value, t.inputs["Distance"].default_value = strength, distance
    nt.links.new(height, t.inputs["Height"])
    nt.links.new(t.outputs["Normal"], b.inputs["Normal"])


def _sheen(b, weight, rough=0.5):
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = weight
        b.inputs["Sheen Roughness"].default_value = rough


def _done(m, kind):
    m["surface"] = kind
    return m


def leather(m, grain: float = 1.0):
    """Pebbled hide: cells about 7 mm across, darker between them; worn paler in patches a hand across, where
    it is also shinier."""
    b = _bsdf(m)
    nt = m.node_tree
    vec = _coords(nt)
    cells = nt.nodes.new("ShaderNodeTexVoronoi")
    cells.feature = "DISTANCE_TO_EDGE"
    cells.inputs["Scale"].default_value = 140.0 / grain
    nt.links.new(vec, cells.inputs["Vector"])
    edge = _range(nt, cells.outputs["Distance"], 0.0, 1.0, 0.0, 0.12)
    worn = _noise(nt, vec, 5.0, 3.0, 0.6)
    tone = _math(nt, "MULTIPLY", _range(nt, worn, 0.55, 1.0, 0.3, 0.75), _range(nt, edge, 0.82, 1.0))
    _shade(nt, b, tone, 0.7, 1.22)
    rough = float(b.inputs["Roughness"].default_value)
    nt.links.new(_range(nt, worn, rough + 0.12, rough - 0.1, 0.3, 0.75), b.inputs["Roughness"])
    _bump(nt, b, edge, 0.35, 0.0012)
    return _done(m, "leather")


def wood(m, along: str = "x", ring: float = 1.0):
    """Grain along one axis of the object ("x", "y" or "z"): long streaks of a darker tone, a faint ridge."""
    b = _bsdf(m)
    nt = m.node_tree
    stretch = {"x": (0.9, 14.0, 14.0), "y": (14.0, 0.9, 14.0), "z": (14.0, 14.0, 0.9)}[along]
    vec = _coords(nt, tuple(s * ring for s in stretch))
    streak = _noise(nt, vec, 2.2, 4.0, 0.62, 0.9)
    fine = _noise(nt, _coords(nt, tuple(s * 5 * ring for s in stretch)), 3.0, 2.0, 0.5)
    fac = _math(nt, "ADD", _math(nt, "MULTIPLY", streak, 0.8), _math(nt, "MULTIPLY", fine, 0.2))
    _shade(nt, b, _range(nt, fac, 0.0, 1.0, 0.32, 0.68), 0.62, 1.25)
    rough = float(b.inputs["Roughness"].default_value)
    nt.links.new(_range(nt, streak, rough - 0.08, rough + 0.1), b.inputs["Roughness"])
    _bump(nt, b, fac, 0.12, 0.001)
    return _done(m, "wood")


def planks(m, width: float = 0.14, length: float = 2.2, along: str = "y"):
    """Floorboards lying in the object's XY plane, running along `along`: each board its own tone, a dark gap
    between boards, grain down each."""
    b = _bsdf(m)
    nt = m.node_tree
    turn = (0.0, 0.0, 1.5707963) if along == "y" else (0.0, 0.0, 0.0)
    vec = _coords(nt, rot=turn)
    base = tuple(b.inputs["Base Color"].default_value)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset, br.squash = 0.37, 1.0
    br.inputs["Color1"].default_value = (*(c * 0.78 for c in base[:3]), 1)
    br.inputs["Color2"].default_value = (*(min(1.0, c * 1.2) for c in base[:3]), 1)
    br.inputs["Mortar"].default_value = (*(c * 0.25 for c in base[:3]), 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.004
    br.inputs["Mortar Smooth"].default_value = 0.3
    br.inputs["Bias"].default_value = 0.0
    br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = length, width
    nt.links.new(vec, br.inputs["Vector"])
    grain = _noise(nt, _coords(nt, (1.2, 22.0, 1.0), turn), 2.0, 4.0, 0.6, 0.8)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(br.outputs["Color"], mix.inputs["A"])
    shade = nt.nodes.new("ShaderNodeMix")
    shade.data_type = "RGBA"
    shade.inputs["A"].default_value, shade.inputs["B"].default_value = (0.72, 0.72, 0.72, 1), (1.12, 1.12, 1.12, 1)
    nt.links.new(_range(nt, grain, 0.0, 1.0, 0.3, 0.7), shade.inputs["Factor"])
    nt.links.new(shade.outputs["Result"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    rough = float(b.inputs["Roughness"].default_value)
    nt.links.new(_range(nt, grain, max(0.2, rough - 0.2), rough), b.inputs["Roughness"])
    gap = _math(nt, "SUBTRACT", 1.0, br.outputs["Fac"])
    _bump(nt, b, _math(nt, "ADD", gap, _math(nt, "MULTIPLY", grain, 0.08)), 0.5, 0.0015)
    return _done(m, "planks")


def cloth(m, weave: float = 1.0, sheen: float = 0.25):
    """A woven fabric: threads about 6 mm apart both ways, mottled a little, lit softly at its edges."""
    b = _bsdf(m)
    nt = m.node_tree
    vec = _coords(nt)
    waves = []
    for axis in ("X", "Y", "Z"):
        w = nt.nodes.new("ShaderNodeTexWave")
        w.wave_type, w.bands_direction = "BANDS", axis
        w.inputs["Scale"].default_value = 26.0 / weave
        nt.links.new(vec, w.inputs["Vector"])
        waves.append(w.outputs["Fac"])
    thread = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", waves[0], waves[1]), waves[2])
    mottle = _noise(nt, vec, 9.0, 3.0, 0.6)
    _shade(nt, b, _range(nt, mottle, 0.0, 1.0, 0.3, 0.7), 0.82, 1.12)
    _bump(nt, b, _math(nt, "ADD", thread, _math(nt, "MULTIPLY", mottle, 0.4)), 0.3, 0.001)
    _sheen(b, sheen)
    return _done(m, "cloth")


def pile(m, tuft: float = 1.0):
    """A rug: tufts a centimetre across, trodden paler and darker in patches."""
    b = _bsdf(m)
    nt = m.node_tree
    vec = _coords(nt)
    tufts = _noise(nt, vec, 95.0 / tuft, 2.0, 0.7)
    worn = _noise(nt, vec, 2.2, 3.0, 0.6)
    _shade(nt, b, _math(nt, "ADD", _math(nt, "MULTIPLY", tufts, 0.35), _math(nt, "MULTIPLY", _range(nt, worn, 0.0, 1.0, 0.3, 0.7), 0.65)), 0.72, 1.18)
    b.inputs["Roughness"].default_value = 0.95
    _bump(nt, b, tufts, 0.6, 0.003)
    return _done(m, "pile")


def plaster(m, patch: float = 1.0):
    """A painted wall or panel: patches a metre across a shade apart, and a roller's fine texture."""
    b = _bsdf(m)
    nt = m.node_tree
    vec = _coords(nt)
    patches = _noise(nt, vec, 1.6 / patch, 4.0, 0.6)
    peel = _noise(nt, vec, 110.0, 1.0, 0.5)
    _shade(nt, b, _range(nt, patches, 0.0, 1.0, 0.3, 0.7), 0.86, 1.1)
    rough = float(b.inputs["Roughness"].default_value)
    nt.links.new(_range(nt, patches, rough - 0.12, rough + 0.06, 0.3, 0.7), b.inputs["Roughness"])
    _bump(nt, b, peel, 0.12, 0.0006)
    return _done(m, "plaster")


def stone(m):
    """Cut stone: mottled in two sizes, pitted."""
    b = _bsdf(m)
    nt = m.node_tree
    vec = _coords(nt)
    big, small = _noise(nt, vec, 4.0, 5.0, 0.65), _noise(nt, vec, 60.0, 2.0, 0.6)
    _shade(nt, b, _math(nt, "ADD", _math(nt, "MULTIPLY", _range(nt, big, 0.0, 1.0, 0.3, 0.7), 0.7), _math(nt, "MULTIPLY", small, 0.3)), 0.78, 1.1)
    _bump(nt, b, small, 0.25, 0.001)
    return _done(m, "stone")


def brick(m, long: float = 0.22, high: float = 0.075):
    """Courses of brick on faces that stand up (the pattern is in the object's XZ and YZ planes), sooty."""
    b = _bsdf(m)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep, comb = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(_math(nt, "ADD", sep.outputs["X"], sep.outputs["Y"]), comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    base = tuple(b.inputs["Base Color"].default_value)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (*(c * 0.8 for c in base[:3]), 1)
    br.inputs["Color2"].default_value = (*(min(1.0, c * 1.5) for c in base[:3]), 1)
    br.inputs["Mortar"].default_value = (*(c * 0.45 for c in base[:3]), 1)
    br.inputs["Scale"].default_value, br.inputs["Mortar Size"].default_value = 1.0, 0.008
    br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = long, high
    nt.links.new(comb.outputs[0], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    _bump(nt, b, _math(nt, "SUBTRACT", 1.0, br.outputs["Fac"]), 0.6, 0.003)
    return _done(m, "brick")


def metal(m):
    """Metal that has been handled: a shine that is not even."""
    b = _bsdf(m)
    nt = m.node_tree
    smear = _noise(nt, _coords(nt), 14.0, 3.0, 0.6)
    rough = float(b.inputs["Roughness"].default_value)
    nt.links.new(_range(nt, smear, max(0.08, rough - 0.12), rough + 0.2, 0.3, 0.7), b.inputs["Roughness"])
    _shade(nt, b, _range(nt, smear, 0.0, 1.0, 0.3, 0.7), 0.85, 1.08)
    return _done(m, "metal")


KINDS = {"leather": leather, "wood": wood, "planks": planks, "cloth": cloth, "pile": pile, "plaster": plaster,
         "stone": stone, "brick": brick, "metal": metal}


def dress(plan: dict) -> list[str]:
    """Give each named material its surface: {"leather": ["leather", "leather_dark"], "wood": [("wood", {"along":
    "y"})]}. A name matches a material and its numbered copies ("wood.001"). One that is not in the scene, or
    that already has a surface, is passed over. Returns the names it changed."""
    changed = []
    for kind, names in plan.items():
        for item in names:
            name, more = (item, {}) if isinstance(item, str) else item
            for m in D.materials:
                if (m.name == name or m.name.rsplit(".", 1)[0] == name) and not m.get("surface"):
                    KINDS[kind](m, **more)
                    changed.append(m.name)
    return changed
