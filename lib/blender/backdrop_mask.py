"""Find clear patches of a set using conservative bounds on projected triangles."""

from __future__ import annotations

import math
from numbers import Real

import numpy as np


def _xy(data, label):
    values = np.asarray(data)
    if values.ndim != 2 or values.shape[1] != 2 or values.dtype.kind not in "iuf":
        raise ValueError(f"{label} needs two real coordinates per row")
    values = values.astype(np.float64, copy=False)
    if not np.isfinite(values).all():
        raise ValueError(f"{label} must be finite")
    return values


def uncovered(points, meshes, *, margin):
    """Return one boolean per projected point in a unit frame.

    Supply (xy, triangles) for each possible occluder. Use evaluated vertices
    and triangle indices. Project everything with the same camera and axes.
    Clip geometry to the near plane first if it crosses the eye. Use a
    rectilinear camera. Assume every face is opaque and in front of the set.

    Margin is a fraction of each image dimension. Allow for the measurement
    footprint, pixel rounding and filtering. A clear cell misses all expanded
    face rectangles and lies within the safe frame. False occlusions are OK.
    Check motion blur, defocus, displacement and moving shadows separately.
    """
    if (
        isinstance(margin, bool)
        or not isinstance(margin, Real)
        or not math.isfinite(margin)
        or not 0 <= margin < 0.5
    ):
        raise ValueError("margin must be finite and in [0, 0.5)")
    margin = float(margin)
    probe = _xy(points, "points")
    size = 512
    # A rectangle adds four signed corners. Two running sums recover the
    # number of faces covering each cell. The extra row and column are stops.
    grid = np.zeros((size + 1, size + 1), dtype=np.int64)
    for xy, triangles in meshes:
        coords = np.clip(_xy(xy, "vertices"), -1.0, 2.0)
        faces = np.asarray(triangles)
        if faces.ndim != 2 or faces.shape[1] != 3 or faces.dtype.kind not in "iu":
            raise ValueError("triangles need three integer vertex indices per row")
        if faces.size and (faces.min() < 0 or int(faces.max()) >= len(coords)):
            raise ValueError("triangle index outside the vertex array")
        for start in range(0, len(faces), 65536):
            corners = coords[faces[start : start + 65536]]
            lo = np.floor((corners.min(axis=1) - margin) * size)
            hi = np.floor((corners.max(axis=1) + margin) * size) + 1
            x0, y0 = np.clip(lo, 0, size).astype(np.intp).T
            x1, y1 = np.clip(hi, 0, size).astype(np.intp).T
            np.add.at(grid, (y0, x0), 1)
            np.add.at(grid, (y1, x1), 1)
            np.add.at(grid, (y0, x1), -1)
            np.add.at(grid, (y1, x0), -1)
    np.cumsum(grid, axis=1, out=grid)
    np.cumsum(grid, axis=0, out=grid)
    clear = ((probe > margin) & (probe < 1.0 - margin)).all(axis=1)
    x, y = np.floor(probe[clear] * size).astype(np.intp).T
    clear[clear] = grid[y, x] == 0
    return clear
