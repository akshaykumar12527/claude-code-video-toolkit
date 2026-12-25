"""Small things that stand on a shelf: a clock, a framed photograph, a model brought in from a file (runs
inside Blender).

A room reads as lived in by what is on its mantel. Each function here makes one thing at its real size under an
empty at `loc`, standing on z = 0 of that empty and facing -y (the room, in a set laid out from its back wall);
`turn` swings it round, in degrees. A room places them (`drawing_room` takes them as "ornaments").

    clock(parent, loc, face=None, hands=(10, 9))   a square wooden mantel clock on two brass feet
    photo(parent, loc, image, height=0.18)         a photograph in a standing frame, leaning back on a strut
    model(parent, loc, path, height=0.3)           a GLB or glTF model, scaled to that height
"""
from __future__ import annotations

import math

import bmesh
import bpy

import surfaces
from kit import R, box, cyl, empty, mat, mesh_obj

D = bpy.data
creatures: dict = {}   # a living model's Creature, by the name of its root
FRAMES = {"silver": ("#B9B6AE", 0.28, 0.9), "gilt": ("#B8924A", 0.35, 0.9), "dark": ("#2A211C", 0.5, 0.0),
          "wood": ("#5A3B26", 0.45, 0.0)}


def picture_mat(name, path, rough: float = 0.3):
    """A printed picture: lit by the room as paper is (unlike kit.media, which glows as a screen does)."""
    m = mat(name, (0.8, 0.8, 0.8), rough)
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension = D.images.load(str(path), check_existing=True), "EXTEND"
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def _sheet(name, w, h, m, parent, loc=(0, 0, 0), round_: bool = False):
    """A flat picture facing -y, its bottom edge on z = 0 of `loc` (or a disc of diameter w round it), with the
    picture the right way round to whoever stands in front of it."""
    bm = bmesh.new()
    if round_:
        made = bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=True, segments=48, radius=w / 2)["verts"]
        bmesh.ops.rotate(bm, verts=made, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(R(90), 3, "X"))
        lo_x, lo_z, h = -w / 2, -w / 2, w
    else:
        bm.faces.new([bm.verts.new(p) for p in ((-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h))])
        lo_x, lo_z = -w / 2, 0.0
    bm.normal_update()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = ((co.x - lo_x) / w, (co.z - lo_z) / h)
    return mesh_obj(name, bm, m, parent, loc, smooth=False)


def clock(parent, loc, face=None, hands=(10, 9), size: float = 0.13, turn: float = 0.0):
    """A mantel clock: a square block of walnut with a brass ring round a white dial, tipped back on two brass
    feet. `face` is a picture of a dial, hands and all; without one the dial is drawn with ticks and hands at
    `hands` (hour, minute)."""
    root = empty("mantel_clock", parent, loc, (0, 0, R(turn)))
    tip = empty("mantel_clock_tip", root, (0, 0.012, 0.004), (R(-7), 0, 0))
    s = size
    walnut = surfaces.wood(mat("clock_walnut", "#5B3620", 0.38), along="x", ring=6.0)
    brass = surfaces.metal(mat("clock_brass", "#B8924A", 0.25, 0.95))
    box("mantel_clock_case", (s, s * 0.36, s), walnut, tip, (0, 0, s / 2 + 0.012), bevel=s * 0.11)
    front = -s * 0.18
    cyl("mantel_clock_ring", s * 0.385, 0.012, brass, tip, (0, front - 0.002, s / 2 + 0.012), (R(90), 0, 0), seg=48, smooth=True)
    zc = s / 2 + 0.012
    if face:
        _sheet("mantel_clock_dial", s * 0.7, 0, picture_mat("clock_face", face, 0.25), tip, (0, front - 0.0085, zc), round_=True)
    else:
        white, ink = mat("clock_dial", "#F1ECE0", 0.4), mat("clock_ink", "#17181A", 0.5)
        cyl("mantel_clock_dial", s * 0.35, 0.002, white, tip, (0, front - 0.0085, zc), (R(90), 0, 0), seg=48)
        for i in range(12):
            a = i * math.pi / 6
            long = s * (0.05 if i % 3 == 0 else 0.028)
            r = s * 0.31 - long / 2
            box("mantel_clock_tick", (s * 0.012, 0.001, long), ink, tip, (math.sin(a) * r, front - 0.0098, zc + math.cos(a) * r), (0, -a, 0))
        hour, minute = hands
        for a, long, wide in (((hour % 12 + minute / 60) * math.pi / 6, s * 0.17, s * 0.02), (minute * math.pi / 30, s * 0.26, s * 0.013)):
            box("mantel_clock_hand", (wide, 0.001, long), ink, tip, (math.sin(a) * long / 2, front - 0.0108, zc + math.cos(a) * long / 2), (0, -a, 0))
        cyl("mantel_clock_boss", s * 0.022, 0.004, brass, tip, (0, front - 0.011, zc), (R(90), 0, 0), seg=16)
    for sx in (-1, 1):
        cyl("mantel_clock_foot", 0.006, 0.03, brass, tip, (sx * s * 0.27, -s * 0.08, 0.004), (R(-25), 0, 0), seg=12)
    return root


