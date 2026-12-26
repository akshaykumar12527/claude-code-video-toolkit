"""Export a clay study of a pose or a short Blender action to one local HTML file."""

from __future__ import annotations

import base64
import gzip
import json
from pathlib import Path

import numpy as np


def _surface(obj, graph):
    """Use the evaluated mesh in world space. Keep only vertices used in triangles."""
    if obj.type != "MESH":
        raise ValueError("Supply ordinary mesh objects")
    if not obj.visible_get():
        raise ValueError("Show each mesh in the active viewport before exporting")
    evaluated = obj.evaluated_get(graph)
    if not evaluated.is_evaluated:
        raise ValueError("Enable each mesh in the viewport before exporting")
    mesh = evaluated.data
    matrix = np.asarray(evaluated.matrix_world, dtype=float)
    mesh.calc_loop_triangles()
    faces = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    if not len(faces):
        raise ValueError("Each object needs at least one triangle")
    mesh.loop_triangles.foreach_get("vertices", faces)
    indices, local = np.unique(faces, return_inverse=True)
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    normals = np.empty_like(points)
    mesh.vertices.foreach_get("co", points)
    mesh.vertices.foreach_get("normal", normals)
    linear = matrix[:3, :3]
    try:
        # Row vectors use the transpose of the usual normal matrix.
        axes = normals.reshape(-1, 3)[indices] @ np.linalg.inv(linear)
    except np.linalg.LinAlgError as error:
        raise ValueError("Remove objects with a singular transform") from error
    world = points.reshape(-1, 3)[indices] @ linear.T + matrix[:3, 3]
    return world, axes, local.reshape(-1, 3)


def _fit(points):
    centre = (points.max(0).astype(float) + points.min(0)) / 2
    radius = max(
        float(np.linalg.norm(points[i : i + 65536] - centre, axis=1).max())
        for i in range(0, len(points), 65536)
    )
    if not np.isfinite(radius) or not radius:
        raise ValueError("The selection needs a visible extent")
    return [*centre.tolist(), radius]


def _combine(parts, count):
    if not 1 <= count <= len(parts):
        raise ValueError("Select a base mesh")
    total = sum(len(p) for p, _, _ in parts)
    if total > 2**31 - 1 or sum(t.size for _, _, t in parts) > 2**31 - 1:
        raise ValueError("Use a smaller selection for the browser")
    positions, axes, triangles = [], [], []
    offset = 0
    for p, n, t in parts:
        if p.ndim != 2 or p.shape[1] != 3 or n.shape != p.shape or not len(p):
            raise ValueError("Each position needs a normal")
        if (
            t.ndim != 2
            or t.shape[1] != 3
            or not len(t)
            or t.dtype.kind not in "ui"
            or t.min() < 0
            or t.max() >= len(p)
        ):
            raise ValueError("Use complete triangles with valid indices")
        positions.append(p)
        axes.append(n)
        triangles.append(t.astype(np.int64) + offset)
        offset += len(p)
    p = np.vstack(positions).astype(float)
    n = np.vstack(axes).astype(float)
    if not np.isfinite(p).all() or not np.isfinite(n).all():
        raise ValueError("Use finite geometry")
    cut = sum(map(len, positions[:count]))
    unit = n / np.maximum(np.hypot.reduce(n, axis=1)[:, None], 1e-30)
    normals = np.round(unit * 127).astype("i1")
    return p, normals, triangles, cut


def _grid(p, triangles, origin, scale):
    grid = np.round((p - origin) / scale)
    if np.max(np.abs(grid)) > 32767:
        raise ValueError("The encoded position is out of range")
    # A thin piece can round to a line with nonzero extent. Keep at least one
    # visible triangle per object. A local close-up can use a finer scale.
    for faces in triangles:
        for index in range(0, len(faces), 4096):
            a, b, c = grid[faces[index : index + 4096]].transpose(1, 0, 2)
            if np.any(np.cross(b - a, c - a)):
                break
        else:
            raise ValueError("An object has no visible triangle at this scale. Export it separately.")
    error = float(np.max(np.linalg.norm(grid * scale - (p - origin), axis=1)))
    return grid.astype("<i2"), error


def _pack(parts, count):
    return _sequence([parts], count)


