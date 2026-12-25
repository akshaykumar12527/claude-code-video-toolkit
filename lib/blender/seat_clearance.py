"""Minimum height of a triangle surface over a horizontal seat footprint."""

from __future__ import annotations

import numpy as np


def _clip(vertices, axis, sign, limit):
    """Clip an ordered polygon in XYZ against sign * coordinate <= limit."""
    if not vertices:
        return []
    keep = []
    a = vertices[-1]
    da = limit - sign * a[axis]
    for b in vertices:
        db = limit - sign * b[axis]
        if da < 0 < db or db < 0 < da:
            # Interpolate from the closer end. Keep the point on the clipping plane.
            if abs(da) <= abs(db):
                edge = a + (b - a) * (da / (da - db))
            else:
                edge = b + (a - b) * (db / (db - da))
            edge[axis] = sign * limit
            keep.append(edge)
        if db >= 0:
            keep.append(b)
        a, da = b, db
    return keep


def lowest_over(vertices, triangles, centre, half_size):
    """Return the lowest world Z over a closed XY rectangle, or None for no overlap.

    Supply world vertices (N by 3), integer triangles (M by 3), a centre
    (x, y) and two positive half sizes. Only the supplied faces count.
    A triangle can cover the seat even when all its vertices miss it.
    Keep a tolerance for float precision and check the actual prop too.
    """
    if any(np.iscomplexobj(a) for a in (vertices, centre, half_size)):
        raise ValueError("Supply real coordinates")
    v = np.asarray(vertices, dtype=float)
    tri = np.asarray(triangles)
    centre = np.asarray(centre, dtype=float)
    half = np.asarray(half_size, dtype=float)
    if centre.shape != (2,) or half.shape != (2,) or not np.all(half > 0):
        raise ValueError("Supply the XY centre and positive half sizes")
    if v.ndim != 2 or v.shape[1] != 3 or not all(np.isfinite(a).all() for a in (v, centre, half)):
        raise ValueError("Supply finite world coordinates, centre and dimensions")
    if tri.ndim != 2 or tri.shape[1] != 3 or not np.issubdtype(tri.dtype, np.integer):
        raise ValueError("Supply three integer vertex indices per face")
    if not len(tri):
        return None
    if tri.min() < 0 or tri.max() >= len(v):
        raise ValueError("Face index outside the evaluated mesh")
    with np.errstate(over="raise", invalid="raise"):
        try:
            low, high = centre - half, centre + half
            if np.any(low >= high):
                raise ValueError("Seat footprint lost precision at this location")
            return _minimum(v, tri, low, high)
        except FloatingPointError as error:
            raise ValueError("Rescale the mesh and seat to avoid overflow") from error


def _minimum(v, tri, low, high):
    # A shared outside half plane rules out a face in one pass.
    outside = (
        (v[:, 0] < low[0]).astype(np.uint8)
        | ((v[:, 0] > high[0]).astype(np.uint8) << 1)
        | ((v[:, 1] < low[1]).astype(np.uint8) << 2)
        | ((v[:, 1] > high[1]).astype(np.uint8) << 3)
    )
    used = np.zeros(len(v), dtype=bool)
    used[tri.ravel()] = True
    minimum = float(v[used & (outside == 0), 2].min(initial=np.inf))
    a, b, c = tri.T
    keep = (outside[a] & outside[b] & outside[c]) == 0
    # A clipped triangle cannot go below its lowest vertex.
    below = v[:, 2] < minimum
    keep &= below[a] | below[b] | below[c]
    for face in tri[keep]:
        polygon = list(v[face])
        for axis in (0, 1):
            polygon = _clip(polygon, axis, 1, high[axis])
            polygon = _clip(polygon, axis, -1, -low[axis])
        for point in polygon:
            minimum = min(minimum, float(point[2]))
    return minimum if np.isfinite(minimum) else None


def mesh_lowest_over(obj, centre, half_size, depsgraph):
    """Measure a Blender mesh in Object Mode using the current evaluated pose.

    Include each realised object separately. Pass a dependency graph
    with the same modifiers and pose as the shot.
    """
    if obj.type != "MESH" or obj.mode != "OBJECT":
        raise ValueError("Use a mesh in Object Mode")
    posed = obj.evaluated_get(depsgraph)
    mesh = posed.data
    mesh.calc_loop_triangles()
    xyz = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    triangles = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles.ravel())
    matrix = np.asarray(posed.matrix_world, dtype=float)
    world = xyz @ matrix[:3, :3].T + matrix[:3, 3]
    return lowest_over(world, triangles, centre, half_size)
