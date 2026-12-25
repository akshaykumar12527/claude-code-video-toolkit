"""Interchangeable surface cuts and hanging panels for upright fitted characters.

Work on the current evaluated pose. Use a fresh change for every frame.
"""

from contextlib import contextmanager

import numpy as np

from garment import panel_triangles, wrap_sections

LOOKS = {
    "everyday": ("T-shirt", "trousers", "shoes"),
    "linen": ("shirt", "trousers", "shoes"),
    "knit": ("jumper", "skirt", "shoes"),
    "travel": ("shirt", "jacket", "trousers", "shoes", "bag"),
    "rain": ("jumper", "long coat", "trousers", "shoes"),
    "evening": ("dress", "shoes"),
    "kitchen": ("T-shirt", "trousers", "apron", "shoes"),
}
INK = "#263451"
CREAM = "#FFF0CE"
GOLD = "#FFB842"
CLOTH = {"skirt": "#315973", "dress": "#973A58", "long coat": "#C47625", "apron": "#EDF1DD"}


def coordinates(mesh):
    a = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", a.ravel())
    return a


def triangles(mesh):
    mesh.calc_loop_triangles()
    a = np.empty((len(mesh.loop_triangles), 3), np.int32)
    mesh.loop_triangles.foreach_get("vertices", a.ravel())
    return a


def hanging(rest, posed, faces, joints, seated):
    """Warp the lap into the cutting frame and undo that warp after fitting."""
    z = rest[:, 2]
    hip, neck, knee = (joints[k][2] for k in ("pelvis", "neckb", "kn"))
    waist = hip + 0.29 * (neck - hip)
    at = posed[abs(z - waist) < 0.012]
    if not len(at):
        raise ValueError("No waist section")
    top, front = np.median(at[:, 2]), np.min(at[:, 1]) + 0.015

    def bend(y):
        return 0.028 * np.logaddexp(0, (front - y) / 0.028) if seated else 0.0

    base = posed.copy()
    base[:, 2] -= bend(base[:, 1])
    hem = base[abs(z - (knee - 0.10)) < 0.01, 2]
    if not len(hem):
        raise ValueError("No hem section")
    end = np.median(hem)
    lower = faces[(z < waist + 0.13)[faces].all(1)]
    rings = wrap_sections(base, lower, np.linspace(top + 0.20 * (end - top), end, 97), gap=0.005)
    rings[:, :, 2] += bend(rings[:, :, 1])
    return rings


def protect_head(rest, joints, neck_weights, colours, swatches=()):
    """Protect the head and dark hair extending below a fitted neck."""
    shoulder = joints["sh"]
    x, _, z = rest.T
    near = (z >= shoulder[2] - 0.025) & (abs(x) < shoulder[0] * 1.35)
    dark = (colours.max(1) < 0.27) & (np.ptp(colours, axis=1) < 0.10)
    protected = (neck_weights > 0.50) | (dark & near)
    # A saturated collar can lie above the neck seam and move with the head.
    # Limit the exception to a match with the fitted clothing at shoulder height.
    collar = near & (z < joints["neckb"][2] + 0.055)
    for swatch in np.atleast_2d(swatches):
        if swatch.size == 3 and np.ptp(swatch) > 0.30:
            match = np.linalg.norm(colours - swatch, axis=1) < 0.18
            protected[collar & match & ~dark] = False
    return protected


def mask_head(body, rest, fit):
    from hair import _colours

    group = body.vertex_groups.get("neck")
    if group is None:
        raise ValueError("The wardrobe requires a fitted neck")
    weights = np.zeros(len(rest))
    for v in body.data.vertices:
        for g in v.groups:
            if g.group == group.index:
                weights[v.index] = g.weight
    if not body.data.uv_layers.active:
        raise ValueError("The wardrobe requires the fitted UV map")
    colours, known = _colours(body)
    colours[~known] = 1
    return protect_head(rest, fit["joints"], weights, colours, fit.get("clothes", {}).get("colours", ()))