def photo(parent, loc, image, height: float = 0.18, frame: str = "silver", turn: float = 0.0, border: float = 0.022):
    """A photograph in a standing frame of `frame` ("silver", "gilt", "dark" or "wood"), leaning back on a strut.
    `height` is the picture's own; its width follows the image."""
    if frame not in FRAMES:
        raise ValueError(f'a photo frame is one of {", ".join(FRAMES)} (not {frame!r})')
    img = D.images.load(str(image), check_existing=True)
    w = height * img.size[0] / max(1, img.size[1])
    root = empty("photo_frame", parent, loc, (0, 0, R(turn)))
    lean = empty("photo_frame_lean", root, (0, 0, 0), (R(-11), 0, 0))
    tone, rough, metal = FRAMES[frame]
    m = mat("photo_frame_" + frame, tone, rough, metal)
    if metal:
        surfaces.metal(m)
    elif frame == "wood":
        surfaces.wood(m, along="x", ring=5.0)
    outer_w, outer_h = w + 2 * border, height + 2 * border
    parts = [((outer_w, 0.016, border), (0, 0, border / 2)), ((outer_w, 0.016, border), (0, 0, outer_h - border / 2)),
             ((border, 0.016, height), (-outer_w / 2 + border / 2, 0, outer_h / 2)),
             ((border, 0.016, height), (outer_w / 2 - border / 2, 0, outer_h / 2))]
    for i, (size, at) in enumerate(parts):
        box("photo_frame_side", size, m, lean, at, bevel=0.004)
    box("photo_frame_back", (outer_w - 0.006, 0.004, outer_h - 0.006), mat("photo_frame_backing", "#2B2622", 0.8), lean, (0, 0.004, outer_h / 2))
    _sheet("photo_picture", w, height, picture_mat("photo_" + img.name, image, 0.22), lean, (0, -0.001, border))
    strut = outer_h * 0.8
    box("photo_frame_strut", (0.03, 0.004, strut), m, root, (0, math.sin(R(11)) * outer_h * 0.42 + 0.02, strut / 2 * math.cos(R(14))), (R(14), 0, 0))
    return root


