"""Measure a painted, front-facing head in units of eye spacing.

Points use the same coordinates as the uncentred model in the fit file (front is -Y, up is Z).
Colours are unlit sRGB values from zero to one. The profile describes a model, never a real person's age.
"""

from __future__ import annotations

import numpy as np


def chroma(rgb):
    return rgb / np.maximum(rgb.sum(axis=-1, keepdims=True), 1e-6)


def _require_rgb(values):
    if not np.isfinite(values).all() or values.min() < 0 or values.max() > 1:
        raise ValueError("Supply finite sRGB values from zero to one")


def _frame(face):
    eyes = np.asarray(face["eyes"], dtype=float)
    if eyes.shape != (2, 2) or not np.isfinite(eyes).all():
        raise ValueError("Need both eye centres in the front plane")
    spacing = eyes[1, 0] - eyes[0, 0]
    if spacing <= 0:
        raise ValueError("Provide the eyes from low x to high x")
    return eyes.mean(axis=0), float(spacing)


def _centre(values):
    if not len(values):
        raise ValueError("No matching skin on the front of the face")
    return np.median(values, axis=0)


def _profile(points, colours, face, skin):
    origin, span = _frame(face)
    x, z = origin
    near = (
        (np.abs(points[:, 0] - x) < float(face["half_width"]) + 0.30 * span)
        & (points[:, 2] > z - 3.40 * span)
        & (points[:, 2] < z + 1.5 * span)
    )
    p = (points[near] - [x, 0, z]) / span
    c = colours[near]
    # Match the skin by chromaticity and exposure together. White whiskers and dark rims can be in front of it.
    distance = np.linalg.norm(chroma(c) - chroma(skin), axis=1)
    light = c.sum(axis=1) / skin.sum()
    neutral_distance = np.linalg.norm(chroma(skin) - 1 / 3)
    mask = (distance < min(0.09, 0.6 * neutral_distance)) & (light > 0.57) & (light < 1.53)
    x0, y0, z0 = p.T
    across = x0 * span / float(face["half_width"])
    cheeks = mask & (np.abs(across) > 0.38) & (np.abs(across) < 0.66) & (z0 < -0.28) & (z0 > -0.70)
    if min(np.count_nonzero(cheeks & (x0 < 0)), np.count_nonzero(cheeks & (x0 > 0))) < 5:
        raise ValueError("Need skin points on both cheeks")
    # Back of the head and neck can share the paint. Only use the near surface on each side.
    sides = []
    for sign in (-1, 1):
        side = cheeks & (sign * x0 > 0)
        side &= y0 <= np.percentile(y0[side], 2) + 0.45
        if side.sum() < 3:
            raise ValueError("Both cheeks must be visible from the front")
        sides.append(np.percentile(y0[side], 12))
        cheeks[(sign * x0 > 0) & ~side] = False
    if abs(sides[1] - sides[0]) > 0.80:
        raise ValueError("Check cheek depths and face direction")
    front = float(np.mean(sides))
    p[:, 1] -= front
    mask &= y0 < 0.82
    centre = np.array([x, front * span, z])
    return p, c, mask, centre, span, cheeks


def _nose(p, mask, toy, half_width):
    x, y, z = p.T
    # In a toy the nose can be a bump on a round head. Glasses can be nearer than the bump.
    candidates = (
        mask
        & (np.abs(x) < 0.28 * half_width)
        & (z < -0.065)
        & (z > (-min(1.05, max(0.62, 0.42 * half_width)) if toy else -1.05))
    )
    if candidates.sum() < 12:
        raise ValueError("No visible nose surface between the eyes and mouth")
    tail = np.percentile(y[candidates], 3)
    tip = _centre(p[candidates & (y <= tail + 0.012)])
    # Full width at half the height above the cheek on the same row.
    row = mask & (np.abs(z - tip[2]) < 0.055)
    # Close-set eyes change the ratio of nose width to eye spacing. Locate the
    # cheek strips as fractions of the face instead, requiring both cheeks.
    across = (x - tip[0]) / half_width
    side = row & (np.abs(across) > 0.38) & (np.abs(across) < 0.66)
    if min(np.count_nonzero(side & (across > 0)), np.count_nonzero(side & (across < 0))) < 3:
        return tip, None, None
    depth = float(np.percentile(y[side], 20) - tip[1])
    ridge = row & (np.abs(across) < 0.66) & (y <= tip[1] + 0.5 * depth)
    if np.any(np.abs(across[ridge]) > 0.59):
        return tip, None, None
    if depth <= 0 or ridge.sum() < 3 or np.ptp(x[ridge]) <= 0:
        return tip, None, None
    width = float(np.ptp(x[ridge]))
    return tip, width, depth