def cuts(rest, fit, items, protected=None, *, floor=0.0):
    """Signed distances in bind space. The last visible cloth owns the surface."""
    j = fit["joints"]
    right = fit.get("joints_right", j)
    if j["neckb"][2] <= j["pelvis"][2] or j["sh"][0] <= 0 or min(j["wr"][0], right["wr"][0]) <= j["sh"][0]:
        raise ValueError("Expected upright joints and positive wrist distances beyond the shoulders")
    x, y, z = rest.T
    hip, neck = j["pelvis"][2], j["neckb"][2]
    size = neck - hip
    side = np.abs(x)
    width = j["sh"][0]
    h = (z - hip) / size
    u = side / width
    centre = j["pelvis"][1] + np.clip(h, 0, 1) * (j["neckb"][1] - j["pelvis"][1])
    front = (centre - y) / width
    wrist = np.where(x < 0, right["wr"][0], j["wr"][0])
    arm = (side - width) / (wrist - width)
    # Keep the face and both hands in the original material.
    neck_edge = (neck - z) / size
    sleeve = np.minimum(u - 0.73, neck_edge + 0.13)
    cap = np.minimum(np.maximum(neck_edge, sleeve), 0.98 - arm)
    if protected is not None:
        cap = np.where(protected, -1.0, np.minimum(neck_edge + 0.11, 0.98 - arm))
    base = np.minimum(cap, h + 0.035)

    def inside(*fields):
        return np.minimum.reduce(fields)

    ankle = j["an"][2]
    if "trousers" in items:
        yield "trousers", 0.20 - h, "#354661"
        yield "turnup", 0.025 - abs(z - ankle - 0.035), "#52677D"
    elif set(items).intersection(("skirt", "dress")):
        yield "tights", 0.20 - h, "#262539"
    if "shoes" in items:
        yield "shoe", ankle + 0.012 - z, "#8F472C"
        yield "welt", floor + 0.037 - z, "#DA9959"
        yield "sole", floor + 0.022 - z, "#382C39"
    if "T-shirt" in items:
        yield "undersleeve", inside(base, arm - 0.37), "#F1D9AF"
        short = np.minimum(base, 0.37 - arm)
        yield "tee", short, "#146D73"
        yield "rib", inside(short, np.maximum(0.048 - abs(arm - 0.37), 0.05 - abs(h - 0.65))), "#4AB3A8"
        yield "tape", inside(short, 0.019 - abs(h - 0.56)), CREAM
        yield "neck", inside(short, 0.09 - abs(h - 1), 0.53 - u), INK
    if "shirt" in items:
        yield "linen", base, "#A7CFE7"
        yield "band", inside(base, front, 0.065 - u), "#6093B8"
        yield "collar", inside(base, front, h - 0.72 - abs(u - 0.33) * 0.78, 0.68 - u), "#F7F1DE"
        yield "cuff", inside(base, arm - 0.86), "#E5E7D7"
        yield "stud", inside(base, front, 0.059 - u, 0.026 - abs((h + 0.09) % 0.175 - 0.0875)), INK
    if "jumper" in items:
        yield "wool", base, "#AD432F"
        yield (
            "rib",
            inside(base, np.maximum.reduce([0.09 - h, arm - 0.84, np.minimum(h - 0.875, 0.57 - u)])),
            "#702940",
        )
        for k, colour in enumerate((GOLD, CREAM, "#EB8245")):
            yield f"stripe{k}", inside(base, 0.042 - abs(h - 0.56 - k * 0.10)), colour
    if "dress" in items:
        yield "bodice", base, CLOTH["dress"]
        yield "trim", inside(base, np.maximum(arm - 0.86, np.minimum(h - 0.89, 0.64 - u))), "#E49787"
        yield "sash", inside(base, 0.05 - abs(h - 0.25)), "#531E44"
    if "jacket" in items or "long coat" in items:
        long = "long coat" in items
        opening = (0.11 if long else 0.2) + 0.47 * np.maximum(0, h - 0.33)
        edge = np.maximum(u - opening, -front)
        outer = inside(base, edge, 0.88 - arm)
        yield "outer", outer, CLOTH["long coat"] if long else "#22575E"
        yield (
            "lapel",
            inside(outer, front, h - 0.38, opening + 0.23 - u, 1.04 - h),
            "#F0A63B" if long else "#163342",
        )
        yield (
            "pocket_welt",
            inside(outer, front, 0.033 - abs(h - 0.24 - u * 0.13), 0.24 - abs(u - 0.73)),
            "#5E3F37" if long else "#0B3545",
        )
        yield (
            "buttons",
            inside(outer, front, 0.07 - abs(u - 0.33), 0.035 - abs((h + 0.035) % 0.19 - 0.095), 0.56 - h),
            GOLD,
        )
    if "apron" in items:
        bib = np.maximum(0.57 - u, 0.10 - abs(u - 0.46))
        yield (
            "bib",
            inside(base, front, np.maximum(np.minimum(bib, 0.76 - h), 0.10 - abs(u - 0.46))),
            CLOTH["apron"],
        )
        yield "ties", inside(base, 0.055 - abs(h - 0.28)), "#C66437"
        yield "pocket", inside(base, front, 0.34 - u, 0.106 - abs(h - 0.52)), "#EBA05C"
    if "bag" in items:
        yield "straps", inside(base, h - 0.39, 0.105 - abs(u - 0.72 + 0.24 * (1 - h))), "#65362C"
        yield "buckle", inside(base, front, 0.12 - abs(u - 0.64), 0.041 - abs(h - 0.67)), GOLD


