"""Build a part, ringlets or coils on the same measured hairline as the short guides."""

from __future__ import annotations

import numpy as np

from hair_fit import Fit, ease, unit
from hair_mesh import axis_frame, sweep
from hairline import Hairline, _crop, _wisps, angles, compass


class Scalp(Hairline):
    def __init__(self, g, seed, fine):
        fit = Fit(g.skull, g.v, g.mask, g.paint, g.skin, g.hair, g.ears, g.tint)
        super().__init__(g.frame, fit, g.tri, seed=seed)
        self.g = g
        self.fine = fine

    def stain(self, **options):
        painted = self.tint(**options)
        self.g.paint, self.g.tint = painted.opacity, painted.tint

    def at(self, direction, lift=0.0):
        return self._at(direction, lift)


def crop(s):
    path, width, colour, up = _crop(s, 11600)
    return sweep(s.g, "Short fibres", path, up, width, width, colour[:, :, None, :], sides=4, rough=0.64)


def edges(s, temples=False):
    """Stagger fine hairs on both sides of the tinted edge."""
    path, width, colour, up = _wisps(s, 540, temples, s.fine)
    return sweep(s.g, "Hairline", path, up, width, width, colour[:, :, None, :], sides=5, rough=0.63)


def colour_locks(s, n):
    t = s.rng.uniform(0.85, 1.12, (n, 1, 1, 1))
    return np.clip(s.colour * t + np.array([0.037, 0.018, 0.009]) * (1 - s.colour), 0.015, 0.995)


def bundle(s, name, path, up, width, thick, detail=4, rough=0.52):
    """Make solid locks with optional finer strands along the outside of each lock."""
    g = s.g
    n, m = path.shape[:2]
    u = np.linspace(0, 1, m)[None, :]
    colour = colour_locks(s, n) * (0.85 + 0.16 * ease(u / 0.28))[:, :, None, None]
    obj = sweep(g, name, path, up, width, thick, colour, sides=14, rough=rough, groove=0.063)
    count = detail * (7 if s.fine else 1)
    if count:
        a, b = axis_frame(path, up)
        theta = (np.arange(count)[None, :] + s.rng.uniform(0.05, 0.95, (n, count))) * np.pi / count
        angle = theta[:, :, None] + 0.045 * np.sin(7 * u + s.rng.uniform(0, 2 * np.pi, (n, count, 1)))
        drift = s.rng.uniform(-0.002, 0.007, (n, count, 1)) + 0.0025 * np.sin(11 * u + angle * 5)
        offset = (width[:, None, :] + drift) * np.cos(angle)
        depth = thick[:, None, :] * np.sin(angle) * (1.0 + 0.063 * np.cos(6 * angle + 0.68)) + drift
        strand = path[:, None, :, :] + s.w * (
            a[:, None, :, :] * offset[:, :, :, None] + b[:, None, :, :] * depth[:, :, :, None]
        )
        shade = s.rng.uniform(0.90, 1.25, (n, count, 1, 1, 1))
        shade *= s.rng.choice([0.95, 1.0, 1.16], size=shade.shape, p=[0.35, 0.55, 0.10])
        tint = (colour[:, None, :, :, :] * shade).reshape(-1, m, 1, 3)
        r = s.rng.uniform(0.0015, 0.0039, (n * count, 1)) * (0.2 + 0.8 * np.sin(np.pi * u) ** 0.38)
        sweep(
            g,
            name + " strands",
            strand.reshape(-1, m, 3),
            np.repeat(b, count, axis=0),
            r,
            r,
            tint,
            sides=4,
            rough=0.49,
        )
    return obj


def slerp(a, b, t):
    theta = np.arccos(np.clip(np.sum(a * b, axis=-1), -0.99999, 0.99999))
    return unit(a * np.sin((1 - t) * theta)[..., None] + b * np.sin(t * theta)[..., None])


