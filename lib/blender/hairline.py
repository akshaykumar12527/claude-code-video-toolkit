"""Place the boundary, colour and short guides of a replacement hairline on a fitted scalp."""

from __future__ import annotations

from typing import NamedTuple
import numpy as np
from hair_fit import blend, ease, norm, unit


class Guides(NamedTuple):
    """Points and radii in mesh rest space, in metres. Colours are sRGB fractions per point."""

    points: np.ndarray
    radii: np.ndarray
    colours: np.ndarray


def angles(d):
    x, y, z = np.moveaxis(d, -1, 0)
    return np.arctan2(x, -y), np.arctan2(z, np.hypot(x, y))


def compass(a, b):
    a, b = np.broadcast_arrays(a, b)
    return np.stack((np.sin(a) * np.cos(b), -np.cos(a) * np.cos(b), np.sin(b)), axis=-1)


class Hairline:
    """A common edge for all cuts. Use hair_fit's Head, result and original triangle array."""

    def __init__(self, head, fit, triangles, *, seed=27, colour=None):
        from mathutils.bvhtree import BVHTree

        if type(seed) is not int or seed < 0:
            raise ValueError("Use a nonnegative integer seed")
        tri = np.asarray(triangles)
        if tri.ndim != 2 or tri.shape[1] != 3 or not len(tri) or not np.issubdtype(tri.dtype, np.integer):
            raise ValueError("Use a nonempty array of triangle indices")
        if tri.min() < 0 or tri.max() >= len(fit.vertices):
            raise ValueError("Triangle index outside the fitted mesh")
        self.fit = fit
        self.head = head
        self.s = fit.skull
        self.rng = np.random.default_rng(seed)
        self.colour = np.array(fit.hair if colour is None else colour, dtype=float)
        if self.colour.shape != (3,) or not np.all((0 <= self.colour) & (self.colour <= 1)):
            raise ValueError("Supply three sRGB fractions between zero and one")
        self.w = self.s.unit
        self.metres = head.scale * self.w
        self.center = self.s.centre
        # Intersect rays from inside. A lookup grid keeps sampling independent of mesh density.
        self.n, self.m = 224, 104
        self.low = -0.79
        self.az = np.arange(self.n) * (2 * np.pi / self.n) - np.pi
        el = np.linspace(self.low, np.pi / 2, self.m)
        ring = self.s.points(self.az[:, None], el[None, :]) - self.center
        tree = BVHTree.FromPolygons(fit.vertices.tolist(), tri.tolist(), all_triangles=True)
        distances = []
        hits = []
        origin = tuple(self.center)
        for v in ring.reshape(-1, 3):
            loc, n, idx, d = tree.ray_cast(origin, v)
            if loc is None or d <= 0:
                raise ValueError("Check the scalp is closed")
            distances.append(d)
            hits.append(idx)
        self.radius = np.array(distances).reshape(self.n, self.m) / norm(ring)
        self.own = fit.patch[tri[np.asarray(hits)]].mean(1).reshape(self.n, self.m)
        # Keep roots outside real ears and a raised collar. The front already clears the eyes.
        floor = np.max(np.where(self.own < 0.5, el[None, :], self.low), axis=1)
        if np.max(floor) > 1.03:
            raise ValueError("The scalp is obstructed")
        # A ray below the nape may hit the collar or a shoulder. Continue
        # the last scalp radius across the rim for the fine outer hairs.
        for i in range(self.n):
            first = min(self.m - 1, np.searchsorted(el, floor[i] + 0.028))
            self.radius[i, :first] = self.radius[i, first]
        self.radius = self._filter(self.radius, 2)
        self.ear = np.clip(0.456 + fit.ears[:, 2].mean() / self.w, 0.20, 0.43)
        want = self._outline(self.az)
        ready = np.maximum(want, floor + 0.024)
        self.edge = np.maximum(self._filter(ready, 3), floor + 0.043)

    def _outline(self, a):
        x = [
            0,
            0.17,
            0.36,
            0.54,
            0.67,
            0.78,
            0.93,
            1.05,
            1.20,
            1.29,
            1.46,
            1.62,
            1.8,
            1.96,
            2.1,
            2.34,
            2.65,
            np.pi,
        ]
        z = [
            0.875,
            0.902,
            0.904,
            0.869,
            0.812,
            0.697,
            0.572,
            0.475,
            0.02,
            0.105,
            self.ear * 0.87,
            self.ear,
            self.ear * 0.905,
            0.06,
            -0.177,
            -0.342,
            -0.419,
            -0.45,
        ]
        r = np.abs(a)
        y = np.interp(r, x, z) + 0.021 * np.sin(3 * a) + 0.014 * np.cos(11 * a + 0.5)
        return np.arcsin(np.clip((self.w * y - self.center[2]) / self.s.radii[2], -0.95, 0.95))

    @staticmethod
    def _filter(v, n):
        for _ in range(n):
            v = (np.roll(v, 1, 0) + np.roll(v, -1, 0) + v * 2) / 4
        return v

    def line(self, a):
        """Elevation in radians at a given azimuth in radians, increasing from front to positive X."""
        a = np.asarray(a, dtype=float)
        if not np.isfinite(a).all():
            raise ValueError("Use finite angles")
        a = (a + np.pi) % (2 * np.pi) - np.pi
        u = (a + np.pi) * (self.n / (2 * np.pi))
        i = np.floor(u).astype(int)
        frac = u - i
        v = (1 - frac) * self.edge[i % self.n] + frac * self.edge[(i + 1) % self.n]
        return v + 0.012 * np.sin(33 * a + 0.63) + 0.010 * np.sin(56 * a) + 0.006 * np.cos(73 * a + 0.4)

    def points(self, azimuth, elevation, lift=0.0):
        """Sample the measured scalp. Inputs are radians and metres. Output is rest positions in metres."""
        a, b, lift = np.broadcast_arrays(azimuth, elevation, lift)
        if not np.all(np.isfinite(a) & (b >= self.low) & (b <= np.pi / 2) & np.isfinite(lift)):
            raise ValueError("Use finite inputs and elevations within the measured scalp")
        return self.head.rest(self._at(compass(a, b), lift / self.metres))

    def _at(self, d, lift=0.0):
        a, b = angles(d)
        u = (a + np.pi) * (self.n / (2 * np.pi))
        v = np.clip((b - self.low) * (self.m - 1) / (np.pi / 2 - self.low), 0.0, self.m - 1.0)
        i = np.floor(u).astype(int)
        j = np.minimum(v.astype(int), self.m - 2)

        def row(idx):
            return self.radius[idx % self.n, j] * (1.0 + j - v) + self.radius[idx % self.n, j + 1] * (v - j)

        r = row(i) * (1.0 + i - u) + row(i + 1) * (u - i)
        ray = self.s.expand(unit(d)) - self.center
        return self.center + ray * r[..., None] + unit(ray) * np.asarray(lift)[..., None] * self.w

    def tint(self, *, shade=0.86, amount=1.0, draped=False, temples=False, inset_pale=False):
        """Return a new fit with root colour.

        For a short sweep or buzz cut use inset_pale to keep light root colour
        under the tips. The growing edge and the guides stay fixed.
        """
        if not (0 <= shade <= 1 and 0 <= amount <= 1):
            raise ValueError("Use shade and amount between zero and one")
        fit = self.fit
        a, b = self.s.angles(fit.vertices)
        fade = 0.011 / self.metres
        depth = (b - self.line(a)) * 1.18
        # A pale band can show through the tips above the ear.
        inset = 0.0
        if inset_pale:
            contrast = (self.colour - fit.skin) @ np.array([0.2126, 0.7152, 0.0722])
            inset = fade * ease(contrast / 0.20)
        wet = ease((depth + fade * 0.23 - inset) / fade) * fit.patch * amount
        if draped:
            # Keep the undercolour above the rolled edge. The scalp can extend
            # below the cut at a high collar, particularly on pale hair.
            nape = ease((np.abs(a) - 1.48) / 0.54)
            wet *= 1.0 - nape * ease((0.27 * self.w - fit.vertices[:, 2]) / (0.18 * self.w))
        if temples:
            wet *= ease((1.45 - np.abs(a)) / 0.235)
        colour = self.colour * (shade + 0.04 * np.sin(33 * a)[:, None])
        return fit._replace(
            tint=blend(fit.tint, np.clip(colour, 0, 1), wet), opacity=np.maximum(fit.opacity, wet)
        )

    def roots(self, n):
        """Sample a thinning edge in solid angle. Return azimuth, elevation and distance above the line."""
        _count(n)
        found = []
        taken = 0
        for _ in range(10):
            count = 4 * (n - taken)
            a = self.rng.uniform(-np.pi, np.pi, count)
            el = np.arcsin(self.rng.uniform(-1, 1, count))
            delta = el - self.line(a)
            keep = (
                (delta > -0.018)
                & (el >= self.low)
                & (self.rng.random(count) < 0.095 + 0.905 * ease((delta + 0.018) / 0.06))
            )
            accepted = np.column_stack([a[keep], el[keep], delta[keep]])[: n - taken]
            found.append(accepted)
            taken += len(accepted)
            if taken == n:
                return tuple(np.vstack(found).T)
        raise ValueError("Too little visible scalp for the requested guides")

    def edge_roots(self, n):
        """Stagger roots either side of the line, one in each azimuth interval."""
        _count(n)
        rng = self.rng
        a = (np.arange(n) + rng.random(n)) * (2 * np.pi / n) - np.pi
        return a, np.maximum(self.low, self.line(a) + rng.uniform(-0.021, 0.028, n))