def paint(mesh, layers):
    """Interpolate signed distances before cutting, so edges can cross a triangle."""
    import kit

    if not mesh.materials or any(not m or not m.node_tree for m in mesh.materials):
        raise ValueError("Expected a fitted mesh with node materials")
    fields = {}
    for name, distance, _ in layers:
        attr = mesh.attributes.new("cut_" + name, "FLOAT", "POINT")
        fields[name] = attr.name
        attr.data.foreach_set("value", np.ascontiguousarray(distance, dtype=np.float32))
    for index, original in enumerate(list(mesh.materials)):
        material = original.copy()
        mesh.materials[index] = material
        tree = material.node_tree
        shader = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if shader is None:
            raise ValueError("Expected a Principled BSDF on each material")
        socket = shader.inputs["Base Color"]
        colour = socket.links[0].from_socket if socket.is_linked else None
        for name, _, dye in layers:
            field = tree.nodes.new("ShaderNodeAttribute")
            field.attribute_name = fields[name]
            select = tree.nodes.new("ShaderNodeMath")
            select.operation = "GREATER_THAN"
            select.inputs[1].default_value = 0.0
            tree.links.new(field.outputs["Fac"], select.inputs[0])
            mix = tree.nodes.new("ShaderNodeMixRGB")
            tree.links.new(select.outputs[0], mix.inputs[0])
            if colour is not None:
                tree.links.new(colour, mix.inputs[1])
            else:
                mix.inputs[1].default_value = socket.default_value
            mix.inputs[2].default_value = (*kit.color(dye), 1)
            colour = mix.outputs[0]
        if colour is not None:
            tree.links.new(colour, socket)


