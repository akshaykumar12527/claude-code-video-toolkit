"""Gather a swept lock and its finer strands inside the wall of a copper tie."""

from __future__ import annotations

import numpy as np


def gather(rings, pieces):
    """Fit the hair at a tie without increasing the outside diameter.

    Supply the ordered rings of the round band and (points, faces) pairs for
    every strand that passes through it. Use one coordinate system throughout.
    For the upper band include only faces on the root section of each guide.
    Returns replacement points and the ratio at the narrowest section.
    """
    rings = np.asarray(rings, float)
    if (
        rings.ndim != 3
        or rings.shape[-1] != 3
        or rings.shape[0] < 2
        or rings.shape[1] < 3
        or not np.isfinite(rings).all()
    ):
        raise ValueError("Use finite rings of three or more points")
    centres = rings.mean(axis=1)
    centre = centres.mean(axis=0)
    axis = centres[-1] - centres[0]
    length = float(np.linalg.norm(axis))
    if length <= 0:
        raise ValueError("Tie ends must differ")
    axis /= length
    z = (centres - centre) @ axis
    local = rings - centres[:, None]
    radius = np.linalg.norm(local, axis=2)
    if (
        np.any(np.diff(z) <= 0)
        or radius.min() <= 0
        or np.max(np.abs(local @ axis)) > length * 0.0001
        or np.max(np.abs(centres - centre - z[:, None] * axis)) > length * 0.0001
    ):
        raise ValueError("Use concentric perpendicular rings in axial order")
    # Use inscribed radius, including the bevel, instead of the vertex radius.
    unit = local / radius[:, :, None]
    # Use a signed step. Merely checking the cosine would accept a ring
    # that traces the same arc in both directions.
    step = 2 * np.pi / rings.shape[1]
    across = unit[0, 0]
    along = np.cross(axis, across)
    if np.dot(along, unit[0, 1]) < 0:
        along = -along
    phase = np.arange(rings.shape[1])[:, None] * step
    expected = np.cos(phase) * across + np.sin(phase) * along
    if not np.allclose(unit, expected, rtol=0.0, atol=0.0001):
        raise ValueError("Align the corners of regular rings")
    limit = radius.min() * np.cos(np.pi / rings.shape[1]) * 0.94
    peak = 0.0
    extent = 0.0
    entries = []
    for points, faces in pieces:
        points = np.asarray(points, float)
        faces = np.asarray(faces)
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise ValueError("Use finite points with three coordinates")
        if (
            faces.ndim != 2
            or faces.shape[1] != 3
            or faces.dtype.kind not in "ui"
            or not len(faces)
            or faces.min() < 0
            or faces.max() >= len(points)
        ):
            raise ValueError("Index each triangle into its strand vertices")
        offset = points - centre
        t = offset @ axis
        radial = offset - t[:, None] * axis
        depths = t[faces]
        through = faces[(depths.min(1) <= z[-1]) & (depths.max(1) >= z[0])]
        if not len(through):
            raise ValueError("No strand crosses the tie")
        # A long edge can pass through the entire tie. Include both ends.
        ids = np.unique(through)
        peak = max(peak, float(np.max(np.linalg.norm(radial[ids], axis=1))))
        extent = max(extent, float(np.max(np.abs(t[ids]))))
        entries.append((points, t, radial, np.unique(faces)))
    if not entries:
        raise ValueError("Supply the locks that pass through the tie")
    ratio = limit / peak if peak > limit else 1.0
    result = []
    for points, t, radial, ids in entries:
        factor = np.clip(1.0 - (np.abs(t[ids]) - extent) / (length * 1.12), 0.0, 1.0)
        delta = (ratio - 1.0) * factor * factor * (3.0 - 2.0 * factor)
        fitted = points.copy()
        fitted[ids] += radial[ids] * delta[:, None]
        result.append(fitted)
    return result, ratio