def _count(n):
    if type(n) is not int or n <= 0:
        raise ValueError("Give a positive integer guide count")


def _guides(s, path, radii, colour):
    rgb = np.broadcast_to(colour, path.shape)
    return Guides(s.head.rest(path), radii * s.metres, np.clip(rgb, 0, 1))


def crop(s, n=11600):
    """Four stations for each hair of a buzz cut. Shorter, finer hairs near the boundary."""
    return _guides(s, *_crop(s, n)[:3])


def _crop(s, n):
    """Keep the local frame as well as the guides for a mesh sweep."""
    a, b, dist = s.roots(n)
    scale = s.metres
    d = compass(a, b)
    spread = s.rng
    flow = [-0.50, 0.86, -0.25]
    up = unit(s.s.expand(d) - s.center)
    along = unit(flow - up * np.sum(up * flow, axis=1, keepdims=True) + spread.normal(0, 0.085, d.shape))
    height = spread.uniform(0.003, 0.008, len(a)) / scale
    taper = 0.56 + 0.44 * ease(dist / 0.19)
    u = np.array([0.0, 0.26, 0.66, 1.0])[None, :]
    length = height[:, None] * taper[:, None]
    path = s._at(d)[:, None, :] + s.w * (
        up[:, None, :] * ((u - 0.14) * length)[:, :, None]
        + along[:, None, :] * ((u * 0.42 + u**2 * 0.42) * length)[:, :, None]
    )
    width = spread.uniform(0.0038, 0.0073, (len(a), 1)) * (1.0 - 0.945 * u**1.75)
    # Fade over a wider angle at the temples and nape than at the forehead.
    extent = 0.12 + 0.16 * ease((np.abs(a) - 0.49) / 0.72)
    width *= (0.22 + 0.78 * ease((dist + 0.018) / extent))[:, None]
    colour = s.colour * spread.uniform(0.75, 1.25, (len(a), 1, 1, 1)) * (0.84 + 0.23 * u)[:, :, None, None]
    return path, width, colour[:, :, 0], along[:, None, :]