def curls(s, tight=False, collar=None):
    """Short ringlets or a rounded mass of close coils, with smaller curls at the rim."""
    rng = s.rng
    n = 2160 if tight else 382
    i = np.arange(n)
    a = (
        np.mod(i * (np.pi * (3.0 - np.sqrt(5))) + rng.uniform(-1, 1, n) * 0.9 / np.sqrt(n), 2 * np.pi)
        - np.pi
    )
    b = np.arcsin(1 - 2 * (i + rng.random(n)) / n)
    margin = b - s.line(a)
    inside = margin > 0.011
    a, b, margin = a[inside], b[inside], margin[inside]
    d = compass(a, b)
    count = len(d)
    u = np.linspace(0, 1, 29 if tight else 24)[None, :]

    def rand(low, high):
        return rng.uniform(low, high, (count, 1))

    edge = (0.20 + 0.80 * ease(margin / 0.37))[:, None]
    thickening = np.clip(0.92 + 0.26 * d[:, 2], 0.70, 1.15)[:, None]
    # Bend the coil as it grows so that the open ends point in different directions.
    if tight:
        az = rand(-2.77, 2.77) * edge
        plane = unit([0.23, 0.54, 0.83] - d * np.sum(d * [0.23, 0.54, 0.83], 1, keepdims=True))
    else:
        az = rand(-1.25, 1.25)
        plane = unit(np.cross(d, [0.26, 0.91, -0.61]))
    ortho = np.cross(d, plane)
    axis = unit(plane * np.cos(az) + ortho * np.sin(az))
    cross = np.cross(d, axis)
    spin = rand(0.0, 2 * np.pi)
    turns = rand(1.69, 2.52) if tight else rand(0.72, 1.31)
    theta = turns * rng.choice([-1.0, 1.0], size=(count, 1)) * u * (2 * np.pi) + spin
    r = (
        (rand(0.027, 0.059) if tight else rand(0.089, 0.154))
        * (0.5 + 0.5 * edge)
        * ease(u / 0.28)
        * (1.0 - 0.41 * ease((u - 0.71) / 0.29))
    )
    advance = (0.144 if tight else 0.155) * edge * u
    tilt = rand(0.18, 0.70) if tight else 1.0
    tangent = (np.sin(theta) * r * tilt + advance)[:, :, None] * axis[:, None, :] + (np.cos(theta) * r)[
        :, :, None
    ] * cross[:, None, :]
    ray = unit(d[:, None, :] + tangent)
    # Keep a close silhouette above the ears and leave volume at the crown.
    depth = (rand(0.29, 0.44) if tight else rand(0.163, 0.308)) * edge * thickening
    lift = (
        -0.048 * (1 - ease(u / 0.2))
        + depth * np.sin(np.pi * u * 0.71) ** 0.87
        + (0.79 if tight else 0.28) * r * np.sin(theta - 0.65)
    )
    path = s.at(ray, lift)
    width = (
        (rand(0.026, 0.052) if tight else rand(0.064, 0.102))
        * (0.61 + 0.39 * edge)
        * (0.55 + 0.55 * ease(u / 0.17))
        * (1 - 0.95 * ease((u - 0.60) / 0.4))
    )
    if collar is not None:
        # A clear root does not imply a clear tip. Roll the low part of a
        # ringlet back up the measured surface, preserving its lift.
        angle, elevation = angles(ray)
        top = np.interp(np.abs(angle), *collar)
        low = top + 0.046 + 1.14 * width
        rise = np.maximum(0.0, low - path[:, :, 2] / s.w) * ease((np.abs(angle) - 1.78) / 0.38)
        path = s.at(compass(angle, elevation + rise), lift)
    return bundle(
        s,
        "Coils" if tight else "Ringlets",
        path,
        unit(path - s.center),
        width,
        width * 0.82,
        detail=1 if tight else 3,
        rough=0.58,
    )


