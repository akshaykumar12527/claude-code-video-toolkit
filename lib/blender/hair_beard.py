"""A short beard, moustache or stubble on the measured cheeks and jaw."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from hair_fit import blend, ease, norm, unit
from hair_base import Bare
from hair_mesh import Skin, eyebrows, sweep

VISEMES = ("jaw", "smile", "frown", "pucker")


def jaw(g):
    """Where the cheeks grow hair. Keep a clean edge round the lips, nose and collar."""
    h = g.frame
    x, y, z = g.v.T
    cx, cy, cz = h.mouth
    side = np.abs(x - cx)
    half = h.mouth_width * 0.5
    depth = (y - cy) / g.width
    wide = ease((side / half - 0.78) / 0.73)
    turn = ease((depth - 0.30) / 0.54)
    height = cz - 0.155 + 0.178 * wide + turn * 0.298 + 0.148 * ease((depth - 0.82) / 0.33)
    # Bring the sideburns up in front of the ears but leave the lobes clear.
    height += 0.133 * ease((side / g.width - 0.65) / 0.36)
    lip = np.sqrt(((x - cx) / (half + 0.062)) ** 2 + ((z - cz) / 0.174) ** 2)
    region = (
        ease((height + 0.033 - z) / 0.105)
        * ease((1.22 - depth) / 0.24)
        * ease((z - h.chin + 0.095) / 0.136)
        * ease((lip - 0.84) / 0.29)
        * ease((g.w - 0.994) / 0.006)
        * ease((0.29 - norm(g.colour - g.skin)) / 0.133)
    )
    region *= ease((0.98 * g.width - np.abs(x)) / 0.114)
    # A visible cheek faces outwards from just behind the lips.
    tri = g.tri
    a, b, c = np.moveaxis(g.v[tri], 1, 0)
    normal = np.cross(b - a, c - a)
    vertex = np.zeros_like(g.v)
    for i in range(3):
        np.add.at(vertex, tri[:, i], normal)
    vertex = unit(vertex)
    out = unit(np.column_stack([x, y - 0.78 * g.width, 0.55 * (z - cz)]))
    region *= ease((np.sum(vertex * out, axis=1) + 0.09) / 0.46)
    region[g.mask] = 0.0
    return region, vertex, norm(normal)


def beard(s, skin, stubble=False):
    """Sample triangle area, with the density already fading at the lip and cheek."""
    g = s.g
    h = g.frame
    rng = s.rng
    strength, normal, area = jaw(g)
    weight = area * strength[g.tri].mean(1) * skin.rigid
    if np.sum(weight) < 0.04:
        raise ValueError("Check the jaw and lip landmarks")
    n = 6300 if stubble else 8100
    idx = rng.choice(len(g.tri), size=n, p=weight / weight.sum())
    tri = g.tri[idx]
    sample = rng.dirichlet(np.ones(3), n)
    amount = np.sum(sample * strength[tri], axis=1)
    keep = amount > 0.047
    tri, sample, amount = tri[keep], sample[keep], amount[keep]

    def interpolate(values):
        return np.sum(sample[:, :, None] * values[tri], 1)

    points = interpolate(g.v)
    n = len(points)
    if n < 64:
        raise ValueError("No clear area of skin on the jaw")
    outward = unit(interpolate(normal))
    x, y, z = points.T
    edge = 0.16 + 0.84 * np.sqrt(amount)
    along = unit(np.column_stack([-0.51 * x, -0.29 + np.zeros(n), -1.0 + np.zeros(n)]))
    flow = unit(along + outward * (0.85 if stubble else 0.51) + rng.normal(0, 0.097, points.shape))
    across = unit(np.cross(flow, [0.0, -1.0, 0.04]))
    u = np.linspace(0.0, 1.0, 4 if stubble else 9)[None, :]
    length = rng.uniform(0.0028, 0.0066, (n, 1)) / h.scale if stubble else rng.uniform(0.151, 0.275, (n, 1))
    length *= edge[:, None]
    length *= 0.48 + 0.52 * ease((h.mouth[2] + 0.32 - z[:, None]) / 0.51)
    phase = rng.uniform(0.0, 6.28, (n, 1))
    roll = 0.046 if stubble else 0.098
    bend = roll * np.sin(7.6 * u + phase) * u + 0.17 * np.sin(16 * x[:, None] + 8 * z[:, None] + 4 * u) * u
    direction = flow[:, None, :] * u[:, :, None] + across[:, None, :] * bend[:, :, None]
    bend = 0.18 * np.sin(np.pi * u) + 0.174 * u + 0.049 * u * np.cos(8.0 * u + phase)
    position = points[:, None, :] + length[:, :, None] * direction
    position += outward[:, None, :] * (length * bend - 0.005 * (1 - u))[:, :, None]
    width = rng.uniform(0.0027, 0.0053, (n, 1)) if stubble else rng.uniform(0.0049, 0.0095, (n, 1))
    width = width * (1 - 0.932 * u**1.87) * (0.43 + 0.57 * edge[:, None])
    tint = (
        (s.colour + 0.041 * (1 - s.colour))
        * rng.uniform(0.76, 1.14, (n, 1, 1, 1))
        * (0.81 + 0.24 * u)[:, :, None, None]
    )
    obj = sweep(
        g,
        "Stubble" if stubble else "Short beard",
        position,
        across[:, None, :],
        width,
        width,
        tint,
        sides=4,
        rough=0.63,
    )
    skin.follow(obj, points, tri, VISEMES)
    # A little root colour prevents bright holes showing between the fibres.
    paint = strength * (0.18 if stubble else 0.76)
    g.tint = blend(g.tint, s.colour * 0.78, ease(paint))
    g.paint = np.maximum(g.paint, paint)


def moustache(s, skin, stubble=False, curled=False):
    """Find the space below the nose before growing two fans across the upper lip."""
    g = s.g
    h = g.frame
    cx, cy, cz = h.mouth
    rng = s.rng
    half = h.mouth_width * 0.5
    side = np.repeat([-1.0, 1.0], 34)
    x = cx + side * np.tile(np.linspace(0.012, 0.98 * half, 34), 2)
    rise = np.linspace(0.029, 0.164, 22)
    y = skin.hits(x[:, None], cz + rise)[0][:, :, 1]
    # The first projection of the nose sets the usable height of the strip.
    high = np.max(np.where(y > cy - 0.058, rise, 0.033), axis=1)
    zone = np.abs(x - cx) / half
    high = np.minimum(high, 0.056 + 0.079 * np.sin(np.pi * zone) ** 0.84 + 0.018 * (1 - zone))
    n = 342 if stubble else 1640
    i = rng.integers(len(x), size=n)
    rx = x[i] + rng.uniform(-0.005, 0.005, n)
    sign = side[i]
    rz = cz + 0.027 + rng.uniform(0.0, 1.0, n) * (high[i] - 0.027)
    root, tri = skin.hits(rx, rz)
    mask = root[:, 1] > cy - 0.064
    root, tri, sign, rx, rz = (a[mask] for a in (root, tri, sign, rx, rz))
    n = len(root)
    if n < 64:
        raise ValueError("No clear upper lip")
    t = np.abs(rx - cx) / half
    if stubble:
        u = np.linspace(0, 1, 4)[None, :]
        step = np.column_stack([sign * 0.31, np.full(n, -0.71), np.full(n, -0.65)])
        path = (
            root[:, None, :]
            + step[:, None, :] * (rng.uniform(0.002, 0.005, (n, 1)) / h.scale * (u - 0.08))[:, :, None]
        )
        r = rng.uniform(0.0027, 0.0051, (n, 1))
    else:
        u = np.linspace(0, 1, 12)[None, :]
        span = rng.uniform(0.093, 0.248, (n, 1)) * (1.0 - 0.46 * t[:, None] ** 2)
        if curled:
            span += 0.093
        dx = span * sign[:, None] * u**1.12
        dy = 0.004 - 0.078 * np.sin(np.pi * u * 0.79) - 0.048 * u + 0.157 * t[:, None] ** 1.25 * u
        dz = (cz - rz[:, None] - 0.073 * t[:, None] ** 2 + 0.021) * u**1.55 + 0.021 * np.sin(3.14 * u)
        if curled:
            dz += 0.133 * ease((t[:, None] - 0.44) / 0.56) * ease((u - 0.24) / 0.76)
        dz += rng.uniform(-0.025, 0.027, (n, 1)) * u
        dy += rng.uniform(-0.023, 0.012, (n, 1)) * u + 0.017 * u * np.sin(5.2 * u + 18 * t[:, None])
        path = root[:, None, :] + np.stack([dx, dy, dz], axis=-1)
        r = rng.uniform(0.0048, 0.0085, (n, 1))
    width = r * (1.0 - 0.953 * u**1.61)
    colour = (
        (s.colour + 0.027 * (1 - s.colour))
        * rng.uniform(0.79, 1.16, (n, 1, 1, 1))
        * (0.81 + 0.26 * u)[:, :, None, None]
    )
    obj = sweep(g, "Moustache", path, np.array([0.0, -1.0, 0.0]), width, width, colour, sides=5, rough=0.59)
    skin.follow(obj, root, tri, VISEMES)


def fit_bare_head(person, facial=None, *, fine=False, bold=False, colour=None, seed=27):
    """Replace fused scalp hair and painted brows on a fresh copy of a fitted ClayPerson.

    This produces a bare scalp. Supply a beard, stubble or a moustache if needed.
    The original mouth and jaw must be visible. Use after the body weights are final.
    The mesh, skin materials and facial keys change in memory. Discard the copy
    on a failed fit. The colour override is an sRGB triple for the new hair.
    """
    g = _prepare(person, facial, colour, seed)
    g.reshape()
    guide = SimpleNamespace(g=g, colour=g.hair, rng=np.random.default_rng(seed))
    _finish(guide, facial, bold, fine)
    return g


def _prepare(person, facial, colour, seed):
    if facial not in (None, "beard", "moustache", "stubble"):
        raise ValueError("Choose beard, stubble, moustache or None")
    if type(seed) is not int or seed < 0:
        raise ValueError("Use a nonnegative integer seed")
    if colour is not None:
        colour = np.asarray(colour, dtype=float)
        if colour.shape != (3,) or not np.all((0 <= colour) & (colour <= 1)):
            raise ValueError("Supply three sRGB values between zero and one")
    g = Bare(person)
    if facial and any(g.body.data.shape_keys.key_blocks.get(k) is None for k in ("jaw", "smile", "frown")):
        raise ValueError("Expected jaw, smile and frown keys")
    if colour is not None:
        g.hair = colour
    return g


def _finish(guide, facial, bold, fine):
    g = guide.g
    skin = Skin(g)
    if facial:
        if facial != "moustache":
            beard(guide, skin, stubble=facial == "stubble")
        moustache(guide, skin, stubble=facial == "stubble", curled=facial == "moustache")
    g.apply()
    eyebrows(g, skin, bold=bold, fine=fine)