def _sequence(poses, count, *, expected=None):
    """Use one origin, scale and framing for the complete selection over time."""
    frames = []
    patches = []
    shape = None
    for parts in poses:
        p, n, tris, cut = _combine(parts, count)
        sizes = [(len(v), len(t)) for v, _, t in parts]
        ids = np.vstack(tris).ravel()
        if shape is None:
            shape = sizes
            base = ids
            split = sum(t.size for t in tris[:count])
            changes = np.diff(ids, prepend=0).astype("<i4")
            if not np.array_equal(np.cumsum(changes, dtype=np.int64), ids):
                raise ValueError("A triangle changed during packing")
            header = changes.nbytes
            lo = p.min(0)
            hi = p.max(0)
        elif sizes != shape:
            raise ValueError("Keep the number of used vertices and triangles fixed for each object")
        # A bent quad can use the other diagonal in an evaluated mesh. Store
        # only the triangle indices that differ from the first pose.
        different = np.flatnonzero(ids != base)
        # Check the whole requested clip at the first pose. Charge for the
        # actual changes to the index buffer as each pose becomes available.
        header += 8 * len(different)
        if header + 9 * len(p) * max(expected or 0, len(frames) + 1) >= 2**31:
            raise ValueError("Use fewer vertices or frames for the browser")
        patches.append(np.column_stack((different, ids[different])).astype("<u4"))
        frames.append((p, n))
        lo = np.minimum(lo, p.min(0))
        hi = np.maximum(hi, p.max(0))
    if not frames:
        raise ValueError("Choose at least one pose")
    origin = (lo + hi) * 0.5
    scale = float(np.max(hi - origin)) / 32767
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("The selection needs a finite extent")
    vertices = len(p)
    samples = vertices * len(frames)
    raw = bytearray(header + 9 * samples)
    raw[: changes.nbytes] = changes.tobytes()
    grid = np.frombuffer(raw, "<i2", 3 * samples, header).reshape(-1, vertices, 3)
    normals = np.frombuffer(raw, "i1", 3 * samples, header + samples * 6).reshape(-1, vertices, 3)
    error = 0.0
    cursor = changes.nbytes
    for i, ((points, axes), patch) in enumerate(zip(frames, patches)):
        raw[cursor : cursor + patch.nbytes] = patch.tobytes()
        cursor += patch.nbytes
        ids = base.copy()
        ids[patch[:, 0]] = patch[:, 1]
        triangles = np.split(ids.reshape(-1, 3), np.cumsum([t for v, t in shape[:-1]], dtype=int))
        grid[i], delta = _grid(points, triangles, origin, scale)
        normals[i] = axes
        error = max(error, delta)
    # Fit the points as the browser receives them, including rounding.
    views = [_fit(grid.reshape(-1, 3))]
    if count < len(shape):
        views.extend((_fit(grid[:, :cut].reshape(-1, 3)), _fit(grid[:, cut:].reshape(-1, 3))))
    meta = dict(vertices=vertices, indices=len(base), split=split, views=views)
    if len(frames) > 1:
        meta["patches"] = [len(a) for a in patches]
        # Fixed width subtraction wraps. The corresponding typed array in
        # the viewer wraps the sums back to the original values.
        for i in range(len(frames) - 1, 0, -1):
            grid[i] -= grid[i - 1]
            normals[i] -= normals[i - 1]
    data = base64.b64encode(gzip.compress(raw, compresslevel=3, mtime=0)).decode("ascii")
    return meta, data, error


def save_orbit(path, objects, *, detail=(), first=None, last=None):
    """Write a private WebGL 2 study of explicit mesh objects of a pose or short action.

    Pass the body in objects and an optional second group in detail. Each mesh
    must be visible in the active view layer. Render visibility is ignored.
    Omit first and last for the current pose. For a short clip use two
    increasing integer frames, both inclusive. Keep the vertex and triangle
    counts fixed. Each pose is stored in memory during export.
    The file contains recoverable geometry with approximate normals. Materials
    and rigs are omitted. Returns the maximum vertex displacement in world
    units after packing. Inspect the result before sharing.
    Use Blender for the original surfaces and exact measurements.
    """
    import bpy

    target = Path(path).absolute()
    if target.suffix.lower() != ".html":
        raise ValueError("Choose an HTML file for this view")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    base = list(objects)
    items = base + list(detail)
    layer = bpy.context.view_layer
    layer.update()
    # Different linked libraries can each have an object with the same name.
    if not base or len(set(items)) != len(items) or not set(items).issubset(layer.objects):
        raise ValueError("Choose a base and distinct objects from the active view layer")

    def current():
        graph = bpy.context.evaluated_depsgraph_get()
        return [_surface(obj, graph) for obj in items]

    if first is None and last is None:
        meta, data, error = _pack(current(), len(base))
    else:
        if type(first) is not int or type(last) is not int or first >= last:
            raise ValueError("Supply two increasing integer frames")
        scene = bpy.context.scene
        fps = scene.render.fps / scene.render.fps_base
        if not np.isfinite(fps) or fps <= 0:
            raise ValueError("Use a positive scene frame rate")

        def poses():
            for frame in range(first, last + 1):
                scene.frame_set(frame)
                if scene.frame_current != frame:
                    raise ValueError("Frame falls outside the scene limits")
                yield current()

        old, part = scene.frame_current, scene.frame_subframe
        try:
            meta, data, error = _sequence(poses(), len(base), expected=last - first + 1)
        finally:
            scene.frame_set(old, subframe=part)
        meta.update(first=first, fps=fps)
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    page = html.replace("{{MESH}}", data).replace("{{SETTINGS}}", json.dumps(meta, allow_nan=False))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as file:
        file.write(page)
    return error