def panel(name, rings):
    import bpy
    import kit

    start, count, rows = {
        "long coat": (4, 88, 97),
        "apron": (-17, 34, 86),
        "dress": (0, 96, 97),
        "skirt": (0, 96, 77),
    }[name]
    faces = panel_triangles(rows, start=start, count=count)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(rings[:rows].reshape(-1, 3).tolist(), [], faces.tolist())
    mesh.update()
    mesh.materials.append(kit.mat(name, CLOTH[name], 0.84))
    mesh.materials.append(kit.mat("binding", GOLD if name != "apron" else "#C66437", 0.75))
    mesh.materials.append(kit.mat("seam", "#5A3036" if name != "apron" else "#34827E"))
    row = faces.min(1) // 96
    col = (faces[:, 0] - start) % 96
    accent = (row >= rows - 4) | (row < 3)
    if count < 96:
        accent |= (col == 0) | (col == count - 1)
    indices = np.where(accent, 1, np.where(row == rows - 6, 2, 0))
    mesh.polygons.foreach_set("material_index", indices.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    return kit.link(bpy.data.objects.new(name, mesh))


def bag(rest, posed, faces, j):
    """Round leather day bag on the back. Stand it off the deepest nearby fold."""
    import kit

    hip = j["pelvis"][2]
    height = j["neckb"][2] - hip
    band = abs(rest[:, 2] - (hip + 0.59 * height)) < 0.01
    at = posed[band]
    if not len(at):
        raise ValueError("No back section")
    mid = np.median(at[:, 2])
    cx = np.median(at[:, 0] - rest[band, 0])
    w, h, depth = j["sh"][0] * 1.22, height * 0.54, height * 0.19
    tri = posed[faces]
    lo, hi = tri.min(1), tri.max(1)
    near = (
        (lo[:, 0] < cx + w / 2)
        & (hi[:, 0] > cx - w / 2)
        & (lo[:, 2] < mid + h / 2)
        & (hi[:, 2] > mid - h / 2)
    )
    if not near.any():
        raise ValueError("No triangles near bag")
    back = hi[near, 1].max() + 0.001
    yield kit.box(
        "bag", (w, depth, h), kit.mat("leather", "#A3542E"), loc=(cx, back + depth / 2, mid), bevel=0.023
    )
    yield kit.box(
        "flap",
        (w * 0.94, 0.022, h * 0.41),
        kit.mat("flap", "#D98238"),
        loc=(cx, back + depth + 0.0112, mid + h * 0.22),
        bevel=0.009,
    )
    yield kit.box(
        "clasp",
        (w * 0.16, 0.008, h * 0.18),
        kit.mat("brass", GOLD, 0.32, 0.6),
        loc=(cx, back + depth + 0.0264, mid + h * 0.10),
        bevel=0.003,
    )


@contextmanager
def wear(body, fit, items, *, seated=False):
    """Apply one outfit for a still. Restore the source even if the render fails."""
    import bpy
    import kit
    from mathutils import Matrix
    from mathutils.bvhtree import BVHTree

    items = (items,) if isinstance(items, str) else tuple(items)
    known = {item for outfit in LOOKS.values() for item in outfit}
    if set(items) - known or not items or len(set(items) & CLOTH.keys()) > 1:
        raise ValueError("Choose known items with at most one hanging panel")
    for group in ({"T-shirt", "shirt", "jumper", "dress"}, {"jacket", "long coat"}):
        if len(set(items) & group) > 1:
            raise ValueError("Choose one base top and one outer layer")
    source = body.data
    rest = coordinates(source)
    hidden = body.hide_render
    mesh = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    pieces = [kit.link(bpy.data.objects.new("dressed", mesh))]
    original = set(bpy.data.materials)
    created = None
    try:
        posed = coordinates(mesh)
        faces = triangles(mesh)

        def loops(data):
            indices = np.empty(len(data.loops), dtype=np.int32)
            data.loops.foreach_get("vertex_index", indices)
            return indices

        if posed.shape != rest.shape or not np.array_equal(loops(mesh), loops(source)):
            raise ValueError("Need matching rest and posed topology")
        protected = mask_head(body, rest, fit)
        layers = list(cuts(rest, fit, items, protected, floor=rest[:, 2].min()))
        paint(mesh, layers)
        for name in set(items) & CLOTH.keys():
            pieces.append(panel(name, hanging(rest, posed, faces, fit["joints"], seated)))
        if "bag" in items:
            pieces.extend(bag(rest, posed, faces, fit["joints"]))
        body.hide_render = True
        trees = []
        checks = {}
        for ob in pieces:
            # Kit boxes carry their centres as object translations. Bake these
            # before assigning a shared transform and comparing local triangles.
            if ob.location.length:
                ob.data.transform(Matrix.Translation(ob.location.copy()))
            ob.matrix_world = body.matrix_world.copy()
            tree = BVHTree.FromPolygons(
                coordinates(ob.data).tolist(), triangles(ob.data).tolist(), all_triangles=True
            )
            checks[ob.name] = sum(len(prev.overlap(tree)) for prev in trees)
            trees.append(tree)
        created = set(bpy.data.materials) - original
        yield checks
    finally:
        body.hide_render = hidden
        for ob in pieces:
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(data)
        if created is None:
            created = set(bpy.data.materials) - original
        for mat in created:
            if not mat.users:
                bpy.data.materials.remove(mat)
