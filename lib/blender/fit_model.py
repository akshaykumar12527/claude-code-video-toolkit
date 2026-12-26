"""Fit a generated character model to the ClayPerson rig (runs inside Blender). Experimental.

    uv run tools/blender_render.py fit --model puppet.glb --fit fit.json --out fitted.blend --preview dir

The input is one textured mesh of a standing character in an A-pose, facing -Y, feet on the ground (what an
image-to-3D service returns from a front view). The output is a .blend holding `model_body`: the same mesh, still
standing in its A-pose, with a vertex group per rig bone, the head on the neck bone, where its joints are and where
its face is. A cast entry names that file with "model"; the rig is built on those joints and its bones pose the
model (sitting included), so every verb of the rig drives it.

How: a clean clay body is baked on the model's own joints and weighted by bone heat (which fails on generated
meshes: they are triangle soup with open seams); its weights are copied to the model by nearest surface.

The model keeps its own shape and proportions: it is only scaled as a whole (`scale`) and stood on the floor.
The head is everything that is not clothing above `clothes.below`: clothing is told by colour, so a beard that
hangs over a collar stays with the head. The model's painted eyes and brows are erased (texture filled with the
skin round them, surface smoothed), because the rig's own eyes and brows are placed there and move.

fit.json (metres, in the model's own space; side joints once, for the character's left, measured from centre_x):
    {"centre_x": 0.015, "scale": 1.3, "faces": 150000, "gamma": 0.8,
     "joints": {"pelvis": [x, y, z], "neckb", "necktop", "sh", "el", "wr", "tip", "hip", "kn", "an", "toe"},
     "clothes": {"below": 1.30, "above": 1.45, "sample": [x0, x1, z0, z1], "tolerance": 0.12, "dark": 0.05},
     "face": {"eyes": [[x, z], [x, z]], "eye_size": [w, h], "brows": [[x, z], [x, z]], "brow_size": [w, h],
              "mouth": [x, z], "mouth_width": w, "half_width": w, "moustache": true, "chin": z}}
The optional "blend_bare_wrist": true in "hands" spreads the turn across each exposed wrist.
It leaves a hand under a sleeve alone.
Eyes and brows are the character's right, then left, as seen from the front.
Optional: "joints_right": {"el": [x, y, z], ...}, a right-side joint where the model is not symmetrical, written
as the left is (x positive). And "hands": {"model": "open_hands.glb", "scale": 0.7, "smooth": [[along, out_of_palm, across, radius]],
"hue": 0.05, "donor_hue": 0.1} (hue: how near the fingertips' hue counts as skin, 0.1 unless given; lower it for
brown or tan sleeves; donor_hue: the same for the hands model, `hue` unless given; "light": 0.6 and "donor_light"
leave out what is under that share of the fingertips' brightness, for a dark sleeve of skin's own hue; the hands
model may be the body's own model when its fingers are apart; "wrist": 0.21 puts a bare arm's wrist that far up
from the fingertips, where the arm's narrowest slice is not the wrist)
(hands.py: the donor's hands are sized to the body's own unless `scale` says, the wrist joint moves to the cuff
whatever `wr` says, and `smooth` flattens a lump on both hands, in cm from the middle of the knuckle row), and in
"face", "brows_hidden": [0] for a brow under a fringe. "lid": 0.3 rests the upper lids over that share of the eye
(hooded eyes; without it the rig's eyes are wide open at rest).
"skirt": 0.15 says the model wears a long skirt or dress with its hem at that height: the cloth above the hem
shares the two legs' weights and is not cut between them (without it the fit parts the legs, and a skirt shows a
slit up the front and the back).
"elbow_band": 0.06 keeps the blend between the upper arm and the forearm to that many metres at the elbow (a
thick sleeve otherwise bends over 14 cm or so, as a hose: the point shows it). Off unless given.
"armpit_blend": 0.08 is for an arm modelled against the body (a thick bare arm, a wide sleeve): from that many
metres under the shoulder joint down to the elbow the weights between arm and body are spread over the skin
round the join, which otherwise stretches 13x across one edge when the arm comes down. Off unless given.
"arm_on_chest": 0.25 (the default) ends an arm's weight that far in from the shoulder joint across the trunk, in
thicknesses of the upper sleeve. Without it (0) arms brought down to a lap take the chest with them and a jumper
dents (the check's skin.dent_deg, which fails over 8).
"shoulder_blend": 0.35 (the default) then spreads the change from trunk to arm along the surface of the shoulder,
from that many sleeve thicknesses in from the joint to 0.45 of the way to the elbow. Without it (0) the cut folds
in a crease from the top of the shoulder to the armpit and stretches the back of the armpit
(docs/blender/characters.md).
"use_fitted_collar": true uses the measured collar to protect the neck during the shoulder blend.
By default the blend protects vertices with copied neck weight of at least one percent.
"arm_twist": true (the default) spreads the upper arm's turn about its own length from 0.15 to 0.8 of the way to
the elbow, on a `shoulder` bone that swings and does not turn. Without it (false) hands in a lap spin the cap of
the sleeve at the shoulder, which reads as a ball with a corner over it.
"clothes", "join": 0.018 is the width (m) of the blend between the rigid head and the collar under it.
"face", "brow_tilt": 0.9 tilts a kept painted brow's skin further with the control (0.6 by default) and "iris_in": 0.55
limits how far a kept painted iris slides toward the nose at a full glance (0.85 of its radius by default);
"face", "paint": "keep" leaves the painted face on the model and cuts the eyes that move from it (facepaint.py):
for a face painted nearer to life than a cartoon, where the rig's own eyes would be twice the size and stare.
With that option, "centre_gaze": true eases an inward stare on a painted pair that should look ahead.
Omit it for an intentional close focus.
On a kept face, "lid_colour": [r, g, b] uses this unlit skin colour for the shut lids. Use sRGB values
between zero and one. Omit it to sample the skin above each eye.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import facepaint  # noqa: E402
import hands as hand_graft  # noqa: E402
from character import skeleton  # noqa: E402

D = bpy.data
BONES = [("spine", "pelvis", "neckb"), ("neck", "neckb", "necktop")]
for _sd in "LR":
    BONES += [("upper." + _sd, "sh" + _sd, "el" + _sd), ("fore." + _sd, "el" + _sd, "wr" + _sd),
              ("hand." + _sd, "wr" + _sd, "tip" + _sd), ("thigh." + _sd, "hip" + _sd, "kn" + _sd),
              ("shin." + _sd, "kn" + _sd, "an" + _sd), ("foot." + _sd, "an" + _sd, "toe" + _sd)]
PARENT = {"neck": "spine", "upper": "spine", "fore": "upper", "hand": "fore", "thigh": "hips", "shin": "thigh",
          "foot": "shin"}


def only(*obs):
    bpy.context.view_layer.update()  # (an object removed since the last update is still listed, as None)
    for o in bpy.context.view_layer.objects:
        if o:
            o.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]


def images_of(ob):
    return [n.image for m in ob.data.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]


def base_colour(ob):
    return next(n.image for n in ob.data.materials[0].node_tree.nodes
                if n.type == "TEX_IMAGE" and n.outputs[0].links and n.outputs[0].links[0].to_socket.name == "Base Color")


def pixels_of(img):
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4)


def front_y(ob, x, z):
    """Where a ray from the front, at (x, z), meets the model."""
    hit, at, _, _ = ob.ray_cast(Vector((x, -10, z)), Vector((0, 1, 0)))
    if not hit:
        raise SystemExit(f"fit: nothing on the model at x {x}, z {z}")
    return at.y


def _in_triangle(pts, a, b, c, pad):
    """Which of `pts` (n x 2, texels) lie inside triangle abc or within `pad` texels of its edges."""
    inside = np.ones(len(pts), dtype=bool)
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if abs(area) < 1e-9:
        return np.zeros(len(pts), dtype=bool)
    for p, q in ((a, b), (b, c), (c, a)):
        e = q - p
        n = np.hypot(*e)
        if n < 1e-9:
            continue
        side = ((e[0] * (pts[:, 1] - p[1]) - e[1] * (pts[:, 0] - p[0])) / n) * np.sign(area)
        inside &= side > -pad
    return inside


def erase(ob, shapes):
    """Take painted features off the model: `shapes` are ellipses (x, z, rx, rz) on its front. Their texels take
    the median of the ring round each, in every texture, and the surface under them is smoothed flat."""
    me = ob.data
    uv = me.uv_layers.active.data
    imgs = [(img, pixels_of(img)) for img in images_of(ob)]
    base = pixels_of(base_colour(ob))
    bh, bw = base.shape[:2]

    def colour(poly):  # a face's own colour: the base colour under its corners and its middle
        at = np.array([uv[li].uv for li in poly.loop_indices])
        at = np.vstack([at, at.mean(axis=0)])
        return base[np.clip((at[:, 1] * bh).astype(int), 0, bh - 1), np.clip((at[:, 0] * bw).astype(int), 0, bw - 1), :3].mean(axis=0)

    bm_verts = set()
    for x, z, rx, rz in shapes:
        y0 = front_y(ob, x, z)
        inside, ring = [], []
        for poly in me.polygons:
            c = poly.center
            if c.y > y0 + 0.04 or c.y < y0 - 0.03:  # (not the back of the head, nor a fringe hanging in front)
                continue
            d = ((c.x - x) / rx) ** 2 + ((c.z - z) / rz) ** 2
            if d <= 1:
                inside.append(poly)
            elif d <= 2.2:
                ring.append(poly)
        # painted lines that run on past the shape (lashes at the corner of an eye) go with it: faces of the ring
        # that are dark beside its skin, and dark in every channel (hair at a temple is dark too, but it is a
        # colour: its strongest channel is as bright as skin's)
        shade = np.array([colour(poly) for poly in ring]) if ring else np.zeros((0, 3))
        if len(shade):
            skin = np.median(shade[shade.sum(axis=1) >= np.median(shade.sum(axis=1))], axis=0)
            lines = (shade.sum(axis=1) < 0.55 * skin.sum()) & (shade.max(axis=1) < 0.55 * skin.max())
            inside += [poly for poly, dark in zip(ring, lines) if dark]
            ring = [poly for poly, dark in zip(ring, lines) if not dark]
        for img, px in imgs:
            h, w = px.shape[:2]
            at = np.array([[uv[li].uv[0] * w, uv[li].uv[1] * h] for poly in ring for li in poly.loop_indices])
            ring_px = px[np.clip(at[:, 1].astype(int), 0, h - 1), np.clip(at[:, 0].astype(int), 0, w - 1)]
            # the skin round it: the brighter half of the ring (blush, lashes and a fringe are darker than skin)
            light = ring_px[:, :3].sum(axis=1)
            fill = np.median(ring_px[light >= np.median(light)], axis=0)
            for poly in inside:
                t = np.array([[uv[li].uv[0] * w, uv[li].uv[1] * h] for li in poly.loop_indices])
                x0, x1 = int(max(0, t[:, 0].min() - 2)), int(min(w - 1, t[:, 0].max() + 2))
                z0, z1 = int(max(0, t[:, 1].min() - 2)), int(min(h - 1, t[:, 1].max() + 2))
                # the texels in the face, padded by a texel or two for the seams (not its whole box: a large
                # triangle's box reaches into other parts of the texture, such as an eye beside a fringe)
                gx, gz = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(z0, z1 + 1) + 0.5)
                pts = np.stack([gx.ravel(), gz.ravel()], axis=1)
                keep = np.zeros(len(pts), dtype=bool)
                for i in range(1, len(t) - 1):  # (a fan of triangles over the face)
                    keep |= _in_triangle(pts, t[0], t[i], t[i + 1], 2.0)
                sub = px[z0:z1 + 1, x0:x1 + 1]
                sub[keep.reshape(sub.shape[:2])] = fill
        bm_verts.update(v for poly in inside for v in poly.vertices)
    for img, px in imgs:
        img.pixels.foreach_set(px.ravel())
        img.update()
        img.pack()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    verts = [bm.verts[i] for i in bm_verts]
    for _ in range(30):
        bmesh.ops.smooth_vert(bm, verts=verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(me)
    bm.free()


def load_donor(path: Path, centre_x: float | None):
    """A second model of the same character, as made (for its hands): one mesh, centred the same way."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        raise SystemExit(f"{path} has no mesh")
    only(*meshes)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in new:
        if o is not ob:
            D.objects.remove(o)
    xs = [v.co.x for v in ob.data.vertices]
    ob.data.transform(Matrix.Translation((-(centre_x if centre_x is not None else (min(xs) + max(xs)) / 2), 0, 0)))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def mend(ob) -> dict:
    """Take the slivers off a welded model. A generator leaves a few stray triangles standing on the surface
    like fins (an edge shared by three faces, the third with an open edge) and pinholes a millimetre across.
    Under cloth nobody sees them; on a face they render as a dark triangle at a temple or a shard by an eye,
    whichever way the light falls on the fin. The fins are deleted and the pinholes closed. Returns the counts,
    and how many open edges are left (a real opening, such as a sleeve's end, is left alone)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    fins = 0
    for _ in range(4):
        loose = {f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces
                 if any(x.is_boundary for x in f.edges)}
        if not loose:
            break
        fins += len(loose)
        bmesh.ops.delete(bm, geom=list(loose), context="FACES")
    seen, holes = set(), []
    for e in [e for e in bm.edges if e.is_boundary]:
        if e in seen:
            continue
        ring, stack = [], [e]
        seen.add(e)
        while stack:
            x = stack.pop()
            ring.append(x)
            for v in x.verts:
                for y in v.link_edges:
                    if y.is_boundary and y not in seen:
                        seen.add(y)
                        stack.append(y)
        holes.append(ring)
    small = [r for r in holes if len(r) <= MEND_EDGES and
             max((a.verts[0].co - b.verts[0].co).length for a in r for b in r) < MEND_SIZE]
    if small:
        bmesh.ops.holes_fill(bm, edges=[e for r in small for e in r], sides=MEND_EDGES)
    stray = [v for v in bm.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context="VERTS")
    left = sum(1 for e in bm.edges if e.is_boundary)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return {"fins": fins, "pinholes": len(small), "open_edges": left}


PAINT_LOST_LIMIT = 0.002  # the share of faces that may be painted from the wrong part of the texture after the reduction
MEND_EDGES = 8      # a hole with no more edges than this round it, and
MEND_SIZE = 0.006   # no wider than this (m), is a pinhole the generator left, and is closed


def face_shapes(face):
    m = 1.35  # a margin: the painted edge is soft
    out = [(x, z, face["eye_size"][0] / 2 * m, face["eye_size"][1] / 2 * m) for x, z in face["eyes"]]
    hidden = set(face.get("brows_hidden", []))  # (a brow under a fringe: nothing painted there to take off)
    return out + [(x, z, face["brow_size"][0] / 2 * 1.15, face["brow_size"][1] / 2 * 1.9)
                  for i, (x, z) in enumerate(face["brows"]) if i not in hidden]


def load_model(path: Path, centre_x: float, faces: int, face: dict):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit(f"{path} has no mesh")
    only(*meshes)
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.parent = None
    ob.location.x -= centre_x
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o is not ob:
            D.objects.remove(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)  # the importer splits vertices at UV seams
    bpy.ops.object.mode_set(mode="OBJECT")
    mended = mend(ob)
    print(f"fit: mesh, {mended['fins']} stray faces standing on the surface removed, {mended['pinholes']} pinholes "
          f"closed, {mended['open_edges']} open edges left")
    marks = {"eyes": [(x - centre_x, front_y(ob, x - centre_x, z), z) for x, z in face["eyes"]],
             "brows": [(x - centre_x, front_y(ob, x - centre_x, z), z) for x, z in face["brows"]],
             "mouth": (face["mouth"][0] - centre_x, front_y(ob, face["mouth"][0] - centre_x, face["mouth"][1]),
                       face["mouth"][1])}
    # the painted face is read before anything is taken off it: `check` holds the rig's face against it, and
    # with "paint": "keep" the paint stays and the eyes that move are cut from it (facepaint.py)
    bpy.context.view_layer.update()
    seen = facepaint.measure(ob, face, centre_x)
    for line in facepaint.words(seen):
        print(f"fit: painted face, {line}")
    keep = face.get("paint") == "keep"
    if keep and not all(seen["eyes"]):
        raise SystemExit('fit: "paint": "keep" needs a painted eye on each side (white beside an iris) and found '
                         "none on one: check the fit's eyes are on the model's eyes, or leave paint out")
    if not keep:
        erase(ob, [(x - centre_x, z, rx, rz) for x, z, rx, rz in face_shapes(face)])
    if len(ob.data.polygons) > faces:
        # (thinned inside the islands of its texture, never across their seams: hands.reduce says why)
        was, made = hand_graft.surface(ob), len(ob.data.polygons)
        held = hand_graft.reduce(ob, faces)
        lost = hand_graft.paint_lost(ob, was)
        print(f"fit: mesh, reduced from {made} to {len(ob.data.polygons)} faces with {held} vertices on the "
              f"texture's seams left alone; {100 * lost:.2f}% of the faces are painted from the wrong place")
        if lost > PAINT_LOST_LIMIT:
            print(f"fit: FAIL mesh, {100 * lost:.1f}% of the faces lost their paint in the reduction (limit "
                  f"{100 * PAINT_LOST_LIMIT:.1f}%): shards of the wrong colour will show, worst on the face")
    for poly in ob.data.polygons:
        poly.use_smooth = True
    ob.name = "model_body"
    return ob, marks, seen


def recolour(body, rules, gamma=None) -> list:
    """Shift parts of the model's own paint to a colour read off a photo. Each rule is {"name", "sample":
    [x0, x1, z0, z1] (a patch on the model's front where the part is, in the model's metres), "to": a hex colour,
    "tolerance", "above", "below" (heights the part lies between), "keep": 0 to 1, "fill": texels}. Every texel between those
    heights whose colour is within `tolerance` of the patch's takes the new colour, as much lighter or darker
    than it as the texel was than the patch (so strands and stubble keep their shading), fading out to nothing at
    1.6 times the tolerance. `keep` leaves that share of the old colour in. Rules
    paint in the order given and none repaints what an earlier one moved, so put the small part first (the grey
    of a chin before the beard round it). `fill` closes gaps up to that many
    texels across in what was moved: stubble painted as dots of hair colour on skin goes dark as dots, with the
    skin left pale between them, and reads as pepper. `edge` (texels, 2 unless given, 0 for none) redraws the
    part's outline as a smooth line, and a rule with `above` or `below` ends over 2 cm of height. Returns what
    each rule changed."""
    me = body.data
    uv = me.uv_layers.active.data
    co = np.array([v.co for v in me.vertices])
    images = {}
    for i, m in enumerate(me.materials):
        img = next((n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and n.outputs[0].links
                    and n.outputs[0].links[0].to_socket.name == "Base Color"), None)
        if img:
            images[i] = (img, pixels_of(img))
    lum = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    done = []
    def patch_colour(rule):
        x0, x1, z0, z1 = rule["sample"]
        img, px = images[0]
        h, w = px.shape[:2]
        patch = []
        for poly in me.polygons:
            c = poly.center
            if poly.material_index == 0 and x0 < c.x < x1 and z0 < c.z < z1 and c.y < 0 and poly.normal.y < -0.3:
                at = np.array([uv[li].uv for li in poly.loop_indices]).mean(axis=0)
                patch.append(px[min(h - 1, int(at[1] % 1 * h)), min(w - 1, int(at[0] % 1 * w)), :3].copy())
        if not patch:
            raise SystemExit(f"fit: recolour {rule.get('name', '')}: nothing on the model's front in its sample {rule['sample']}")
        return np.median(np.array(patch), axis=0)

    # every rule's patch is read before any rule paints: a rule's patch may lie in what an earlier one moves
    samples = [patch_colour(rule) for rule in rules]
    touched = {i: np.zeros(px.shape[:2], dtype=bool) for i, (_, px) in images.items()}
    def soften(a, inside, sigma):
        """`a` blurred by `sigma` texels, counting only texels `inside` (so the unpainted ground between the
        texture's patches does not thin a mask along every seam)."""
        r = max(1, int(round(2.5 * sigma)))
        k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2).astype(np.float32)
        num, den = a * inside, inside.astype(np.float32)
        for axis in (0, 1):
            num = sum(k[j + r] * np.roll(num, j, axis=axis) for j in range(-r, r + 1))
            den = sum(k[j + r] * np.roll(den, j, axis=axis) for j in range(-r, r + 1))
        return np.where(den > 1e-6, num / np.maximum(den, 1e-6), 0.0)

    for rule, was in zip(rules, samples):
        lo, hi = rule.get("above", -1e9), rule.get("below", 1e9)
        tol = float(rule.get("tolerance", 0.12))
        to = np.array([int(rule["to"].lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)
        if gamma:  # the whole texture is lightened afterwards: aim at what will come out as `to`
            to = to ** (1 / float(gamma))
        keep = float(rule.get("keep", 0))
        zs = co[:, 2]
        # (a rule ends over 2 cm of height, not on a line: cut off face by face, a beard that stops under the
        # hair ended in teeth the shape of the mesh's triangles)
        band = 0.02 if lo > -1e8 or hi < 1e8 else 0.0
        total = 0
        moved = {i: np.zeros(px.shape[:2], dtype=np.float32) for i, (_, px) in images.items()}
        within = {i: np.zeros(px.shape[:2], dtype=bool) for i, (_, px) in images.items()}
        for poly in me.polygons:
            if poly.material_index not in images:
                continue
            z = zs[list(poly.vertices)]
            if z.max() < lo - band / 2 or z.min() > hi + band / 2:
                continue
            ends = 1.0
            if band:
                zc = float(z.mean())
                ends = min(1.0, max(0.0, (zc - lo) / band + 0.5)) * min(1.0, max(0.0, (hi - zc) / band + 0.5))
            img, px = images[poly.material_index]
            h, w = px.shape[:2]
            t = np.array([[uv[li].uv[0] * w, uv[li].uv[1] * h] for li in poly.loop_indices])
            a0, a1 = int(max(0, t[:, 0].min() - 1)), int(min(w - 1, t[:, 0].max() + 1))
            b0, b1 = int(max(0, t[:, 1].min() - 1)), int(min(h - 1, t[:, 1].max() + 1))
            gx, gz = np.meshgrid(np.arange(a0, a1 + 1) + 0.5, np.arange(b0, b1 + 1) + 0.5)
            pts = np.stack([gx.ravel(), gz.ravel()], axis=1)
            inside = np.zeros(len(pts), dtype=bool)
            for i in range(1, len(t) - 1):
                inside |= _in_triangle(pts, t[0], t[i], t[i + 1], 1.0)
            inside = inside.reshape(b1 - b0 + 1, a1 - a0 + 1)
            near = np.linalg.norm(px[b0:b1 + 1, a0:a1 + 1, :3] - was, axis=2)
            wgt = np.clip((1.6 * tol - near) / (0.6 * tol), 0, 1) * inside * ends
            total += int(inside.sum())
            np.maximum(moved[poly.material_index][b0:b1 + 1, a0:a1 + 1], wgt, out=moved[poly.material_index][b0:b1 + 1, a0:a1 + 1])
            within[poly.material_index][b0:b1 + 1, a0:a1 + 1] |= inside
        changed = 0
        r = int(rule.get("fill", 0))
        edge = float(rule.get("edge", 2.0))
        for i, (img, px) in images.items():
            free = ~touched[i]  # (what an earlier rule moved stays as it left it)
            by_colour = moved[i] * free
            mask = by_colour
            if r:
                def spread(a, pick):  # the largest (or smallest) value within r texels, along one axis then the other
                    for axis in (0, 1):
                        a = pick.reduce([np.roll(a, k, axis=axis) for k in range(-r, r + 1)])
                    return a
                closed = spread(spread(moved[i], np.maximum), np.minimum)
                mask = np.maximum(by_colour, np.clip(closed, 0, 1) * within[i] * free)
            if edge > 0:
                # The part's outline, drawn again as a smooth line. Its edge was a step from one texel to the
                # next, and where gaps were closed (a square, `fill` texels each way) a staircase of them: in
                # a close shot a beard's edge on the cheek was a saw. Blurred by `edge` texels and cut again
                # at half, the outline keeps its place and loses its corners.
                soft = soften(mask, within[i] & free, edge)
                u = np.clip((soft - 0.3) / 0.4, 0, 1)
                mask = np.where(within[i] & free, u * u * (3 - 2 * u), 0.0).astype(np.float32)
            rgb = px[:, :, :3]
            shade = (rgb @ lum) / max(1e-6, float(was @ lum))
            # where the part's own colour was, the new colour as much lighter or darker as the texel was; where
            # a gap was closed or the outline moved out over skin, the new colour plain (skin is lighter than
            # the part, and shaded by it the new colour would come out pale: the pepper again)
            own = np.clip(to[None, None, :] * shade[:, :, None], 0, 1)
            full = by_colour[:, :, None] * own + (1 - by_colour[:, :, None]) * to[None, None, :]
            amount = mask * (1 - keep)
            rgb += amount[:, :, None] * (full - rgb)
            changed += int((amount > 0.5).sum())
            touched[i] |= mask > 0.05
        done.append({"name": rule.get("name", ""), "was": [round(float(c), 3) for c in was], "texels": changed,
                     "share": round(changed / max(1, total), 3)})
    for img, px in images.values():
        img.pixels.foreach_set(px.ravel())
        img.update()
        img.pack()
    return done


def spread(body, values, sigma: float):
    """Smooth a value held on every vertex (weights, a mask) over the model's surface by distance: each vertex
    takes the mean of what lies within about two `sigma` (metres) of it on surfaces that face its way, each
    counted by its area. Averaging a vertex with its neighbours along the edges, round after round, smooths by
    count of edges, and a generated mesh reduced with its texture seams held is fine along the seams and coarse
    inside each patch: the blend between an arm and the chest came out steep across every seam and flat inside
    every patch, and a posed jumper was dented patch by patch (11% of its edges folded over 15 degrees). The
    facing test keeps the inside of a sleeve and the side of the chest apart, as the copy does."""
    from mathutils.kdtree import KDTree
    me = body.data
    n = len(me.vertices)
    values = np.asarray(values, dtype=np.float32)
    flat = values.ndim == 1
    V = values.reshape(n, -1)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    nor = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("normal", nor)
    nor = nor.reshape(-1, 3)
    area = np.zeros(n, dtype=np.float32)
    for poly in me.polygons:  # a vertex stands for a third of each triangle round it
        area[list(poly.vertices)] += poly.area / len(poly.vertices)
    area = np.maximum(area, 1e-10)
    # cells half a sigma across, and within a cell one group for each way the surface faces
    h = sigma / 2
    cell = np.floor(co / h).astype(np.int64)
    cell -= cell.min(axis=0)
    span = cell.max(axis=0) + 1
    way = (nor[:, 0] > 0) * 4 + (nor[:, 1] > 0) * 2 + (nor[:, 2] > 0) * 1
    code = ((cell[:, 0] * span[1] + cell[:, 1]) * span[2] + cell[:, 2]) * 8 + way
    _, group = np.unique(code, return_inverse=True)
    group = group.ravel()
    k = int(group.max()) + 1
    ga = np.zeros(k, dtype=np.float64)
    np.add.at(ga, group, area)
    gp, gn, gv = np.zeros((k, 3)), np.zeros((k, 3)), np.zeros((k, V.shape[1]))
    np.add.at(gp, group, co * area[:, None])
    np.add.at(gn, group, nor * area[:, None])
    np.add.at(gv, group, V * area[:, None])
    gp /= ga[:, None]
    gv /= ga[:, None]
    gn /= np.maximum(np.linalg.norm(gn, axis=1), 1e-12)[:, None]
    tree = KDTree(k)
    for i in range(k):
        tree.insert(gp[i], i)
    tree.balance()
    smooth = np.empty_like(gv)
    for i in range(k):
        hits = tree.find_range(gp[i], 2.5 * sigma)
        idx = np.fromiter((hit[1] for hit in hits), dtype=np.int64, count=len(hits))
        d = np.fromiter((hit[2] for hit in hits), dtype=np.float64, count=len(hits))
        w = ga[idx] * np.exp(-0.5 * (d / sigma) ** 2) * np.clip(gn[idx] @ gn[i], 0, 1)
        total = w.sum()
        smooth[i] = (w[:, None] * gv[idx]).sum(axis=0) / total if total > 1e-12 else gv[i]
    out = np.empty_like(V)
    for i in range(n):  # each vertex from the groups round it, so the result has no steps at the cells' edges
        hits = tree.find_n(co[i], 12)
        idx = np.fromiter((hit[1] for hit in hits), dtype=np.int64, count=len(hits))
        d = np.fromiter((hit[2] for hit in hits), dtype=np.float64, count=len(hits))
        w = np.exp(-0.5 * (d / h) ** 2) * np.clip(gn[idx] @ nor[i], 0, 1) + 1e-9 * (idx == group[i])
        total = w.sum()
        out[i] = (w[:, None] * smooth[idx]).sum(axis=0) / total if total > 1e-12 else smooth[group[i]]
    return out[:, 0] if flat else out


def head_mask(body, clothes):
    """1 for a vertex of the head, 0 for the body. Above `above` everything is head and below `below` nothing is;
    between them a vertex in the clothes' colour (sampled on the chest) or near black is body."""
    me = body.data
    px = pixels_of(base_colour(body))
    h, w = px.shape[:2]
    uv = me.uv_layers.active.data
    colour = np.zeros((len(me.vertices), 3), dtype=np.float32)
    for loop in me.loops:
        u, v = uv[loop.index].uv
        colour[loop.vertex_index] = px[min(h - 1, int(v % 1 * h)), min(w - 1, int(u % 1 * w)), :3]
    co = np.array([v.co for v in me.vertices])
    x0, x1, z0, z1 = clothes["sample"]
    chest = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < 0)
    cloth = np.median(colour[chest], axis=0)
    is_cloth = (np.linalg.norm(colour - cloth, axis=1) < clothes.get("tolerance", 0.12)) | \
               (colour.max(axis=1) < clothes.get("dark", 0.05))
    mask = np.where(co[:, 2] > clothes["above"], 1.0, np.where(co[:, 2] < clothes["below"], 0.0, 1.0 - is_cloth))
    # Soften the line, so the join stretches over a band and not one row of triangles. By distance (`join`
    # metres, 18 mm unless the fit says): three rounds of each vertex with its neighbours left the band a
    # triangle wide where the mesh is fine, and a collar's edge, cloth and skin by turns along it, tore into
    # teeth when the head turned. What is above `above` stays all head: a face does not bend.
    soft = spread(body, mask, float(clothes.get("join", 0.018)))
    mask = np.where(co[:, 2] > clothes["above"], 1.0, np.clip(soft, 0, 1))
    print("fit: clothes colour", [round(float(c), 3) for c in cloth], "head vertices", int((mask > 0.5).sum()))
    return mask


def source_joints(fit: dict) -> dict:
    """The model's joints in its A-pose, named as the rig's skeleton names them."""
    j = {k: Vector(v) for k, v in fit["joints"].items()}
    out = {"pelvis": j["pelvis"], "neckb": j["neckb"], "necktop": j["necktop"]}
    for name, t in (("waist", 0.28), ("chest", 0.59), ("upch", 0.82)):
        out[name] = j["pelvis"].lerp(j["neckb"], t)
    # (the joints are written for the character's left and mirrored; `joints_right` gives a joint of the right
    # side where the model is not symmetrical, written the same way, x positive. A right elbow mirrored 3 cm
    # outside the arm puts the inside of the arm out of its sleeve, and that skin then hangs from the hip)
    right = {k: Vector(v) for k, v in fit.get("joints_right", {}).items()}
    for s, sd in ((1, "L"), (-1, "R")):
        for k in ("sh", "el", "wr", "tip", "hip", "kn", "an", "toe"):
            at = right.get(k, j[k]) if sd == "R" else j[k]
            out[k + sd] = Vector((at.x * s, at.y, at.z))
        out["th" + sd] = out["wr" + sd].lerp(out["tip" + sd], 0.5) + Vector((0, -0.03, 0))
    return out


def clay_proxy(src: dict):
    """A clean body on the model's joints, weighted by bone heat: the source of the model's weights."""
    SK, edges = skeleton()
    names = list(SK)
    idx = {n: i for i, n in enumerate(names)}
    scale = (Vector(SK["neckb"][0]) - Vector(SK["pelvis"][0])).length / (src["neckb"] - src["pelvis"]).length
    me = D.meshes.new("proxy_skel")
    me.from_pydata([src[n] for n in names], [(idx[a], idx[b]) for a, b in edges], [])
    skel = D.objects.new("proxy_skel", me)
    bpy.context.scene.collection.objects.link(skel)
    skm = skel.modifiers.new("Skin", "SKIN")
    skm.branch_smoothing = 0.4
    for name in names:
        rx, ry = SK[name][1]
        me.skin_vertices[0].data[idx[name]].radius = (rx / scale, ry / scale)
    me.skin_vertices[0].data[idx["pelvis"]].use_root = True
    skel.modifiers.new("Pre", "SUBSURF").levels = 2
    proxy_me = D.meshes.new_from_object(skel.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    D.objects.remove(skel)
    proxy = D.objects.new("proxy", proxy_me)
    bpy.context.scene.collection.objects.link(proxy)

    arm = D.armatures.new("proxy_rig")
    rig = D.objects.new("proxy_rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    only(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    b = arm.edit_bones.new("hips")
    b.head, b.tail = src["pelvis"], src["pelvis"] + Vector((0, 0, -0.12))
    for name, h, t in BONES:
        b = arm.edit_bones.new(name)
        b.head, b.tail = src[h], src[t]
        parent = PARENT.get(name.split(".")[0])
        if parent:
            b.parent = arm.edit_bones[parent + name[-2:] if parent not in ("spine", "hips") else parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    only(proxy, rig)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    return proxy, rig


def copy_weights(proxy, body, src, reach=0.25, smooth=14, chest=0.0):
    """The proxy's weights, onto the model. Each model vertex takes them from the nearest proxy face that looks
    the same way: the inside of a sleeve and the side of the chest are close together in an A-pose but face each
    other, and plain nearest-surface copying swaps them (which tears the armpit when the arm lifts).
    An arm then only keeps what lies inside its own sleeve (a tube round shoulder, elbow and wrist, as thick as
    the model's upper arm and forearm each measure): a bulky chest is nearer the proxy's arm than its thin chest, and would be pulled
    about by it. The result is smoothed along the model's own edges, so a joint bends over a band of triangles
    and not a line. `chest` is how far in from the shoulder joint, toward the body's middle, an arm's pull
    reaches across the trunk, in thicknesses of the upper sleeve (0 leaves the tube alone)."""
    from mathutils.bvhtree import BVHTree
    pm, me = proxy.data, body.data
    names = [g.name for g in proxy.vertex_groups]
    pw = np.zeros((len(pm.vertices), len(names)), dtype=np.float32)
    for v in pm.vertices:
        for g in v.groups:
            pw[v.index, g.group] = g.weight
    polys = [list(poly.vertices) for poly in pm.polygons]
    tree = BVHTree.FromPolygons([v.co for v in pm.vertices], polys)
    w = np.zeros((len(me.vertices), len(names)), dtype=np.float32)
    turned = 0
    for v in me.vertices:
        near = sorted(tree.find_nearest_range(v.co, reach), key=lambda hit: hit[3])
        hit = next((h for h in near if h[1].dot(v.normal) > 0.2), None)
        if hit is None:
            hit = near[0] if near else tree.find_nearest(v.co)
        elif hit is not near[0]:
            turned += 1
        w[v.index] = pw[polys[hit[2]]].mean(axis=0)
    co = np.array([v.co for v in me.vertices], dtype=np.float32)

    def to_segment(a, b):
        a, b = np.array(a, dtype=np.float32), np.array(b, dtype=np.float32)
        t = np.clip((co - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        return np.linalg.norm(co - (a + t[:, None] * (b - a)), axis=1)

    def sleeve(a, b, side):
        """How thick the model's arm is round the bone from a to b (m): its vertices on the side away from the
        body, where there is only arm (the inner side of an arm in an A-pose runs into the chest)."""
        a, b = np.array(a, dtype=np.float32), np.array(b, dtype=np.float32)
        axis = (b - a) / np.linalg.norm(b - a)
        t = (co - a) @ axis / np.linalg.norm(b - a)
        off = co - a - np.outer((co - a) @ axis, axis)
        out = np.array([side, 0, 0], dtype=np.float32)
        out -= axis * (out @ axis)
        d = np.linalg.norm(off, axis=1)
        mine = (t > 0.2) & (t < 0.9) & (off @ out > 0) & (d < 0.3)
        return float(np.percentile(d[mine], 95)) if mine.any() else 0.08

    # (each part of the arm by its own thickness, and the two arms alike: a puppet's upper sleeve is twice as
    # thick as its forearm, and a tube sized by the forearm lets the back of the upper arm go to the chest)
    thick = {part: 0.5 * sum(sleeve(src[a + sd], src[b + sd], 1.0 if sd == "L" else -1.0) for sd in "LR")
             for part, a, b in (("upper", "sh", "el"), ("fore", "el", "wr"))}
    print(f"fit: sleeves {100 * thick['upper']:.1f} cm thick round the upper arm and {100 * thick['fore']:.1f} cm "
          "round the forearm")
    for sd in "LR":
        upper, fore = names.index("upper." + sd), names.index("fore." + sd)
        keep = np.maximum(
            np.clip((1.7 * thick["upper"] - to_segment(src["sh" + sd], src["el" + sd])) / (0.5 * thick["upper"]), 0, 1),
            np.clip((1.7 * thick["fore"] - to_segment(src["el" + sd], src["wr" + sd])) / (0.5 * thick["fore"]), 0, 1))
        # The tube is round the bone, and in an A-pose the chest's front and back lie inside it for a hand's
        # breadth in from the armpit: a third to a half of the arm's weight on the front of a jumper. Arms
        # brought down and in to a lap (70 degrees from the A-pose) then drag the chest in with them, and it
        # reads as a dent across the chest with a ridge where the tube ends. So an arm's pull also ends a
        # little way in from its shoulder joint, toward the body's middle: the trunk is the spine's, and the
        # fold is at the armpit, where a sleeve folds.
        if chest:
            inward = (src["sh" + sd].x - co[:, 0]) * (1.0 if sd == "L" else -1.0)
            u = np.clip(inward / (chest * thick["upper"]), 0, 1)
            keep = keep * (1 - u * u * (3 - 2 * u))
        w[:, upper] *= keep
        w[:, fore] *= keep
    # A leg ends at the hip. The copy gives a thigh whatever is nearest it, and under a bulky top that reaches
    # the hem of a jumper and the waistband: when the thigh bends to sit, it pulls the hem into a fringe of
    # spikes. So a thigh's pull fades out over a band just above the hip joint, on every vertex alike.
    for sd in "LR":
        hip, knee = src["hip" + sd], src["kn" + sd]
        leg = (hip - knee).length
        keep = np.clip((hip.z + 0.4 * leg - co[:, 2]) / (0.3 * leg), 0, 1)
        for bone in ("thigh." + sd, "shin." + sd):
            w[:, names.index(bone)] *= keep
    lost = w.sum(axis=1) < 1e-4
    w[lost, names.index("spine")] = 1
    w /= w.sum(axis=1)[:, None]
    edges = np.array([e.vertices for e in me.edges])
    for _ in range(smooth):
        total, count = w.copy(), np.ones(len(w), dtype=np.float32)
        np.add.at(total, edges[:, 0], w[edges[:, 1]])
        np.add.at(total, edges[:, 1], w[edges[:, 0]])
        np.add.at(count, edges[:, 0], 1)
        np.add.at(count, edges[:, 1], 1)
        w = total / count[:, None]
    # The other way round from the sleeve: a forearm that hangs beside the hips in the A-pose takes some of the
    # hip's weights (the hip's surface faces the same way as the forearm's, and smoothing spreads it along the
    # arm). Such a vertex is held back toward the hip when the arm comes up, so the forearm's underside sags, and
    # on a desk it goes through the top. So the arm from half way down the upper arm to the wrist is arm only,
    # where a vertex is half arm or more already and far nearer the arm than the middle of the body (a chest or hip
    # vertex near the arm is not half arm, and keeps its weights; the shoulder end of the upper arm keeps the
    # spine's share a shoulder needs). Not by a tube the forearm's thickness, which is measured on the outer side:
    # the inside of an arm can stand further off its bone (5.6 cm on a forearm measured 3.2 cm thick).
    arm = np.array([name.split(".")[0] in ("upper", "fore", "hand") for name in names])
    middle = np.hypot(co[:, 0], co[:, 1] - src["pelvis"].y)  # how far out from the body's middle
    freed = 0
    for sd in "LR":
        half = (src["sh" + sd] + src["el" + sd]) / 2
        d = np.minimum(to_segment(src["el" + sd], src["wr" + sd]), to_segment(half, src["el" + sd]))
        share = w[:, arm].sum(axis=1) / np.maximum(w.sum(axis=1), 1e-6)
        mine = np.clip((0.6 - d / np.maximum(middle, 1e-6)) / 0.25, 0, 1) * np.clip((share - 0.3) / 0.2, 0, 1)
        freed += int(((mine > 0) & (share < 0.999)).sum())
        w[:, ~arm] *= (1 - mine)[:, None]
    w /= np.maximum(w.sum(axis=1), 1e-6)[:, None]
    print(f"fit: arms, {freed} vertices from the elbow down had some of the body's weight, now the arm's")
    for sd in "LR":  # a shoe is stiff: everything below the ankle goes with the foot, blending in just above it
        foot, ankle = names.index("foot." + sd), src["an" + sd]
        side = (co[:, 0] > 0) == (ankle.x > 0)
        stiff = np.clip((ankle.z * 1.5 - co[:, 2]) / (ankle.z * 0.5), 0, 1) * side
        w *= (1 - stiff)[:, None]
        w[:, foot] += stiff
    for i, name in enumerate(names):
        g = body.vertex_groups.new(name=name)
        for vi in np.nonzero(w[:, i] > 1e-3)[0]:
            g.add([int(vi)], float(w[vi, i]), "REPLACE")
    print(f"fit: weights copied, {turned} vertices took a facing surface over the nearest one")
    return thick["upper"]


def elbow_band(body, src, band: float) -> dict:
    """The upper arm and the forearm share their weights over `band` metres at the elbow and nowhere else
    ("elbow_band" in the fit). The proxy's blend runs 14 cm or so along a sleeve (a tenth of the other bone's
    weight 7 cm either side of the joint), and a thick sleeve bent 45 degrees over that length is a hose: the
    arm reads as one curve with no elbow in it. Each vertex within 20 cm of the elbow that has any of both
    bones, or lies in the band, keeps the two bones' total and splits it by where it is across the plane
    that halves the elbow's angle. Returns how many vertices changed on each side."""
    me = body.data
    co = np.array([v.co for v in me.vertices], dtype=np.float32)
    moved = {}
    for sd in "LR":
        sh, el, wr = (np.array(src[k + sd], dtype=np.float32) for k in ("sh", "el", "wr"))
        up, fo = body.vertex_groups.get("upper." + sd), body.vertex_groups.get("fore." + sd)
        if up is None or fo is None:
            continue
        a, b = (el - sh) / np.linalg.norm(el - sh), (wr - el) / np.linalg.norm(wr - el)
        way = (a + b) / np.linalg.norm(a + b)
        s = (co - el) @ way
        near = np.linalg.norm(co - el, axis=1) < 0.2
        share = np.clip(s / band + 0.5, 0, 1)
        share = share * share * (3 - 2 * share)
        count = 0
        for v in me.vertices:
            if not near[v.index]:
                continue
            wu = next((g.weight for g in v.groups if g.group == up.index), 0.0)
            wf = next((g.weight for g in v.groups if g.group == fo.index), 0.0)
            total = wu + wf
            if total < 1e-4 or (min(wu, wf) < 1e-3 and abs(s[v.index]) > band / 2):
                continue
            f = float(share[v.index]) * total
            if abs(f - wf) < 1e-4:
                continue
            for g, w in ((up, total - f), (fo, f)):
                if w > 1e-4:
                    g.add([v.index], w, "REPLACE")
                else:
                    g.remove([v.index])
            count += 1
        moved[sd] = count
    return moved


def armpit_blend(body, src, below: float, rounds: int = 60) -> dict:
    """An arm modelled against the body is one skin with it: a thick bare arm or a wide sleeve in an A-pose
    runs into the side of the chest for 10 cm and more under the armpit, with no surface between them. The
    weights then change from all arm to all body across one 3 mm edge, and the moment the arm comes down to the
    side that edge is 13 times its length (the face loop: "the skin stretches 4.7x"). Cutting the two apart
    would open the model along the join. "armpit_blend" in the fit (metres under the shoulder joint where the
    blend starts) spreads the change over the skin round the join instead: every vertex from there down to 7 cm
    above the elbow that lies between arm and body, and ten rings of the mesh round those, takes the mean of its
    neighbours' weights `rounds` times, so the join gives like a fold of flesh. Returns how many vertices
    changed on each side."""
    me = body.data
    n = len(me.vertices)
    names = [g.name for g in body.vertex_groups]
    W = np.zeros((n, len(names)), dtype=np.float32)
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    co = np.array([v.co for v in me.vertices], dtype=np.float32)
    edges = np.array([e.vertices for e in me.edges])
    # (the mesh is split along the texture's seams: vertices at one place are one point here)
    _, place = np.unique(np.round(co / 2e-5).astype(np.int64), axis=0, return_inverse=True)
    place = place.ravel()
    npl = int(place.max()) + 1
    ed = np.unique(np.sort(place[edges], axis=1), axis=0)
    moved = {}
    for s, sd in ((1, "L"), (-1, "R")):
        sh, el = (np.array(src[k + sd], dtype=np.float32) for k in ("sh", "el"))
        arm = [i for i, nm in enumerate(names) if nm in ("upper." + sd, "fore." + sd)]
        if not arm:
            continue
        aw = W[:, arm].sum(axis=1)
        zone = (co[:, 2] < sh[2] - below) & (co[:, 2] > el[2] + 0.07) & (co[:, 0] * s > 0.5 * abs(sh[0]))   # (not the elbow's own blend)
        seed = zone & (aw > 0.02) & (aw < 0.98)
        pz = np.zeros(npl, dtype=bool)
        pz[place[seed]] = True
        allowed = np.zeros(npl, dtype=bool)
        allowed[place[zone]] = True
        for _ in range(10):
            grown = pz.copy()
            grown[ed[:, 0]] |= pz[ed[:, 1]]
            grown[ed[:, 1]] |= pz[ed[:, 0]]
            pz = grown & allowed
        if not pz.any():
            moved[sd] = 0
            continue
        P = np.zeros((npl, len(names)), dtype=np.float32)
        P[place] = W
        inner = ed[pz[ed[:, 0]] | pz[ed[:, 1]]]
        for _ in range(rounds):
            total, count = P.copy(), np.ones(npl, dtype=np.float32)
            np.add.at(total, inner[:, 0], P[inner[:, 1]])
            np.add.at(total, inner[:, 1], P[inner[:, 0]])
            np.add.at(count, inner[:, 0], 1)
            np.add.at(count, inner[:, 1], 1)
            P[pz] = (total / count[:, None])[pz]
        new = P[place]
        change = np.where(pz[place] & (np.abs(new - W).max(axis=1) > 1e-3))[0]
        for i in change:
            row = new[i] / max(float(new[i].sum()), 1e-6)
            for gi in np.where((row > 1e-4) | (W[i] > 0))[0]:
                if row[gi] > 1e-4:
                    body.vertex_groups[int(gi)].add([int(i)], float(row[gi]), "REPLACE")
                else:
                    body.vertex_groups[int(gi)].remove([int(i)])
        W[change] = new[change]
        moved[sd] = int(len(change))
    return moved


def shoulder_blend(body, src, reach: float, thick: float, down: float = 0.45, rounds: int = 3000,
                   *, head_weights=None) -> dict:
    """The change from trunk to arm, spread along the surface of the shoulder. After "arm_on_chest" an arm's
    weight ends over a couple of centimetres at the shoulder joint, and an arm brought down to a lap folds
    there: a crease from the top of the shoulder to the armpit, a pinch above it, and the back of the armpit
    stretched. Here the weights between `reach` sleeve thicknesses in from the joint and `down` of the way to
    the elbow are solved again as the smoothest blend that meets the weights round it (each vertex the mean
    of its neighbours, a near one counting for more, until it settles), so the sleeve bends over its whole cap
    as a tube does. Along the surface, not through space: the underside of an arm and the flank face each
    other a centimetre apart and must not share. No further down than 0.45: at 0.6 the underside of a slim
    sleeve lagged behind an arm raised to point and showed as a dark notch under it, which the stretch check
    does not see. Leave the head and its join to the collar alone. A fit with
    `use_fitted_collar` passes the final share of neck weight for each vertex in
    `head_weights`. Otherwise the copied neck weights mark this boundary.
    Return the count of places blended on each side."""
    me = body.data
    n = len(me.vertices)
    names = [g.name for g in body.vertex_groups]
    W = np.zeros((n, len(names)), dtype=np.float64)
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    W /= np.maximum(W.sum(axis=1), 1e-9)[:, None]
    co = np.array([v.co for v in me.vertices], dtype=np.float64)
    edges = np.array([e.vertices for e in me.edges])
    # (the mesh is split along the texture's seams: vertices at one place are one point here)
    _, place = np.unique(np.round(co / 2e-5).astype(np.int64), axis=0, return_inverse=True)
    place = place.ravel()
    npl = int(place.max()) + 1
    at = np.zeros((npl, 3))
    at[place] = co
    ed = np.unique(np.sort(place[edges], axis=1), axis=0)
    ed = ed[ed[:, 0] != ed[:, 1]]
    near = 1.0 / np.maximum(np.linalg.norm(at[ed[:, 0]] - at[ed[:, 1]], axis=1), 5e-4)
    P = np.zeros((npl, len(names)))
    P[place] = W
    head = np.zeros(npl)
    if head_weights is not None:
        np.maximum.at(head, place, head_weights)
    elif "neck" in names:
        np.maximum.at(head, place, W[:, names.index("neck")])
    moved = {}
    for s, sd in ((1, "L"), (-1, "R")):
        if "upper." + sd not in names:
            continue
        sh, el = (np.array(src[k + sd], dtype=np.float64) for k in ("sh", "el"))
        axis = el - sh
        t = (at - sh) @ axis / (axis @ axis)
        end = sh + down * axis
        along = np.clip((at - sh) @ (end - sh) / ((end - sh) @ (end - sh)), 0, 1)
        off = np.linalg.norm(at - (sh + along[:, None] * (end - sh)), axis=1)
        inward = (sh[0] - at[:, 0]) * s
        free = (t < down) & (inward < reach * thick) & (off < 1.5 * thick) & (head < 0.01)
        inner = free[ed[:, 0]] | free[ed[:, 1]]
        a, b, wt = ed[inner, 0], ed[inner, 1], near[inner]
        total = np.bincount(a, wt, npl) + np.bincount(b, wt, npl)
        # A fitted collar can protect the whole cap. Leave isolated points
        # and empty regions alone when there is no surface to blend.
        free &= total > 0
        if not free.any():
            moved[sd] = 0
            continue
        cols = np.where(P[np.unique(ed[inner])].max(axis=0) > 1e-5)[0]
        Q = P[:, cols].copy()
        for _ in range(rounds):
            new = np.stack([np.bincount(a, wt * Q[b, c], npl) + np.bincount(b, wt * Q[a, c], npl)
                            for c in range(len(cols))], axis=1)
            Q[free] = new[free] / total[free, None]
        P[:, cols] = Q
        moved[sd] = int(free.sum())
    new = P[place]
    if head_weights is not None:
        # Keep each protected seam copy's own weights. P holds only one
        # row per place and can otherwise overwrite its unblended twin.
        protected = head[place] >= 0.01
        new[protected] = W[protected]
    new /= np.maximum(new.sum(axis=1), 1e-9)[:, None]
    for i in np.where(np.abs(new - W).max(axis=1) > 1e-3)[0]:
        for gi in np.where((new[i] > 1e-4) | (W[i] > 0))[0]:
            if new[i, gi] > 1e-4:
                body.vertex_groups[int(gi)].add([int(i)], float(new[i, gi]), "REPLACE")
            else:
                body.vertex_groups[int(gi)].remove([int(i)])
    return moved


ARM_TWIST = (0.15, 0.8)  # where along the upper arm its turn about its own length starts and is all there


def arm_twist(body, joints: dict, start: float = ARM_TWIST[0], end: float = ARM_TWIST[1]) -> dict:
    """The upper arm's turn about its own length, spread down the arm. Hands brought to a lap turn the upper
    arm a quarter turn and more about its own line (105 degrees on one body, 70 on another), and with one bone
    from shoulder to elbow all of that turn is at the shoulder: the cap of the sleeve spins under the collar,
    its top comes round to the front, and the shoulder reads as a ball with a corner above it. Here each
    side's upper arm weight is split in two: a `shoulder` group, on a bone the rig swings to the elbow and
    never turns, has all of it at the joint and none from `end` of the way to the elbow, and the `upper`
    group has the rest, so the turn comes in between `start` and `end` and the cap stays the way it was made.
    `joints` are the saved ones, in the body's own space. Returns how many vertices each side's shoulder
    took."""
    out = {}
    for sd in "LR":
        upper = body.vertex_groups.get("upper." + sd)
        if upper is None:
            continue
        sh, el = Vector(joints["sh" + sd]), Vector(joints["el" + sd])
        along = el - sh
        cap = body.vertex_groups.new(name="shoulder." + sd)
        moved = []
        for v in body.data.vertices:
            for g in v.groups:
                if g.group == upper.index and g.weight > 1e-4:
                    s = min(1.0, max(0.0, ((v.co - sh).dot(along) / along.length_squared - start) / (end - start)))
                    moved.append((v.index, g.weight, s * s * (3 - 2 * s)))
                    break
        for i, w, s in moved:
            if s < 1:
                cap.add([i], w * (1 - s), "REPLACE")
            if s > 0:
                upper.add([i], w * s, "REPLACE")
            else:
                upper.remove([i])
        out[sd] = sum(1 for _i, _w, s in moved if s < 1)
    return out


def skin(body, head):
    """Tidy the copied weights: every vertex's weights sum to 1, the head (`head` is 1 there) is rigid on the neck
    bone and nothing else is on it. Returns how many body vertices had no weight (they go on the spine)."""
    groups = {g.index: g.name for g in body.vertex_groups}
    neck_i, spine_i = body.vertex_groups["neck"].index, body.vertex_groups["spine"].index
    unweighted = 0
    for v in body.data.vertices:
        t = float(head[v.index])
        w = {g.group: g.weight for g in v.groups if g.weight > 1e-4 and g.group in groups and g.group != neck_i}
        total = sum(w.values())
        if not total:
            unweighted += t < 1
            w, total = {spine_i: 1.0}, 1.0
        w = {i: x / total * (1 - t) for i, x in w.items()}
        if t:
            w[neck_i] = t
        # Blender shifts the live entries on removal. Snapshot their indices first.
        for index in [g.group for g in v.groups]:
            body.vertex_groups[index].remove([v.index])
        for i, x in w.items():
            # The input was filtered before normalising. A second cutoff after
            # blending would lose part of the collar or the neck near either end.
            if x > 0:
                body.vertex_groups[i].add([v.index], x, "REPLACE")
    return unweighted


def skirt_weights(body, hem: float, half: float) -> int:
    """A long skirt or dress is one cloth round both legs, and the proxy the weights come from has two legs: each
    side of the cloth took its own leg's weight, with a hard line down the middle, front and back. Above the hem
    the two legs' weights are shared across the cloth instead, all of a leg's at that leg (`half` out from the
    middle, the hip joint) and half each on the middle line, so the cloth between the legs spans them as they
    part. Returns how many vertices were changed."""
    index = {g.name: g.index for g in body.vertex_groups}
    pairs = [(index[f"{part}.L"], index[f"{part}.R"]) for part in ("thigh", "shin", "foot")
             if f"{part}.L" in index and f"{part}.R" in index]
    changed = 0
    for v in body.data.vertices:
        if v.co.z <= hem:
            continue
        w = {g.group: g.weight for g in v.groups}
        t = min(1.0, max(0.0, (v.co.x / half + 1) / 2))
        t = t * t * (3 - 2 * t)
        moved = False
        for left, right in pairs:
            total = w.get(left, 0.0) + w.get(right, 0.0)
            if total < 1e-4:
                continue
            body.vertex_groups[left].add([v.index], total * t, "REPLACE")
            body.vertex_groups[right].add([v.index], total * (1 - t), "REPLACE")
            moved = True
        changed += moved
    return changed


def skirt_hang(body, hem: float, hang: float, clothes: dict) -> int:
    """A skirt hangs from the hips; it is not two trouser legs. Weighted to the legs alone (skirt_weights), the
    cloth goes wherever they go: standing with the feet under the hips, the two halves of a skirt that was
    modelled on a wide stance fold over each other down the front, and on a stride the hem swings out as far as
    the shin and shows its underside. `hang` (the fit's "skirt_hang", 0 to 1) moves that share of each leg's
    weight on the cloth to the hips, so the cloth follows a leg by what is left. Only vertices in the clothes'
    own colour take it (a boot's top under the hem stays whole on its leg), the share eased over the mesh so
    no edge between cloth and not is a step. Returns how many vertices were changed."""
    me = body.data
    px = pixels_of(base_colour(body))
    h, w = px.shape[:2]
    x0, x1, z0, z1 = clothes["sample"]
    tint = lambda c: c / np.maximum(c.sum(axis=-1, keepdims=True), 1e-3)  # noqa: E731  (a fold's shade is still cloth)

    def cloth_of():
        lv = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", lv)
        uv = np.empty(len(me.loops) * 2, dtype=np.float32)
        me.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        colour = np.zeros((len(me.vertices), 3), dtype=np.float32)
        colour[lv] = px[np.clip((uv[:, 1] % 1 * h).astype(int), 0, h - 1), np.clip((uv[:, 0] % 1 * w).astype(int), 0, w - 1), :3]
        co = np.array([v.co for v in me.vertices])
        chest = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 2] > z0) & (co[:, 2] < z1) & (co[:, 1] < 0)
        cloth = np.median(colour[chest], axis=0)
        # (the hem dips under its own given height in places, and its underside is near black: both are cloth)
        return co, (((np.linalg.norm(tint(colour) - tint(cloth), axis=1) < 0.06) | (colour.max(axis=1) < 0.08))
                    & (co[:, 2] > hem - 0.1) & (co[:, 2] < clothes["below"]))

    # Under the hem a boot's top runs into the skirt's underside. Those faces join cloth that now hangs to a
    # leg that does not, and stretched 5x standing still (inside the skirt, but the check reads every edge):
    # near the hem, a face with a corner in the cloth and a corner off it is cut, as legs that touch are.
    co, raw = cloth_of()
    bm = bmesh.new()
    bm.from_mesh(me)
    cut = [f for f in bm.faces if max(v.co.z for v in f.verts) < hem + 0.15
           and len({bool(raw[v.index]) for v in f.verts}) > 1]
    if cut:
        bmesh.ops.delete(bm, geom=cut, context="FACES")
        bm.to_mesh(me)
        me.update()
    bm.free()
    co, raw = cloth_of()
    share = raw.astype(np.float32)
    edges = np.array([e.vertices for e in me.edges])
    for _ in range(6):
        total, count = share.copy(), np.ones(len(share))
        np.add.at(total, edges[:, 0], share[edges[:, 1]])
        np.add.at(total, edges[:, 1], share[edges[:, 0]])
        np.add.at(count, edges[:, 0], 1)
        np.add.at(count, edges[:, 1], 1)
        share = (total / count).astype(np.float32)
    index = {g.name: g.index for g in body.vertex_groups}
    legs = {index[f"{part}.{sd}"] for part in ("thigh", "shin", "foot") for sd in "LR" if f"{part}.{sd}" in index}
    hips = body.vertex_groups["hips"]
    changed = 0
    for v in me.vertices:
        k = float(hang * share[v.index])
        if k < 0.01:
            continue
        given = 0.0
        for g in list(v.groups):
            if g.group in legs and g.weight > 1e-5:
                given += g.weight * k
                body.vertex_groups[g.group].add([v.index], g.weight * (1 - k), "REPLACE")
        if given > 0:
            hips.add([v.index], given, "ADD")
            changed += 1
    return changed


def part_legs(body, above: float | None = None) -> int:
    """Cut the faces that join one leg to the other. A generator often makes the feet (or knees) touch, and the
    mesh then runs from one shoe into the other: weighted, those faces stretch across the gap the moment a foot
    moves (30x on a stride). A face is cut when one of its corners moves with the left leg and another with the
    right. Under a skirt (`above`, its hem) only what is below the hem is cut: the cloth is meant to join the
    legs, and cut it showed a slit up the front and the back. Returns how many faces were cut."""
    legs = {}
    for g in body.vertex_groups:
        part, _, sd = g.name.rpartition(".")
        if part in ("thigh", "shin", "foot") and sd in ("L", "R"):
            legs[g.index] = sd
    side = {}
    for v in body.data.vertices:
        w = {"L": 0.0, "R": 0.0}
        for g in v.groups:
            if g.group in legs:
                w[legs[g.group]] += g.weight
        if max(w.values()) > 0.5:
            side[v.index] = "L" if w["L"] > w["R"] else "R"
    bm = bmesh.new()
    bm.from_mesh(body.data)
    cut = [f for f in bm.faces if len({side.get(v.index) for v in f.verts} - {None}) > 1
           and (above is None or min(v.co.z for v in f.verts) <= above)]
    if cut:
        bmesh.ops.delete(bm, geom=cut, context="FACES")  # (and the edges and vertices left loose)
        bm.to_mesh(body.data)
    bm.free()
    return len(cut)


ARM_JOINED_LIMIT = 5  # edges running straight from a forearm or hand to the body before the fit fails it


def arm_joined(body) -> dict:
    """How many edges of the mesh run straight from each forearm or hand to the body (spine, hips or a thigh),
    each end by the bone that moves it most. On a free arm there are none: between them is the upper arm. Where
    the inside of a forearm is left moving with the body, a sheet of skin hangs from the arm to the hip and bags
    whenever the arm moves. Seen on a model whose right arm hung 3 cm nearer the body than its left: the elbow,
    mirrored from the left, stood outside the arm and its inside went to the spine (29 edges; every other arm
    measured has none). The fix is the joint: `joints_right` in the fit file."""
    names = [g.name for g in body.vertex_groups]
    part = []
    for v in body.data.vertices:
        if not v.groups:
            part.append(None)
            continue
        top = names[max(v.groups, key=lambda g: g.weight).group]
        kind = top.split(".")[0]
        part.append(top[-1] if kind in ("fore", "hand") else ("body" if kind in ("spine", "hips", "thigh") else None))
    out = {"L": 0, "R": 0}
    for e in body.data.edges:
        a, b = part[e.vertices[0]], part[e.vertices[1]]
        if {a, b} in ({"L", "body"}, {"R", "body"}):
            out[a if a != "body" else b] += 1
    return out


def preview(body, folder: Path):
    """Three stills of the fitted body (Workbench, textured), to look at before a spec is run against it."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light, sc.display.shading.color_type = "STUDIO", "TEXTURE"
    sc.render.resolution_x = sc.render.resolution_y = 800
    cam = D.objects.new("cam", D.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    top = max(v.co.z for v in body.data.vertices)
    cam.data.type, cam.data.ortho_scale = "ORTHO", top * 1.15
    for name, at, rot in (("front", (0, -6, top / 2), (1.5708, 0, 0)), ("side", (-6, 0, top / 2), (1.5708, 0, -1.5708)),
                          ("three_quarter", (-4, -4, top / 2 + 1.5), (1.3, 0, -0.7854))):
        cam.location, cam.rotation_euler = at, rot
        sc.render.filepath = str(folder / f"fit-{name}.png")
        bpy.ops.render.render(write_still=True)
    D.objects.remove(cam)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--fit", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    fit = json.loads(Path(args.fit).read_text(encoding="utf-8"))

    cx, scale = fit.get("centre_x", 0.0), float(fit.get("scale", 1.0))
    body, marks, seen = load_model(Path(args.model), cx, int(fit.get("faces", 150000)), fit["face"])
    src = source_joints(fit)
    if "arm_stretch" in fit:
        print("fit: arm_stretch is no longer used: the model keeps its own arms")
    fingers, pieces = None, []
    if fit.get("hands"):  # hands with fingers, from a second model of the character made with its hands open
        donor_path = Path(fit["hands"]["model"])
        donor = load_donor(donor_path if donor_path.is_absolute() else Path(args.fit).resolve().parent / donor_path,
                           fit["hands"].get("centre_x"))
        # (a hands model made from a closer picture, hips up so the hands are bigger in it, comes back sized as
        # if it were the whole figure: the hands are looked for by lengths in metres, so it is brought to the
        # body's arm span first)
        span = max(abs(v.co.x) for v in body.data.vertices) / max(abs(v.co.x) for v in donor.data.vertices)
        if abs(span - 1) > 0.15:
            donor.data.transform(Matrix.Scale(span, 4))
            donor.data.update()
            print(f"fit: hands, the hands model is {1 / span:.2f}x the body's arm span: scaled to match before "
                  "its hands are looked for")
        hand_graft.BARE_WRIST_AT = float(fit["hands"]["wrist"]) if fit["hands"].get("wrist") else None
        fingers, pieces = hand_graft.graft(body, donor, src, int(fit["hands"].get("faces", 9000)),
                                           float(fit["hands"]["scale"]) if "scale" in fit["hands"] else None,
                                           lumps=fit["hands"].get("smooth", ()),
                                           hue_tol=float(fit["hands"].get("hue", 0.1)),
                                           light=float(fit["hands"].get("light", 0.0)),
                                           donor_light=(float(fit["hands"]["donor_light"])
                                                        if "donor_light" in fit["hands"] else None),
                                           donor_hue_tol=(float(fit["hands"]["donor_hue"]) if "donor_hue" in fit["hands"]
                                                          else None),
                                           side_from_arm=bool(fit["hands"].get("side_from_arm", False)))
        D.objects.remove(donor)
    proxy, proxy_rig = clay_proxy(src)
    sleeve = copy_weights(proxy, body, src, chest=float(fit.get("arm_on_chest", 0.25)))
    D.objects.remove(proxy)
    D.objects.remove(proxy_rig)
    if fit.get("elbow_band"):
        for sd, count in elbow_band(body, src, float(fit["elbow_band"])).items():
            print(f"fit: arms, {sd} elbow: {count} vertices share the upper arm and the forearm over "
                  f"{100 * float(fit['elbow_band']):.1f} cm at the joint and nowhere else")
    if fit.get("armpit_blend"):
        for sd, count in armpit_blend(body, src, float(fit["armpit_blend"])).items():
            print(f"fit: arms, {sd} armpit: {count} vertices where the arm runs into the body blend the two "
                  f"from {100 * float(fit['armpit_blend']):.0f} cm under the shoulder down")
    reach = float(fit.get("shoulder_blend", 0.35))
    # The proxy can put neck weight on the top of a sleeve. Use the same
    # collar for the shoulder solve and the final neck blend when requested.
    head = head_mask(body, fit["clothes"]) if reach and fit.get("use_fitted_collar") else None
    if reach:
        for sd, count in shoulder_blend(body, src, reach, sleeve, head_weights=head).items():
            print(f"fit: arms, {sd} shoulder: {count} places blend trunk and arm along the surface, from "
                  f"{100 * reach * sleeve:.1f} cm in from the joint to 0.45 of the upper arm")
    unweighted = skin(body, head if head is not None else head_mask(body, fit["clothes"]))
    hem = fit.get("skirt")
    if hem is not None:
        shared = skirt_weights(body, float(hem), abs(src["hipL"].x) or 0.09)
        print(f"fit: skirt, {shared} vertices above its hem at {float(hem):.2f} m share the two legs' weights")
        if fit.get("skirt_hang"):
            hung = skirt_hang(body, float(hem), float(fit["skirt_hang"]), fit["clothes"])
            print(f"fit: skirt, {hung} vertices of its cloth hang from the hips by {float(fit['skirt_hang']):.2f} "
                  "of what the legs had")
    parted = part_legs(body, None if hem is None else float(hem))
    if parted:
        print(f"fit: the legs touched in the model: {parted} faces joining one to the other were cut")
    for sd, joined in arm_joined(body).items():
        if joined > ARM_JOINED_LIMIT:
            print(f"fit: FAIL weights, the inside of the {'left' if sd == 'L' else 'right'} forearm moves with the body: "
                  f"{joined} edges run from it straight to the body (limit {ARM_JOINED_LIMIT}), and the skin will hang "
                  "from the arm to the hip as it moves. The elbow or wrist is likely off the arm: measure that side's "
                  "arm by slices and give its joints in `joints_right` (or correct `joints`)")
    if pieces and fit["hands"].get("cuff_with_forearm"):
        # With its own hands taken off, what the body still has on a hand's bones is the end of the sleeve. A
        # wide cuff that turns with the wrist is cut by the hand inside it: the cloth creases at its edge and
        # the skin shows through in slits. The setting gives that cloth to the forearm, so the cuff is a stiff
        # ring the hand turns in. (Not for a bare arm, whose end is drawn onto the hand below.)
        for piece, sd in zip(pieces, "LR"):
            if "bare_cut" in piece.keys():
                continue
            fore = body.vertex_groups.get("fore." + sd)
            mine = {g.index for g in body.vertex_groups if g.name.endswith("." + sd)
                    and g.name.split(".")[0] in ("hand", "thumb", "index", "middle", "ring", "little")}
            moved = 0
            for v in body.data.vertices:
                w = sum(g.weight for g in v.groups if g.group in mine)
                if w > 1e-4:
                    for gi in [g.group for g in v.groups if g.group in mine]:
                        body.vertex_groups[gi].remove([v.index])
                    fore.add([v.index], w, "ADD")
                    moved += 1
            print(f"fit: hands, {sd} cuff: {moved} vertices of the sleeve's end go with the forearm, not the hand")
    if pieces:
        for before, after in hand_graft.seal(body, pieces):
            print(f"fit: hands, a bare arm's end drawn in onto the hand: the ring stood {1000 * before:.1f} mm off "
                  f"the hand's skin, now {1000 * after:.1f} mm")
        # Joining consumes the hand objects. Read the cut type on each side first.
        bare = [sd for sd, piece in zip("LR", pieces) if "bare_cut" in piece]
        ring = hand_graft.join(body, pieces)
        if fit["hands"].get("blend_bare_wrist", False):
            for sd in bare:
                count = hand_graft.blend_bare_wrist(body, src, sd)
                print(f"fit: hands, {sd} bare wrist blended over {count} vertices")
        if ring:
            print(f"fit: hands, {ring} vertices on the ring where a bare arm meets its hand share their normals")
        body["hand_material"] = len(body.data.materials) - 1  # (the rig measures a hand's whole skin by it)
        # The hands' surface is the body's: a generator's own material comes with metallic at 1 and no map (Tripo),
        # which in plain light draws skin as dark metal beside a body whose material was set matt. Only values
        # the two materials set by number are matched; one driven by a texture is left.
        try:
            own = next(n for n in body.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            theirs = next(n for n in body.data.materials[-1].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            matched = []
            for name in ("Metallic", "Roughness", "Specular IOR Level"):
                a_, b_ = own.inputs.get(name), theirs.inputs.get(name)
                if a_ and b_ and not a_.is_linked and not b_.is_linked and abs(a_.default_value - b_.default_value) > 0.01:
                    matched.append(f"{name.lower()} {b_.default_value:.2f} to {a_.default_value:.2f}")
                    b_.default_value = a_.default_value
            if matched:
                print("fit: hands, their surface matched to the body's (" + ", ".join(matched) + ")")
        except StopIteration:
            pass
    for r in recolour(body, fit.get("recolour", ()), fit.get("gamma")):
        print(f"fit: recolour {r['name']}: {r['texels']} texels ({100 * r['share']:.0f}% of the paint between its "
              f"heights) moved from {r['was']}")
    body.data.transform(Matrix.Scale(scale, 4))  # the whole model, evenly: nothing is stretched or re-posed
    lift = -min(v.co.z for v in body.data.vertices)  # soles on the floor
    body.data.transform(Matrix.Translation((0, 0, lift)))
    body.data.update()
    placed = lambda p: Vector(p) * scale + Vector((0, 0, lift))  # noqa: E731  a point on the model, as saved
    if fit.get("gamma"):  # generated textures come back darker than the picture they were made from
        for img in {n.image for m in body.data.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE"
                    and n.outputs[0].links and n.outputs[0].links[0].to_socket.name == "Base Color"}:
            px = pixels_of(img)
            px[:, :, :3] = np.clip(px[:, :, :3], 0, 1) ** float(fit["gamma"])
            img.pixels.foreach_set(px.ravel())
            img.update()
            img.pack()

    on_head = lambda p: list(placed(p))  # noqa: E731
    face = fit["face"]
    if fit.get("arm_twist", True):
        for sd, count in arm_twist(body, {k: placed(v) for k, v in src.items()}).items():
            print(f"fit: arms, {sd} shoulder: {count} vertices swing with the arm and do not turn with it; the upper "
                  f"arm's turn comes in from {ARM_TWIST[0]} to {ARM_TWIST[1]} of the way to the elbow")
    body["rest"] = "a_pose"
    body["joints"] = json.dumps({k: list(placed(v)) for k, v in src.items()})
    if fingers:  # each finger's root, middle and tip and the palm's facing, for the rig to build and curl them
        body["fingers"] = json.dumps({sd: {"palm": h["palm"], "axis": h["axis"], "fingers": [
            {"name": f["name"], "joints": [list(placed(j)) for j in f["joints"]]} for f in h["fingers"]]}
            for sd, h in fingers.items()})
    body["face"] = json.dumps({
        "eyes": [on_head(p) for p in marks["eyes"]], "brows": [on_head(p) for p in marks["brows"]],
        "mouth": on_head(marks["mouth"]), "eye_size": [x * scale for x in face["eye_size"]],
        "brow_size": [x * scale for x in face["brow_size"]], "mouth_width": face["mouth_width"] * scale,
        "half_width": face["half_width"] * scale, "moustache": bool(face.get("moustache")),
        "lid": float(face.get("lid", 0)),
        # (a kept painted face: how far the brow's skin tilts with the control, and how far the iris slides
        #  toward the nose at a full glance, in iris radii; facepaint.py)
        "brow_tilt": float(face.get("brow_tilt", 0.6)), "iris_in": float(face.get("iris_in", 0.85)),
        # the chin's underside (the jaw key moves what is between it and the lips): given, or a mouth's width down
        "chin": placed((0, 0, face["chin"])).z if "chin" in face
        else on_head(marks["mouth"])[2] - 1.2 * face["mouth_width"] * scale,
        **facepaint.store(seen, placed, scale, fit.get("gamma"), keep=face.get("paint") == "keep",
                           centre_gaze=face.get("centre_gaze") is True)})
    if args.preview:
        preview(body, Path(args.preview))
    bpy.ops.file.pack_all()
    out = Path(args.out).resolve()
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    print(f"FIT scale {scale:.3f}, {len(body.data.polygons)} faces, {unweighted} vertices had no weight -> {out}")


if __name__ == "__main__":
    main()
