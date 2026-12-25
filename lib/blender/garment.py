"""Section a posed mesh to fit a hanging garment. Coordinates are in metres."""
import numpy as np


def wrap_sections(points, triangles, levels, *, gap=0.006, sides=96):
    """Return rings around both legs, starting at the front and turning towards +X.

    Supply XYZ in a slicing frame, triangles from the covered region only and
    descending Z levels. Keep hands out of the fit but include them when testing
    the finished cloth against the whole body. Test again after any deformation.
    """
    p = np.asarray(points, dtype=float)
    f = np.asarray(triangles)
    z = np.asarray(levels, dtype=float)
    if p.ndim != 2 or p.shape[1] != 3 or not np.isfinite(p).all():
        raise ValueError("Expected finite XYZ positions")
    if (f.ndim != 2 or f.shape[1] != 3 or f.dtype.kind not in 'iu' or
            not f.size or f.min() < 0 or f.max() >= len(p)):
        raise ValueError("Expected triangle indices into points")
    if z.ndim != 1 or len(z) < 2 or not np.isfinite(z).all() or not (np.diff(z) < 0).all():
        raise ValueError("Expected descending slice heights")
    if not isinstance(sides, (int, np.integer)) or sides < 12 or not np.isfinite(gap) or gap <= 0:
        raise ValueError("Use a positive gap and at least twelve sides")
    a = np.arange(sides) * (2 * np.pi / sides)
    rays = np.column_stack((np.sin(a), -np.cos(a)))
    dot = rays @ rays.T
    i, j = f.ravel(), f[:, [1, 2, 0]].ravel()
    up = p[i, 2] < p[j, 2]
    lo, hi = p[np.where(up, i, j)], p[np.where(up, j, i)]
    vertices = p[np.unique(i)]
    offsets = []
    for h in z:
        hit = (lo[:, 2] <= h) & (hi[:, 2] >= h) & (hi[:, 2] > lo[:, 2])
        if not hit.any():
            raise ValueError(f"No section at {h:g}")
        base = lo[hit]
        delta = hi[hit] - base
        xy = base[:, :2] + delta[:, :2] * ((h - base[:, 2]) / delta[:, 2])[:, None]
        offsets.append((xy @ rays.T).max(axis=0))
    # At both ends of a band enclose all original vertices in the band
    # and all intersections with the two cutting planes.
    support = np.array(offsets)
    for k, (top, bottom) in enumerate(zip(z, z[1:])):
        inside = vertices[(vertices[:, 2] <= top) & (vertices[:, 2] >= bottom)]
        extent = np.maximum(offsets[k], offsets[k + 1])
        if len(inside):
            extent = np.maximum(extent, (inside[:, :2] @ rays.T).max(axis=0))
        support[k:k + 2] = np.maximum(support[k:k + 2], extent)
    # Spread sharp changes outwards only.
    for _ in range(10):
        support[1:-1] = np.maximum(support[1:-1], (support[:-2] + support[2:]) * .5)
    rings = []
    for h, extent in zip(z, support):
        centre = 2 * extent @ rays / sides
        limit = extent + gap - rays @ centre
        if limit.min() <= 0:
            raise ValueError("Section too thin to centre")
        r = np.min(limit / np.where(dot > 1e-8, dot, 1e-16), axis=1)
        rings.append(np.column_stack((centre + r[:, None] * rays, np.full(sides, h))))
    return np.stack(rings)


def panel_triangles(rows, sides=96, *, start=0, count=None):
    """Join consecutive columns of the rings, wrapping across the front.

    count measures intervals, so count=sides closes the skirt. The returned
    indices address rings.reshape(-1, 3). The outside faces away from the axis.
    """
    if count is None:
        count = sides
    if (not all(isinstance(n, (int, np.integer)) for n in (rows, sides, start, count))
            or rows < 2 or sides < 3 or not 1 <= count <= sides):
        raise ValueError("Invalid panel dimensions")
    col = (np.arange(count) + int(start) % int(sides)) % sides
    row = np.arange(rows - 1)[:, None] * sides
    left = (row + col).ravel()
    right = (row + (col + 1) % sides).ravel()
    return np.vstack((np.column_stack((left, left + sides, right + sides)),
                      np.column_stack((left, right + sides, right))))