def _jaw(p, mask, face, origin, span):
    x, y, z = p.T
    if face.get("toy"):
        # Keep distinct bands below a moustache. A button can match skin but it
        # seldom spans both sides of the lower face.
        # On a round head the cheeks sit well behind the chin. Exclude the
        # neck using the central face just above the jaw as the reference.
        middle = mask & (np.abs(x) > 0.32) & (np.abs(x) < 0.85) & (z > -0.70) & (z < -0.28)
        if middle.sum() < 5:
            return None, None
        limit = min(0.68, np.percentile(y[middle], 12) + 0.56)
        lower = mask & (np.abs(x) < 0.55) & (z < -0.62) & (z > -3.2) & (y < limit)
        indices = np.flatnonzero(lower)
        order = indices[np.argsort(z[indices])]
        bands = np.split(order, np.flatnonzero(np.diff(z[order]) > 0.13) + 1)
        for band in bands:
            if len(band) < 20 or np.ptp(z[band]) < 0.10 or x[band].min() > -0.25 or x[band].max() < 0.25:
                continue
            if z[band].min() <= -3.0:
                return None, None
            chin = float(np.percentile(z[band], 1))
            end = band[z[band] < chin + 0.07]
            # An opaque strip directly below the last skin can be the start of
            # a beard. Its top edge is not a measurement of the chin.
            occluded = (
                (~mask)
                & (np.abs(x) < 0.4)
                & (z < chin - 0.02)
                & (z > chin - 0.14)
                & (y < np.median(y[end]) + 0.08)
            )
            above = band[(z[band] > chin + 0.10) & (z[band] < chin + 0.19)]
            # At a rounded chin the surface has already turned away before
            # the next opaque patch (a coat collar, for example).
            recedes = len(above) > 0 and np.median(y[end]) - np.median(y[above]) > 0.12
            if not recedes and np.count_nonzero(occluded) >= 10 and np.ptp(x[occluded]) > 0.4:
                return None, None
            break
        else:
            return None, None
    else:
        chin = float((face["chin"] - origin[2]) / span)
    if not (-3.0 < chin < -0.35):
        raise ValueError("Check chin and eye positions")
    # This is an exposed lower face width. A covering beard or scarf can hide one or both edges.
    half = float(face["half_width"]) / span
    row = mask & (np.abs(z - 0.72 * chin) < 0.07) & (y < 0.68)
    if np.any(np.abs(x[row]) > half + 0.20):
        return chin, None
    width = None
    if np.count_nonzero(row & (x < -0.2)) >= 5 and np.count_nonzero(row & (x > 0.2)) >= 5:
        edges = np.percentile(x[row], [2, 98])
        if edges[1] - edges[0] <= 2 * float(face["half_width"]) / span:
            width = float(edges[1] - edges[0])
    return chin, width


def measure(face, points, colours, skin, *, mouth_source="landmarks"):
    """Read a fit in its original units. Eye centres, origin and spacing stay in metres.

    Other lengths are multiples of eye spacing. XZ positions are relative to the midpoint
    of the two eyes. Y is relative to the front of the cheeks.
    """
    points, colours, skin = (np.asarray(a, float) for a in (points, colours, skin))
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or not points.size
        or points.shape != colours.shape
        or not np.isfinite(points).all()
    ):
        raise ValueError("Supply a finite position and an RGB colour per point")
    if skin.shape != (3,) or not skin.sum() > 0:
        raise ValueError("Supply a non-black skin sample")
    _require_rgb(skin)
    _require_rgb(colours)
    half = float(face["half_width"])
    if not np.isfinite(half) or half <= 0:
        raise ValueError("Check face width")
    p, c, mask, origin, span, cheeks = _profile(points, colours, face, skin)
    nose, width, depth = _nose(p, mask, face.get("toy"), half / span)
    chin, jaw_width = _jaw(p, mask, face, origin, span)
    eye_size = np.asarray(face["eye_size"], float) / span
    if eye_size.shape != (2,) or not np.isfinite(eye_size).all() or not (eye_size > 0).all():
        raise ValueError("Check eye size")
    mouth = (np.asarray(face["mouth"], float) - origin[[0, 2]]) / span
    mw = float(face["mouth_width"] / span)
    if mouth.shape != (2,) or not np.isfinite(mouth).all() or not 0 < mw < 3:
        raise ValueError("Check mouth dimensions")
    if mouth_source not in ("landmarks", "paint", "covered", "estimate"):
        raise ValueError("Unknown source of the mouth position")
    swatch = _centre(c[cheeks & (p[:, 1] < 0.28)])
    return dict(
        origin=origin.tolist(),
        spacing=span,
        eyes=dict(size=eye_size.tolist(), centres=np.asarray(face["eyes"], float).tolist()),
        nose=dict(tip=nose.tolist(), width=width, projection=depth),
        mouth=dict(centre=mouth.tolist(), width=mw, source=mouth_source),
        jaw=dict(
            chin=chin,
            exposed_width=jaw_width,
            source="covered" if chin is None else "surface" if face.get("toy") else "landmarks",
        ),
        skin=swatch.tolist(),
    )