def side_part(s):
    """From a single part to the hairline, with a fuller wave on the long side."""
    rng = s.rng
    n = 87
    a = (np.arange(n) + rng.uniform(-0.24, 0.24, n)) * 2 * np.pi / n - np.pi
    b = s.line(a)
    u = np.linspace(0.0, 1.0, 31)[None, :]
    gap = (a - 0.39 + np.pi) % (2 * np.pi) - np.pi
    along = np.abs(gap)
    # The part begins behind the hairline. Towards the nape it closes into a whorl.
    f = ease((along - 0.32) / 2.13)
    root = unit(np.column_stack([0.32 - 0.34 * f, -0.615 + 1.21 * f, 0.81 + 0.17 * np.sin(np.pi * f)]))
    side = np.sign(gap)
    root = unit(
        root
        + np.column_stack([rng.uniform(0.00, 0.061, n) * side, rng.uniform(-0.043, 0.043, n), np.zeros(n)])
    )
    start = root[:, None, :]
    front = ((1 + np.cos(a)) / 2) ** 2
    long = (0.5 - 0.5 * np.tanh(5 * gap)) * front
    end = compass(a + 0.082 * np.sin(a) * (1 - front), b + rng.uniform(-0.043, 0.076, n) - long * 0.174)[
        :, None, :
    ]
    ray = slerp(start, end, u)
    offset = np.sin(np.pi * u)
    # Turn away from the crown and curl slightly under at the ends.
    swing = (0.017 * side + 0.205 * long + 0.061 * front)[:, None] * offset
    ray = unit(ray + np.cross(ray, [0, 0, 1]) * swing[:, :, None])
    broad = rng.uniform(0.077, 0.105, (n, 1))
    crown = rng.uniform(0.81, 1.21, (n, 1)) * (0.065 + 0.075 * front + 0.10 * long)[:, None]
    lift = (
        -0.054
        + 0.115 * ease(u / 0.15)
        + crown * np.sin(np.pi * u) ** 0.91
        - 0.052 * ease((u - 0.824) / 0.176)
    )
    lift += 0.021 * np.sin(u * 6.28 + a[:, None] * 3) * np.sin(np.pi * u)
    shape = (0.35 + 0.9 * ease(u / 0.44)) * (1 - 0.982 * ease((u - 0.72) / 0.28))
    width = broad * shape
    path = s.at(ray, lift)
    bundle(s, "Side part", path, unit(path - s.center), width, width * 0.724, detail=7)


def comb(s):
    """Comb from the hairline over the forehead to the crown or tie."""
    rng = s.rng
    n = 72
    u = np.linspace(0, 1, 29)[None, :]
    a = (np.arange(n) + rng.uniform(-0.2, 0.2, n)) * (2 * np.pi / n) - np.pi
    b = s.line(a) + rng.uniform(-0.01, 0.026, n)
    start = compass(a, b)[:, None, :]
    focus = unit(np.array([0.0, 0.825, 0.566]))
    end = np.broadcast_to(focus, start.shape)
    front = ((1 + np.cos(a)) * 0.5)[:, None]
    t = u
    ray = slerp(start, end, t)
    sway = 0.055 * np.sin(2 * a[:, None] + 0.2) + 0.048
    ray = unit(
        ray
        + np.sin(np.pi * t)[:, :, None]
        * (sway[:, :, None] * np.cross(ray, [0, 0, 1]) + 0.026 * np.cross(start, ray))
    )
    start_height = -0.036
    surge = ease(u / 0.225)
    lift = 0.046 + 0.036 * np.sin(np.pi * u) + 0.056 * front**3 * np.sin(np.pi * u) ** 2
    breadth = rng.uniform(0.076, 0.101, (n, 1))
    lift = (lift * rng.uniform(0.84, 1.18, (n, 1))) * surge + start_height * (1 - surge)
    shape = (0.36 + 0.64 * ease(u / 0.16)) * (0.11 + 0.89 * (1 - ease((u - 0.38) / 0.67)))
    width = breadth * shape
    thick = width * 0.69
    path = s.at(ray, lift)
    obj = bundle(s, "Combed lengths", path, unit(path - s.center), width, thick, detail=6)
    return obj