def wisps(s, n=540, *, temples=False, fine=False):
    """Eight stations on each short edge hair. A scarf limits them to the exposed temples."""
    return _guides(s, *_wisps(s, n, temples, fine)[:3])


def _wisps(s, n, temples, fine):
    a, b = s.edge_roots(n)
    if temples:
        keep = np.abs(a) < 1.31
        a, b = a[keep], b[keep]
    root = compass(a, b)
    count = len(a)
    target = [-0.23, 0.48, 0.92]
    along = unit(
        target - root * np.sum(root * target, axis=1, keepdims=True) + s.rng.normal(0, 0.055, root.shape)
    )
    u = np.linspace(0, 1, 8)[None, :]
    length = s.rng.uniform(0.11, 0.226, (count, 1))
    if fine:
        length *= 1.08
    ray = unit(root[:, None, :] + along[:, None, :] * (length * u)[:, :, None])
    path = s._at(ray, -0.010 + 0.018 * ease(u / 0.46) + 0.013 * np.sin(np.pi * u))
    t = s.rng.uniform(0.0018, 0.0048, (count, 1)) * (1.07 - 0.98 * u)
    variation = s.rng.uniform(0.85, 1.12, (count, 1, 1))
    colour = np.clip(s.colour * variation + np.array([0.037, 0.018, 0.009]) * (1 - s.colour), 0.015, 0.995)
    return path, t, colour * 1.12, unit(s.s.expand(root) - s.center)[:, None, :]
