"""A scalp for a fitted character with the hair and skin in one continuous triangle mesh."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np


def norm(v):
    return np.linalg.norm(v, axis=-1)


def unit(v):
    return v / np.maximum(norm(v)[..., None], 1e-10)


def blend(a, b, t):
    return a + (b - a) * t[..., None]


def ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class Head:
    """Sizes in eye separations. Positive Y goes from the eyes to the ears."""

    def __init__(self, marks):
        eyes = np.array(marks["eyes"])
        if eyes.shape != (2, 3) or not np.isfinite(eyes).all() or eyes[1, 0] <= eyes[0, 0]:
            raise ValueError("Use two ordered eye centres on a front-facing head")
        self.origin = eyes.mean(0)
        x, y, _ = eyes[1] - eyes[0]
        self.scale = np.hypot(x, y)
        self.axes = np.array([[x, y, 0], [-y, x, 0], [0, 0, self.scale]]) / self.scale
        self.brows = self.local(marks["brows"])
        self.mouth = self.local(marks["mouth"])
        self.brow_size = np.array(marks["brow_size"]) / self.scale
        self.mouth_width = marks["mouth_width"] / self.scale
        self.width = marks["half_width"] / self.scale
        self.chin = (marks["chin"] - self.origin[2]) / self.scale
        if self.brows.shape != (2, 3) or self.mouth.shape != (3,) or self.brow_size.shape != (2,):
            raise ValueError("Check the fitted brow and mouth landmarks")
        if not np.isfinite(
            np.r_[self.brows.ravel(), self.mouth, self.brow_size, self.mouth_width, self.width, self.chin]
        ).all():
            raise ValueError("Landmarks must be finite")
        if self.width <= 0 or np.min(self.brow_size) <= 0 or self.mouth_width <= 0 or self.chin >= 0:
            raise ValueError("Check the fitted face dimensions")

    def local(self, points):
        return (np.asarray(points) - self.origin) @ self.axes.T / self.scale

    def rest(self, points):
        return np.asarray(points) @ self.axes * self.scale + self.origin


def adjacent(tri, keep, n):
    t = tri[keep[tri].sum(1) >= 2]
    near = [[] for _ in range(n)]
    for a, b, c in t.tolist():
        if keep[a]:
            near[a].extend([b, c])
        if keep[b]:
            near[b].extend([a, c])
        if keep[c]:
            near[c].extend([a, b])
    return near


def connected(tri, keep):
    n = len(keep)
    near = adjacent(tri, keep, n)
    unseen = keep.copy()
    big = []
    for i in np.flatnonzero(keep):
        if not unseen[i]:
            continue
        unseen[i] = False
        stack = [i]
        for j in stack:
            for k in near[j]:
                if unseen[k]:
                    stack.append(k)
                    unseen[k] = False
        if len(stack) > len(big):
            big = stack
    mask = np.zeros(n, dtype=bool)
    mask[big] = True
    return mask


def neighbours(tri, mask):
    return np.bincount(tri[mask[tri].any(1)].ravel(), minlength=len(mask)) > 0


def region(p, c, w, tri):
    x, y, z = p.T
    scalp = (z > 1.16) & (z < 2.1) & (w > 0.90)
    fore = (np.abs(x) < 0.31) & (z > 0.18) & (z < 0.51) & (y < 0.2)
    if min(scalp.sum(), fore.sum()) < 4:
        raise ValueError("Cannot sample the crown and forehead")
    hair = np.median(c[scalp], 0)
    skin = np.median(c[fore], 0)
    if norm(hair - skin) < 0.32:
        raise ValueError("Too little contrast between scalp hair and skin")
    d = norm(c - hair)
    ds = norm(c - skin)
    ear_mask = (y > 0.6) & (y < 2.4) & (z > -0.67) & (z < 0.32) & (ds < 0.22) & (w > 0.85)
    ears = []
    for side in (-1, 1):
        cand = ear_mask & (side * x > 0.69)
        if cand.sum() < 5:
            raise ValueError("Expected exposed ears on both sides")
        top = cand & (x * side >= np.percentile(x[cand] * side, 85))
        ears.append(np.mean(p[top], 0))
    ears = np.array(ears)
    broad = (z > -0.75) | ((y > 1.15) & (z > -3.8))
    # A saturated jacket can be closer to dark hair than to skin. At
    # the painted rim colours should lie near a mixture of the two.
    delta = hair - skin
    share = np.clip((c - skin) @ delta / (delta @ delta), 0.0, 1.0)
    plausible = norm(c - skin - share[:, None] * delta) < 0.24
    strong = (d < 0.57 * ds) & (w > 0.45) & broad & plausible
    blob = connected(tri, strong)
    # Include the blended edge of the paint. Keep brows and sideburns separate.
    for _ in range(4):
        blob |= neighbours(tri, blob) & (d < 1.38 * ds) & (w > 0.45) & broad & plausible
    # Close isolated islands in the hair.
    mask = ~connected(tri, ~blob)
    if not mask[scalp].mean() > 0.55 or mask[fore].mean() > 0.45 or mask[z < -4].any():
        raise ValueError("Could not isolate one crown patch above the face")
    return mask, skin, hair, ears


class Skull:
    """An ellipsoid in the head frame, with independent forehead and occipital radii."""

    def __init__(self, head, ears, bridge):
        width = 0.50 * head.width * 1.075 + 0.5 * np.ptp(ears[:, 0]) * 0.39
        self.unit = width
        ey = ears[:, 1].mean()
        self.centre = np.array([0.0, ey * 0.858, 0.175 * width])
        self.radii = np.array([width, 1.158 * width, 1.255 * width])
        self.front = self.centre[1] - bridge + width * 0.034

    def scaled(self, p):
        d = (p - self.centre) / self.radii
        d[..., 1] *= np.where(d[..., 1] < 0, self.radii[1] / self.front, 1.0)
        return d

    def expand(self, d):
        p = d * self.radii
        p[..., 1] *= np.where(p[..., 1] < 0, self.front / self.radii[1], 1.0)
        return p + self.centre

    def points(self, angle, el, height=0.0):
        a, b = np.broadcast_arrays(angle, el)
        d = np.stack([np.sin(a) * np.cos(b), -np.cos(a) * np.cos(b), np.sin(b)], axis=-1)
        return self.expand(d * (1.0 + np.asarray(height)[..., None]))

    def angles(self, p):
        x, y, z = np.moveaxis(self.scaled(p), -1, 0)
        return np.arctan2(x, -y), np.arctan2(z, np.hypot(x, y))


class Smooth:
    def __init__(self, tri, mask):
        self.idx = np.flatnonzero(mask)
        t = tri[mask[tri].any(1)]
        row = t.ravel()
        i = mask[row]
        self.dst = np.searchsorted(self.idx, row[i])
        self.src = np.roll(t, -1, 1).ravel()[i]
        self.count = np.bincount(self.dst, minlength=len(self.idx))
        if np.any(self.count == 0):
            raise ValueError("Isolated vertex in the scalp patch")

    def avg(self, v):
        def calc(a):
            return np.bincount(self.dst, weights=a[self.src], minlength=len(self.idx)) / self.count

        if v.ndim == 1:
            return calc(v)
        return np.column_stack([calc(a) for a in v.T])


def harmonic_patch(average, points):
    """Solve the graph Laplacian with a fixed rim. A hanging tail can need thousands of averaging steps."""
    idx = average.idx
    degree = average.count
    into = np.full(len(points), -1, dtype=int)
    into[idx] = np.arange(len(idx))
    linked = into[average.src] >= 0
    row = average.dst[linked]
    col = into[average.src[linked]]

    def stiffness(v):
        return degree[:, None] * v - np.column_stack(
            [np.bincount(row, weights=x[col], minlength=len(idx)) for x in v.T]
        )

    x = points[idx]
    residual = (average.avg(points) - x) * degree[:, None]
    direction = residual / degree[:, None]
    rho = np.sum(direction * residual)
    for i in range(1600):
        if rho < 1e-22:
            break
        change = stiffness(direction)
        den = np.sum(direction * change)
        if not den > 0:
            raise ValueError("Check the winding and boundary of the hair patch")
        step = rho / den
        x += step * direction
        residual -= step * change
        preconditioned = residual / degree[:, None]
        new = np.sum(preconditioned * residual)
        direction = preconditioned + (new / rho) * direction
        rho = new
    else:
        raise ValueError("Scalp did not converge. Check the hair patch has a closed rim.")
    points[idx] = x


def _inputs(points, colours, neck, triangles):
    p = np.asarray(points, dtype=float)
    c = np.asarray(colours, dtype=float)
    w = np.asarray(neck, dtype=float)
    tri = np.asarray(triangles)
    if p.ndim != 2 or p.shape[1] != 3 or not len(p) or c.shape != p.shape or w.shape != (len(p),):
        raise ValueError("Expected points and colours (N, 3) and neck weights (N,)")
    if not np.all(np.isfinite(p)) or not np.all((0 <= c) & (c <= 1)) or not np.all((0 <= w) & (w <= 1)):
        raise ValueError("Use finite coordinates, sRGB colours and neck weights in the range 0 to 1")
    if tri.ndim != 2 or tri.shape[1] != 3 or not len(tri) or not np.issubdtype(tri.dtype, np.integer):
        raise ValueError("Expected a non-empty array of triangle indices")
    if tri.min() < 0 or tri.max() >= len(p):
        raise ValueError("Triangle index out of bounds")
    tri = tri.astype(np.int64, copy=False)
    a = tri.ravel()
    b = np.roll(tri, -1, 1).ravel()
    edges = np.sort(a * len(p) + b)
    if (
        np.any(a == b)
        or np.any(edges[1:] == edges[:-1])
        or not np.array_equal(edges, np.sort(b * len(p) + a))
    ):
        raise ValueError("Expected a closed mesh with consistent winding and one face per directed edge")
    if not connected(tri, np.ones(len(p), dtype=bool)).all():
        raise ValueError("The skin and hair must belong to one connected mesh")
    return p, c, w, tri


def _coat(p, c, skin, hair, mask, skull):
    """Estimate a distinct collar colour behind the ears. A high collar can touch the hair."""
    x, y, z = p.T
    back = (y > skull.centre[1]) & (z < 0.0) & ~mask
    sample = back & (z > -1.55) & (np.abs(x) < skull.unit * 1.1) & (y > skull.centre[1] * 1.45)
    sample &= (norm(c - skin) > 0.26) & (norm(c - hair) > 0.23)
    if sample.sum() < 16:
        return np.zeros(len(p), dtype=bool), skin
    colour = np.median(c[sample], axis=0)
    distance = norm(c - colour)
    cloth = back & (distance < 0.28) & (distance < norm(c - skin))
    return cloth, colour


def _nape_tint(skin, cloth, colour, tri, paint):
    """Smooth the border before painting both sides of a shared triangle."""
    tint = np.broadcast_to(skin, (len(paint), 3)).copy()
    if np.any(cloth & (paint > 0)):
        matte = cloth.astype(float)
        patch = Smooth(tri, paint > 0)
        for _ in range(6):
            matte[patch.idx] = patch.avg(matte)
        tint = blend(tint, colour, ease((matte - 0.29) / 0.42))
    return tint


class Fit(NamedTuple):
    skull: Skull
    vertices: np.ndarray
    patch: np.ndarray
    opacity: np.ndarray
    skin: np.ndarray
    hair: np.ndarray
    ears: np.ndarray
    tint: np.ndarray


def reshape(head, p, c, w, tri):
    """Return a replacement scalp in eye units, without mutating the source.

    Pass Head(fitted_marks), head.local(vertices), per-vertex sRGB colour,
    neck weights and oriented triangle indices for the whole body. Inspect
    the fitted patch before applying. This also takes off the original brows.
    """
    p, c, w, tri = _inputs(p, c, w, tri)
    mask, skin, hair, ears = region(p, c, w, tri)
    x, y, z = p.T
    brow_zone = (np.abs(x) < 0.23) & (z > 0.22) & (z < 0.48) & (y < 0.2) & ~mask
    if not brow_zone.any():
        raise ValueError("The bridge of the nose is hidden")
    skull = Skull(head, ears, np.median(y[brow_zone]))
    # A fringe can hide half a brow. Rebuild the forehead to just above
    # the lids, including raised brows. Keep the ear rims and collar.
    lateral = ease((y / skull.centre[1] - 0.28) / 0.56)
    bottom = 0.227 + 0.105 * lateral
    fore = (z > bottom) & (y < skull.centre[1] * 0.83) & (np.abs(x) < skull.unit * 1.11) & (w > 0.96)
    mask |= fore
    edge = neighbours(tri, mask) & ~mask
    outer = neighbours(tri, edge) & ~mask
    # Give the first row beyond the old hair enough freedom to rotate
    # sliver triangles. Protect the lids rather than a rectangular patch.
    eyes = np.hypot((np.abs(x) - 0.5) / 0.274, z / 0.208)
    eyes = np.where(y < skull.centre[1] * 0.70, eyes, 3.0)
    side = ease((eyes - 1.08) / 0.59)
    back = (y > skull.centre[1]) & (z < 0.0)
    cloth, colour = _coat(p, c, skin, hair, mask, skull)
    soft = np.zeros(len(p))
    soft[outer] = 0.48
    soft[edge] = 0.965
    # Smooth a wider strip through the temples, where the old sideburn
    # leaves a dent. Do not spread this adjustment to the ears.
    temple = (y < skull.centre[1] * 0.83) & (z > -0.39) & (np.abs(x) > 0.67) & (w > 0.98)
    rings = outer | mask
    for fraction in (0.86, 0.66, 0.42, 0.18):
        rings = neighbours(tri, rings)
        zone = rings & temple
        soft[zone] = np.maximum(soft[zone], fraction)
    soft[cloth] *= 0.6
    soft *= side
    soft[mask] = 1.0
    # Flatten the scalp pole to a disc and relax the vertices within the hairline.
    a, b = skull.angles(p)
    disk = np.stack([np.sin(a), -np.cos(a)], 1) * (np.pi / 2 - b)[:, None]
    avg = Smooth(tri, mask)
    harmonic_patch(avg, disk)
    ang = np.arctan2(disk[:, 0], -disk[:, 1])
    target = skull.points(ang, np.pi / 2 - norm(disk))
    v = p.copy()
    v[mask] = target[mask]
    # Extend surface curvature over the join.
    relax = Smooth(tri, soft > 0)
    idx = relax.idx
    for i in range(58):
        mean = relax.avg(v)
        d = skull.scaled(mean)
        smooth = skull.expand(unit(d))
        weight = 0.072 * ease((mean[:, 2] + 1.0) / 0.9)
        v[idx] = blend(p[idx], blend(mean, smooth, weight), soft[idx])
    bleach = np.zeros(len(p))
    bleach[outer] = 0.78
    bleach[back & rings] = 1.0
    bleach[temple] = np.maximum(bleach[temple], soft[temple])
    bleach[edge] = 1.0
    bleach *= ease((eyes - 1.08) / 0.33)
    bleach[mask] = 1.0
    bleach[cloth & outer] = 1.0
    tint = _nape_tint(skin, cloth, colour, tri, bleach)
    return Fit(skull, v, mask, bleach, skin, hair, ears, tint)