def model(parent, loc, path, height: float = 0.3, turn: float = 0.0, rough: float | None = None, alive: dict | None = None):
    """A model from a GLB or glTF file (a scanned or generated ornament), scaled so that it stands `height` tall,
    its lowest point on z = 0 of `loc` and its middle over it. `rough` overrides how shiny its materials are.
    `alive` makes a sitting animal of it (creature.py: the points on it that move); its Creature is then
    `creatures[root.name]`."""
    before = set(D.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in D.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        raise ValueError(f"no mesh in {path}")
    bpy.context.view_layer.update()
    from mathutils import Vector
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    k = height / max(1e-6, hi.z - lo.z)
    if alive:   # (its points are measured from the middle of its footprint, in heights: into the mesh's own space)
        import creature
        from mathutils import Matrix
        body = max(meshes, key=lambda o: len(o.data.vertices))
        space = Matrix.Translation(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) @ Matrix.Scale(hi.z - lo.z, 4)
        to_mesh = body.matrix_world.inverted() @ space
    root = empty("ornament", parent, loc, (0, 0, R(turn)))
    inner = empty("ornament_fit", root, (-(lo.x + hi.x) / 2 * k, -(lo.y + hi.y) / 2 * k, -lo.z * k))
    inner.scale = (k, k, k)
    for o in new:
        if o.parent is None:
            o.parent = inner
        if o.type == "MESH":
            o.name = "ornament_" + o.name
            if rough is not None:
                for slot in o.material_slots:
                    b = slot.material and slot.material.node_tree and slot.material.node_tree.nodes.get("Principled BSDF")
                    if b and not b.inputs["Roughness"].is_linked:
                        b.inputs["Roughness"].default_value = rough
    if alive:
        marks = {k_: v for k_, v in alive.items() if k_ not in ("looks", "seed")}   # (a point it has not got is named)
        creatures[root.name] = creature.alive(body, marks, to_mesh, int(alive.get("seed", 0)))
    return root


def _lathe(name, profile, m, parent=None, loc=(0, 0, 0), seg=40, caps=True):
    """A shape turned round z from (radius, height) points."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)]
             for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        if caps and profile[rings.index(ring)][0] > 1e-5:
            bm.faces.new(ring[::-1] if flip else ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, m, parent, loc)


def pint(parent, loc, full: float = 0.5, height: float = 0.16):
    """A pint of stout in a tulip glass, drunk down to `full` of the way up (1 is untouched): black beer, a
    cream head on it, rings of foam left on the glass above (one for each mouthful), and the glass itself."""
    root = empty("pint", parent, loc)
    k = height / 0.16
    shape = [(0.029, 0.0), (0.031, 0.012), (0.036, 0.06), (0.043, 0.105), (0.042, 0.128), (0.041, 0.16)]

    def radius(z):
        for (r0, z0), (r1, z1) in zip(shape, shape[1:]):
            if z <= z1:
                return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return shape[-1][0]
    full = min(1.0, max(0.05, full))
    top = 0.146 * full            # (the top of the beer's head)
    beer = max(0.008, top - 0.014)
    stout = mat("pint_stout", (0.012, 0.008, 0.007), 0.35)   # (not a mirror: a shiny black showed the lamps, not the beer)
    sb = stout.node_tree.nodes["Principled BSDF"]
    if "Specular IOR Level" in sb.inputs:
        sb.inputs["Specular IOR Level"].default_value = 0.2
    head = mat("pint_head", (0.93, 0.86, 0.7), 0.75)
    glass = mat("pint_glass", (0.86, 0.9, 0.9), 0.03)
    b = glass.node_tree.nodes["Principled BSDF"]
    b.inputs["Alpha"].default_value = 0.14
    if hasattr(glass, "surface_render_method"):
        glass.surface_render_method = "BLENDED"
    else:
        glass.blend_method = "BLEND"
    # (the beer is the glass's own shape up to where it stands, as pub.py's pint is: a clear shell over black
    # read as frosted white. Only the empty part above is see-through.)
    below = [(r, z) for r, z in shape if z < beer] + [(radius(beer), beer)]
    above = [(radius(top), top)] + [(r, z) for r, z in shape if z > top]
    _lathe("pint_stout", [(r * k, z * k) for r, z in below], stout, root)
    _lathe("pint_head", [(radius(beer) * k, beer * k), (radius(top) * k, top * k)], head, root)
    _lathe("pint_glass", [(r * k, z * k) for r, z in above], glass, root, caps=False).visible_shadow = False
    z = top + 0.022
    while z < 0.146:              # (lacing: a thin ring of foam at each level the beer stood at)
        _lathe("pint_lace", [(radius(z) * k - 0.001, z * k), (radius(z + 0.005) * k - 0.001, (z + 0.005) * k)], head, root, caps=False)
        z += 0.03
    return root


def laptop(parent, loc, screen=None, open_deg: float = 108.0, turn: float = 0.0, strength: float = 1.6, logo=None):
    """A slim aluminium laptop, open, its keyboard to -y (whoever sits at it) and its screen facing them.
    `screen` is a picture or a clip for the display; without one it shows a dark desktop that glows a little.
    `logo` is a picture with a clear background for the middle of the lid's back, shown as polished metal."""
    from kit import media
    root = empty("laptop", parent, loc, (0, 0, R(turn)))
    w, d, t = 0.312, 0.221, 0.011
    alu = surfaces.metal(mat("laptop_alu", "#B9BBBE", 0.32, 0.9))
    dark = mat("laptop_keys", "#16171A", 0.5)
    box("laptop_base", (w, d, t), alu, root, (0, 0, t / 2), bevel=0.004)
    box("laptop_keyboard", (w * 0.86, d * 0.46, 0.0012), dark, root, (0, d * 0.13, t + 0.0003))
    box("laptop_pad", (w * 0.36, d * 0.3, 0.0008), mat("laptop_pad", "#A9ABAE", 0.25, 0.9), root, (0, -d * 0.3, t + 0.0002))
    hinge = empty("laptop_hinge", root, (0, d / 2 - 0.004, t), (R(open_deg - 90), 0, 0))
    box("laptop_lid", (w, 0.005, d), alu, hinge, (0, 0.0025, d / 2), bevel=0.002)
    box("laptop_bezel", (w - 0.006, 0.001, d - 0.006), dark, hinge, (0, -0.0006, d / 2))
    sw, sh = w - 0.022, d - 0.026
    if screen:
        m = media("laptop_screen", screen, strength)
    else:
        m = mat("laptop_screen", (0, 0, 0), 0.3, emit=0.5 * strength, emit_color="#1C2A44")
    _sheet("laptop_screen", sw, sh, m, hinge, (0, -0.0013, (d - sh) / 2))
    if logo:
        lm = mat("laptop_logo", "#F2F3F5", 0.22, 0.6)   # (a mirror showed the dark room: this catches the lamps)
        nt = lm.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image, tex.extension = D.images.load(str(logo), check_existing=True), "CLIP"
        nt.links.new(tex.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
        if hasattr(lm, "surface_render_method"):
            lm.surface_render_method = "DITHERED"
        else:
            lm.blend_method = "HASHED"
        side = d * 0.3
        turned = empty("laptop_logo_at", hinge, (0, 0.0056, d / 2 - side / 2), (0, 0, R(180)))
        _sheet("laptop_logo", side, side, lm, turned).visible_shadow = False
    return root
