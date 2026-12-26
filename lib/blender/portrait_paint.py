"""Repaint a fitted character in its existing UV map. Inputs and outputs are unlit sRGB."""

from __future__ import annotations

import numpy as np


def _ramp(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _distance_to_segment(points, a, b):
    v = b - a
    t = np.clip(((points - a) * v).sum(1) / max(1e-10, float(v @ v)), 0, 1)
    return np.linalg.norm(points - a - t[:, None] * v, axis=1)


def _surface(shape, uv, vertices, facets):
    """Sample triangle positions at texel centres, with UV origin at bottom left.

    Store only covered texels. A pixel from an overlapping island has no unique position.
    """
    height, width = shape
    corners = (uv * [width, -height] + [0, height]) - 0.5
    out = np.full((height * width, 3), np.nan, np.float32)
    ambiguous = np.zeros(height * width, bool)
    # Limit temporary arrays by candidate texel count. Splitting only by face
    # count still allocates a whole atlas for a single large triangle.
    tri = corners[facets]
    lo = np.maximum(0, np.ceil(tri.min(1)).astype(int))
    hi = np.minimum([width - 1, height - 1], np.floor(tri.max(1)).astype(int))
    size = (hi - lo + 1).clip(min=0)
    counts = size[:, 0] * size[:, 1]
    ends = np.cumsum(counts)
    starts = ends - counts
    a, b, c = tri.transpose(1, 0, 2)
    vx, vy = (b - a).T
    wx, wy = (c - a).T
    det = vx * wy - vy * wx
    origin, point_b, point_c = vertices[facets].transpose(1, 0, 2)
    ab, ac = point_b - origin, point_c - origin
    chunk = 256_000
    for start in range(0, ends[-1], chunk):
        slots = np.arange(start, min(start + chunk, ends[-1]))
        idx = np.searchsorted(ends, slots, side="right")
        offsets = slots - starts[idx]
        px = lo[idx, 0] + offsets % size[idx, 0]
        py = lo[idx, 1] + offsets // size[idx, 0]
        dx = px - a[idx, 0]
        dy = py - a[idx, 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            u = (dx * wy[idx] - dy * wx[idx]) / det[idx]
            v = (dy * vx[idx] - dx * vy[idx]) / det[idx]
            inside = (u >= 0) & (v >= 0) & ((u + v) <= 1)
        ix = idx[inside]
        ij = py[inside] * width + px[inside]
        points = origin[ix] + u[inside, None] * ab[ix] + v[inside, None] * ac[ix]
        # Test against the stored triangle and others in the same chunk.
        old = out[ij]
        out[ij] = points
        conflict = (np.linalg.norm(old - points, axis=1) > 1.0e-5) | (
            np.linalg.norm(out[ij] - points, axis=1) > 1.0e-5
        )
        ambiguous[ij[conflict]] = True
    if ambiguous.sum() > max(8, 0.001 * np.count_nonzero(np.isfinite(out[:, 0]))):
        raise ValueError("Overlapping UV islands need separate paint")
    out[ambiguous] = np.nan
    return out.reshape(height, width, 3), ambiguous.reshape(height, width)


def _relief(q, profile, toy):
    """Short shaded folds in the plane of the face. The UV projection wraps them around its surface."""
    x, y, z = q.T
    x = np.abs(x)
    w, h = np.asarray(profile["eyes"]["size"]) / 2
    nose = profile["nose"]
    mouth = profile["mouth"]

    def fold(offset, size):
        return np.exp(-((offset / size) ** 2)) - 0.43 * np.exp(
            -(((offset + 1.6 * size) / (1.25 * size)) ** 2)
        )

    # A tapered fold follows the outer half of each lower lid.
    dx = (x - 0.50) / max(w, 0.10)
    under = fold(z + h + 0.095 - 0.067 * dx**2, 0.018) * np.exp(-(((dx - 0.14) / 1.2) ** 4))
    under *= _ramp(0.20, 0.39, x)  # Let the crease fade out before the bridge of the nose.
    corner = x - 0.50 - w
    crows = np.zeros_like(x)
    for slope in (0.15, -0.34):
        crows += fold(z + 0.055 - corner * slope, 0.012) * np.exp(-(((corner - 0.13) / 0.13) ** 4))
    # The crease turns from the side of the nose towards the corner of the mouth.
    top = nose["tip"][2] - 0.035
    t = (top - z) / max(0.29, top - mouth["centre"][1] + 0.20)
    start = (nose["width"] or 0.46) / 2 + 0.05
    end = mouth["width"] / 2 + 0.105
    curve = start - 0.025 + (end - start + 0.025) * _ramp(-0.05, 0.86, t) + 0.052 * np.sin(3.2 * t)
    smile = fold(curve - x, 0.029) * np.exp(-(((t - 0.52) / 0.48) ** 4))
    # Taper the ends at the cheek. A line running all the way down a round toy
    # cheek reads as a cut in the paint.
    smile *= _ramp(-0.02, 0.16, t) * (1 - _ramp(0.64 if toy else 0.78, 0.95 if toy else 1.10, t))
    if mouth["source"] in ("covered", "estimate"):
        smile *= 0
    brow = fold(z - 0.73 - 0.085 * x**2, 0.016) * np.exp(-((x / 0.58) ** 4))
    return (0.65 * under + 0.48 * crows + 0.70 * smile + 0.40 * brow) * (1 - _ramp(0.15, 0.55, y))


def _arm_mask(xyz, fit):
    """Follow both arms in the rest pose, including the upper arm when fitted."""
    covered = np.zeros(len(xyz))
    for key, sign in (("joints", 1), ("joints_right", -1)):
        # joints_right can override just one joint. Mirror the others as the fitter does.
        j = {**fit.get("joints", {}), **fit.get(key, {})}
        if not all(name in j for name in ("el", "wr", "tip")):
            continue
        names = (["sh"] if "sh" in j else []) + ["el", "wr", "tip"]
        path = np.array([j[name] for name in names], float)
        path[:, 0] = fit.get("centre_x", 0) + sign * np.abs(path[:, 0])
        elbow, wrist, tip = path[-3:]
        radius = max(0.38 * np.linalg.norm(elbow - wrist), 0.65 * np.linalg.norm(tip - wrist))
        if radius == 0:
            continue
        for start, end in zip(path, path[1:]):
            distance = _distance_to_segment(xyz, start, end)
            # A hard edge at the elbow shows through short sleeves.
            covered = np.maximum(covered, 1 - _ramp(0.82 * radius, 1.28 * radius, distance))
    return covered


def _shade(rgb, xyz, fit, profile, source, wanted, age, weathered, toy):
    ref = np.array(profile["origin"])
    unit = profile["spacing"]
    q = (xyz - ref) / unit
    x, y, z = q.T
    chin = profile["jaw"]["chin"]
    if chin is None:
        chin = (fit["face"]["chin"] - ref[2]) / unit
    width = max(2.3, fit["face"]["half_width"] / unit + 0.4)
    head = (1 - _ramp(width, width + 0.50, np.abs(x))) * (1 - _ramp(3.1, 3.6, z))
    # Narrow the mask continuously from the jaw to the neck. A hard
    # boundary on either side of the collar leaves a stripe on bare skin.
    shoulder = (fit.get("clothes", {}).get("below", ref[2] + (chin - 0.90) * unit) - ref[2]) / unit
    bottom = min(chin - 0.90, shoulder - 0.42)
    collar = _ramp(bottom - 0.70, bottom, z) * (1 - _ramp(0.95, 1.70, np.abs(x)))
    blend = _ramp(chin - 0.90, chin, z)
    skin_area = np.maximum(head * blend + collar * (1 - blend), _arm_mask(xyz, fit))
    match = np.linalg.norm(
        rgb / np.maximum(rgb.sum(1, keepdims=True), 0.001) - source / source.sum(), axis=1
    )
    level = rgb.sum(1) / source.sum()
    # A broad falloff across a mixed hairline matters when darkening. On a
    # lighter shift it turns warm hair as well. Limit that case to close matches.
    darker = _ramp(0.03, 0.24, 1.0 - wanted.sum() / source.sum())
    alpha = (
        (1 - _ramp(0.022 + 0.033 * darker, 0.057 + 0.065 * darker, match))
        * _ramp(0.41, 0.78, level)
        * (1 - _ramp(1.38, 1.9, level))
        * skin_area
    )
    # A tan sleeve can fall inside the broad match for darkening a face.
    # Where the sampled costume fits better than skin, leave it in place.
    # Do this below the jaw, so clothing samples cannot erase facial detail.
    for swatch in fit.get("clothes", {}).get("colours", []):
        cloth = np.asarray(swatch, float)
        if cloth.sum() <= 0:
            continue
        colour = np.linalg.norm(
            rgb / np.maximum(rgb.sum(1, keepdims=True), 0.001) - cloth / cloth.sum(), axis=1
        )
        prefer_cloth = _ramp(0, 0.025, match - colour) * (1 - _ramp(chin, chin + 0.40, z))
        alpha *= 1 - prefer_cloth
    # White rims and eyes can sit near a pale swatch in chromaticity.
    neutral = np.linalg.norm(source / source.sum() - 1 / 3)
    alpha *= 1 - _ramp(0.68 * neutral, 0.96 * neutral, match)
    # Preserve the individual mottling and value differences. Avoid changing eyes and teeth.
    shifted = rgb + (wanted - source) * level[:, None]
    # Adult smile lines strengthen gradually. A weathered face also carries
    # a warmer, irregular surface. Young characters keep their original paint.
    strength = float(_ramp(30, 78, age)) ** 0.54 if age else 0
    strength = min(1.0, strength + (0.66 if weathered else 0))
    if toy:
        strength *= 0.79
    marks = np.zeros(len(xyz))
    region = (alpha > 0.01) & (y < 0.56) & (z < 1.10) & (z > chin) & (np.abs(x) < 1.36)
    if region.any():
        local = q[region]
        marks[region] = strength * _relief(local, profile, toy)
        u, v, t = local.T
        cheek = np.exp(-(((abs(u) - 0.65) / 0.36) ** 2 + ((t + 0.38) / 0.29) ** 2))
        cheek *= 1 - _ramp(0.13, 0.49, v)
        if weathered:
            # Work in the model's coordinates so marks meet over texture seams.
            # Vary round freckles within small cells. A threshold on a sine
            # pattern drew scratches across the nose.
            a, b = u / 0.093, t / 0.093
            cell_x, cell_y = np.floor(a), np.floor(b)
            seed = 65.31 * cell_x + 25.62 * cell_y
            ox = 0.50 + 0.24 * np.sin(seed)
            oy = 0.50 + 0.24 * np.cos(1.71 * seed)
            dist = np.hypot(a - cell_x - ox, b - cell_y - oy)
            spots = (1 - _ramp(0.02, 0.23, dist)) * (0.50 + 0.49 * np.cos(3.21 * seed))
            tint = np.exp(-((u / 0.85) ** 2 + ((t + 0.34) / 0.36) ** 2))
            tint *= 1 - _ramp(0.15, 0.55, v)
            shifted[region] += (0.98 * cheek + 0.23 * tint)[:, None] * [0.068, -0.095, -0.07]
            shifted[region] *= 1 - 0.22 * spots[:, None] * (0.95 * tint + 0.65 * cheek)[:, None]
        elif toy:
            shifted[region] += strength * cheek[:, None] * [0.10, -0.068, -0.029]
    shifted *= 1 - 0.36 * marks[:, None]
    return np.clip(rgb + alpha[:, None] * (shifted - rgb), 0, 1), alpha, marks


def paint(
    image, uv, vertices, facets, fit, profile, source, target, *, age=None, weathered=False, toy=False
):
    """Return an 8 bit RGB copy and coverage counts. The input arrays are unchanged.

    Pass a single unlit sRGB texture, one UV pair per vertex (origin bottom left),
    vertex positions in the original fit frame in metres, and triangle indices.
    Split vertices at UV seams. Use a profile from face_profile.measure and
    finish_settings from face_brief to set the source and target swatches.
    """
    rgb, uv, vertices, facets, source, target = map(
        np.asarray, (image, uv, vertices, facets, source, target)
    )
    # Cast before subtraction, including when a swatch is an unsigned integer array.
    source, target = np.asarray(source, float), np.asarray(target, float)
    vertices = np.asarray(vertices, float)
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8 or not rgb.size:
        raise ValueError("Need an 8 bit RGB texture")
    if (
        vertices.ndim != 2
        or vertices.shape[1] != 3
        or not len(vertices)
        or not np.isfinite(vertices).all()
        or uv.shape != (len(vertices), 2)
        or not np.isfinite(uv).all()
        or uv.min() < -0.0001
        or uv.max() > 1.0001
    ):
        raise ValueError("Use finite vertices and UV coordinates within one tile")
    if (
        facets.ndim != 2
        or facets.shape[1] != 3
        or facets.dtype.kind not in "iu"
        or not len(facets)
        or facets.min() < 0
        or facets.max() >= len(vertices)
    ):
        raise ValueError("Need triangles that index the UV points")
    for shade in (source, target):
        if (
            shade.shape != (3,)
            or not np.isfinite(shade).all()
            or shade.min() < 0
            or shade.max() > 1
            or not shade.sum() > 0
        ):
            raise ValueError("Need positive RGB samples in 0 to 1")
    if np.linalg.norm(source / source.sum() - 1 / 3) < 1.0e-4:
        raise ValueError("A neutral sample cannot distinguish skin from the whites of the eyes")
    if age is not None and not 0 <= age <= 120:
        raise ValueError("Check age")
    if not np.isfinite(profile["spacing"]) or profile["spacing"] <= 0:
        raise ValueError("Check eye spacing")
    if np.asarray(profile["origin"]).shape != (3,) or not np.isfinite(profile["origin"]).all():
        raise ValueError("Check face origin")
    world, blocked = _surface(rgb.shape[:2], uv, vertices, facets)
    covered = np.isfinite(world[:, :, 0])
    out = rgb.copy()
    hits = lines = 0
    for top in range(0, len(out), 128):
        sl = slice(top, top + 128)
        here = covered[sl]
        if not here.any():
            continue
        values, alpha, marks = _shade(
            rgb[sl][here].astype(np.float32) / 255,
            world[sl][here],
            fit,
            profile,
            source,
            target,
            age,
            weathered,
            toy,
        )
        out[sl][here] = np.rint(values * 255).astype(np.uint8)
        hits += int((alpha > 0.5).sum())
        lines += int((np.abs(marks) * alpha > 0.014).sum())
    if not hits:
        raise ValueError("No matching skin in the mapped area")
    # Bleed only the colour change into gaps between islands for bilinear sampling.
    delta = out.astype(np.int16) - rgb
    for _ in range(3):
        before = covered.copy()
        for axis in (0, 1):
            for direction in (-1, 1):
                take = np.roll(before, direction, axis) & ~covered
                if axis == 0:
                    take[0 if direction > 0 else -1, :] = False
                else:
                    take[:, 0 if direction > 0 else -1] = False
                delta[take] = np.roll(delta, direction, axis)[take]
                covered |= take
    delta[blocked] = 0
    out = np.clip(delta + rgb, 0, 255).astype(np.uint8)
    return out, dict(skin_texels=hits, age_texels=lines)
