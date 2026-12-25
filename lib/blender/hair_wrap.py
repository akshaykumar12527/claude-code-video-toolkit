"""A folded headscarf with a rolled edge, silk knot and a glimpse of hair at the temples."""

from __future__ import annotations

import numpy as np
from hair_fit import blend, ease, unit
from hair_guides import bundle, edges, slerp
from hair_mesh import surface, sweep
from hairline import compass


def glimpse(s):
    """Only make the hair between the forehead and the edge of the cloth."""
    rng = s.rng
    n = 52
    a = np.linspace(-1.56, 1.56, n) + rng.uniform(-0.015, 0.015, n)
    edge = s.line(a) + 0.045 * ease((np.abs(a) - 0.86) / 0.36)
    start = compass(a, edge)
    end = compass(0.76 * a + 0.19, np.minimum(1.38, edge + 0.56))
    u = np.linspace(0, 1, 18)[None, :]
    d = slerp(start[:, None, :], end[:, None, :], u)
    depth = -0.038 + 0.091 * ease(u / 0.26) + 0.056 * np.sin(u * np.pi)
    path = s.at(d, depth + rng.uniform(-0.021, 0.014, (n, 1)))
    width = (
        rng.uniform(0.058, 0.093, (n, 1))
        * (0.32 + 0.79 * ease(u / 0.18))
        * (1 - 0.79 * ease((u - 0.64) / 0.36))
    )
    bundle(s, "At the temples", path, unit(path - s.center), width, width * 0.52, detail=4)
    edges(s, temples=True)


def wrapped(s, cloth=(0.354, 0.121, 0.286)):
    """Fold cloth over the crown. Leave room for both ears and the high collar."""
    s.stain(temples=True)
    glimpse(s)
    start = len(s.g.objects)
    colour = np.asarray(cloth)
    trim = np.array([0.88, 0.579, 0.29])
    a = np.linspace(-np.pi, np.pi, 192, endpoint=False)[None, :]
    aa = np.abs(a)
    # A continuous band, its low point above the ears, lifts clear of a high collar.
    floor = np.interp(
        aa,
        [0.0, 0.57, 1.03, 1.36, 1.71, 2.04, 2.55, np.pi],
        [0.782, 0.742, 0.397, 0.183, 0.21, 0.091, -0.029, -0.042],
    )
    floor += 0.041 * np.sin(2 * a + 0.41) + 0.018 * np.sin(5 * a)
    floor = np.maximum(floor, s.line(a) + 0.014)
    for _ in range(5):
        floor = 0.25 * (np.roll(floor, 1, axis=1) + 2 * floor + np.roll(floor, -1, axis=1))
    u = np.linspace(0.0, 1.0, 136)[:, None]
    lift = floor + (np.pi * 0.5 - 0.004 - floor) * u
    d = compass(a, lift)
    settle = 1.0 - ease((u - 0.65) / 0.35)
    # Long folds run diagonally around the head to meet at the knot.
    tuck = 0.07 * np.sin(a + 1.11) * ease(u / 0.4)
    ripple = 0.018 * np.sin(21 * u + 2.7 * np.sin(a) + 0.32) * settle * (0.68 + 0.32 * np.cos(2 * a))
    cross = np.sin(a + 0.43) * 0.061
    roll = 0.049 * np.exp(-(((u - 0.04) / 0.029) ** 2))
    first = u - 0.156 + 0.059 * np.cos(a + 0.83) + tuck * 0.19
    second = u - 0.321 + cross + tuck * 0.8
    fold = 0.078 * np.exp(-((first / 0.044) ** 2)) + 0.113 * np.exp(-((second / 0.074) ** 2))
    band = u - 0.54 - 0.166 * np.sin(a + 1.11)
    fold += 0.084 * np.exp(-((band / 0.09) ** 2))
    folds = roll + fold * settle + ripple
    depth = 0.138 + 0.119 * ease(u / 0.29) + folds + 0.021 * settle * np.sin(a + u * 2)
    # Close the cloth around its hem. The reverse side lies inside the top layer.
    pos = s.at(d, depth)
    inner = s.at(d, depth - 0.044)
    path = np.concatenate([inner[::-1], pos])
    shade = (
        1.04
        + 0.052 * np.cos(a + u * 2)
        + 0.09 * ease(u / 0.64)
        - 0.18 * np.exp(-(((first + 0.049) / 0.019) ** 2))
    )
    stripe = np.maximum(np.exp(-(((u - 0.034) / 0.0071) ** 2)), np.exp(-(((u - 0.083) / 0.0064) ** 2)))
    stripe = np.maximum(stripe, 0.64 * np.exp(-(((band + 0.041) / 0.009) ** 2)) * settle)
    pigment = blend(colour * shade[:, :, None], trim, 0.91 * stripe)
    tint = np.concatenate([np.broadcast_to(colour * 0.65, inner.shape), pigment])
    surface(s.g, "Folded silk", path[None, :, :, :], tint[None, :, :, :], rough=0.63)
    # Two short turned ends tuck under a loose knot over one temple.
    a0 = -0.87
    b0 = 0.938
    normal = compass(a0, b0)
    j = np.argmin(abs(a - a0))
    k = np.argmin(abs(lift[:, j] - b0))
    centre = pos[k, j] - s.w * 0.069 * normal
    up = unit(np.cross(normal, [0.32, -1.0, -0.1]))
    side = np.cross(normal, up)
    t = np.linspace(0.0, 1.0, 25)[None, :]
    sign = np.array([-1.0, 1.0])[:, None]
    wing = (0.493 + 0.096 * sign) * sign * t
    arc = 0.206 * np.sin(np.pi * t) + 0.177 * t
    path = centre + s.w * (
        side * wing[:, :, None]
        + normal * arc[:, :, None]
        + up * (t * (-0.08 - 0.125 * sign) + 0.108 * np.sin(4 * t + sign) * t)[:, :, None]
    )
    broad = 0.039 + 0.197 * np.sin(np.pi * t) ** 0.64
    sweep(s.g, "Scarf ends", path, normal, broad, broad * 0.36, colour * 1.12, sides=20, rough=0.57)
    knot = centre + s.w * (
        up * (0.223 * (2 * t - 1))[:, :, None] + normal * (0.139 + 0.034 * np.sin(np.pi * t))[:, :, None]
    )
    width = 0.047 + 0.161 * np.sin(np.pi * t) ** 0.44
    sweep(s.g, "Silk knot", knot, normal, width, width * 0.93, colour * 1.18, sides=24, rough=0.61)
    s.g.draped = s.g.objects[start:]
