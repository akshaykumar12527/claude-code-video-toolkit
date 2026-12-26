"""Ties, fringes and loose lengths. Measure the shoulder before shaping the ends."""

from __future__ import annotations

import numpy as np
from hair_base import coords, put
from tied_band import gather
from hair_fit import blend, ease, norm, unit
from hair_drape import Clearance, hem as hem_height
from hair_guides import bundle, comb, edges, slerp
from hair_mesh import axis_frame, sweep
from hairline import compass


def local(s):
    return np.array([0.0, s.center[1], 0.0])


def back_room(s):
    g = s.g
    x, y, z = ((g.v - local(s)) / s.w).T
    # Keep the rear clearance large enough for a raised collar and the back of the shoulders.
    band = (z < 0.075) & (z > -2.37) & (np.abs(x) < 1.65) & ~g.mask
    return max(1.40, np.max(y[band], initial=0.0) + 0.19)


def band(s, centre, axis, r=0.224):
    t = np.array([-0.45, -0.40, -0.35, -0.28, -0.20, 0.20, 0.28, 0.35, 0.40, 0.45])
    path = centre + t[None, :, None] * s.w * r * axis
    across = np.array([1.0, 0.0, 0.0])
    profile = r * np.array([[0.91, 0.982, 1.02, 1.012, 0.98, 0.98, 1.012, 1.02, 0.982, 0.91]])
    return sweep(
        s.g,
        "Copper tie",
        path,
        across,
        profile,
        profile,
        [0.67, 0.26, 0.139],
        sides=32,
        rough=0.37,
        metal=0.38,
    )


def bun(s, pole, axis):
    n = 27
    u = np.linspace(0, 1, 29)[None, :]
    angle = 2 * np.pi * (np.arange(n)[:, None] + s.rng.uniform(-0.135, 0.135, (n, 1))) / n
    phase = angle + u * 1.72
    across = np.array([1.0, 0.0, 0.0])
    cross = np.cross(axis, across)
    radial = np.cos(phase)[:, :, None] * across + np.sin(phase)[:, :, None] * cross
    arc = np.pi * u
    r = (0.038 + 0.412 * np.sin(arc) ** 0.77) * s.rng.uniform(0.964, 1.06, (n, 1))
    path = pole + s.w * (radial * r[:, :, None] + axis * (0.48 - 0.39 * np.cos(arc))[:, :, None])
    up = unit(path - (pole + axis * s.w * 0.48))
    width = (0.048 + 0.073 * np.sin(arc) ** 0.45) * s.rng.uniform(0.91, 1.18, (n, 1))
    return bundle(s, "Twisted bun", path, up, width, width * 0.74, detail=7)


def bezier(a, b, c, d, u):
    v = 1.0 - u
    return (
        (v**3)[:, None] * a
        + (3 * v * v * u)[:, None] * b
        + (3 * u * u * v)[:, None] * c
        + (u**3)[:, None] * d
    )


def waterfall(s, pole, plait):
    room = back_room(s)
    over = room + (0.206 if plait else 0.302)
    a = (pole - local(s)) / s.w
    b = a + np.array([0.0, 0.70, 0.57])
    c = np.array([0.0, over + 0.092, 0.99])
    d = np.array([0.0, over, 0.056])
    e = np.array([0.0, over - 0.09, -0.87])
    f = np.array([-0.18, over - 0.125, -1.76])
    end = np.array([-0.28, over + 0.035, -2.36])
    m = 114 if plait else 48
    u = np.linspace(0, 1, m)
    upper = bezier(a, b, c, d, np.minimum(1.0, u / 0.428))
    lower = bezier(d, e, f, end, np.maximum(0.0, (u - 0.428) / 0.572))
    path = local(s) + s.w * np.where((u <= 0.428)[:, None], upper, lower)
    return u[None, :], path[None, :, :]


def _gather(band_obj, pieces, plait):
    """Fit the two swept meshes before lateral sway or any shoulder keys."""
    if len(pieces) != 2:
        raise ValueError("Keep both the main locks and their outer strands")
    inputs = []
    for obj, k in zip(pieces, (14, 4)):
        me = obj.data
        points = coords(me.vertices)
        me.calc_loop_triangles()
        faces = np.empty(3 * len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("vertices", faces)
        faces = faces.reshape(-1, 3)
        if not plait:
            # At the upper tie the far, descending length crosses the same
            # depth again. Only the first quarter of each guide enters this tie.
            if len(points) % (48 * k):
                raise ValueError("Use the original ponytail guide stations")
            faces = faces[np.max((faces // k) % 48, axis=1) < 12]
        inputs.append((points, faces))
    rings = coords(band_obj.data.vertices).reshape(10, 32, 3)
    fitted, ratio = gather(rings, inputs)
    for obj, changed in zip(pieces, fitted):
        put(obj.data.vertices, changed)
        obj.data.update()
    return ratio


def tail(s, pole, upper, plait=False):
    u, line = waterfall(s, pole, plait)
    start = len(s.g.objects)
    a, b = axis_frame(line, np.array([1.0, 0.0, 0.0]))
    if plait:
        n = 3
        phase = (2 * np.pi / 3) * np.arange(n)[:, None] + (2 * np.pi * 2.33) * u
        mult = (
            0.53 + 0.48 * ease(u / 0.175) - 0.45 * ease((u - 0.35) / 0.48) - 0.32 * ease((u - 0.89) / 0.11)
        )
        dx = mult * 0.195 * np.sin(phase)
        dy = mult * 0.113 * np.sin(phase * 2)
        width = 0.124 * mult * (1 - 0.972 * ease((u - 0.89) / 0.11))
        width = np.broadcast_to(width, dx.shape)
        name = "Over and under"
    else:
        n = 23
        phase = (np.arange(n)[:, None] + s.rng.uniform(-0.24, 0.24, (n, 1))) * (2 * np.pi / n)
        phase = phase + 0.62 * u + 0.12 * np.sin(10.0 * u + phase)
        r = s.rng.uniform(0.78, 1.05, (n, 1)) * (
            0.118 + 0.206 * ease(u / 0.33) - 0.092 * ease((u - 0.43) / 0.33)
        )
        r += 0.04 * np.sin(u * np.pi * 4 + phase)
        dx = r * np.sin(phase) * 1.12 + 0.053 * np.sin(12 * u + phase * 0.57) * u
        dy = r * np.cos(phase)
        width = (
            s.rng.uniform(0.089, 0.136, (n, 1))
            * (0.57 + 0.58 * ease(u / 0.19))
            * (1 - 0.986 * ease((u - 0.70) / 0.3))
        )
        name = "Ponytail"
    shift = dx[:, :, None] * b + dy[:, :, None] * a
    path = line + s.w * shift
    if not plait:
        path[:, :, 2] += s.w * s.rng.uniform(-0.23, 0.25, (n, 1)) * u**3
    obj = bundle(
        s,
        name,
        path,
        unit(shift) if not plait else a,
        width,
        width * (0.94 if plait else 0.86),
        detail=10 if plait else 6,
    )
    pieces = s.g.objects[start:]
    if plait:
        i = int(0.874 * line.shape[1])
        lower = band(s, line[0, i], unit(line[0, i + 1] - line[0, i - 1]), 0.175)
    s.g.tie_ratio = _gather(lower if plait else upper, pieces, plait)
    s.g.loose = s.g.objects[start:]
    s.g.tip = s.g.head(line[0, -1])
    return obj


def tied(s, style):
    s.stain()
    comb(s)
    edges(s)
    axis = unit(np.array([0.0, 0.825, 0.566]))
    pole = s.at(axis, 0.017)
    upper = band(s, pole + axis * s.w * 0.117, axis, 0.261 if style == "bun" else 0.239)
    if style == "bun":
        return bun(s, pole, axis)
    return tail(s, pole, upper, plait=style == "braid")


def _smooth(points, n):
    for _ in range(n):
        points[:, 1:-1] = 0.5 * points[:, 1:-1] + 0.25 * (points[:, :-2] + points[:, 2:])
    return points


def drape(s, style, poses):
    """A continuous part, jaw-length at the temples. The final row rolls in at the nape."""

    rng = s.rng

    edge, ceiling = hem_height(np.vstack(poses))
    clearance = Clearance(poses)
    rear, room = clearance.depth, clearance.room
    long = style == "long"
    bangs = style == "fringe"
    n = 94 if long else 76
    sign = np.repeat(np.array([-1.0, 1.0]), n // 2)
    v = (np.tile(np.arange(n // 2), 2) + rng.uniform(0.20, 0.80, n)) / (n // 2)
    first = 1.04 if bangs else 0.934
    az = first + (np.pi - first) * v
    top = np.interp(az, edge, ceiling)
    hem = np.maximum(-1.259 + 0.45 * ease(v / 0.74), top + 0.104)
    hem += rng.uniform(-0.028, 0.051, n)
    # Part the hair once, further back if the fringe needs the forehead.
    f = ease((v + 0.042) / 1.023)
    root_y = -0.29 + 0.97 * f if bangs else -0.85 + 1.54 * f
    root = unit(np.column_stack([sign * 0.024 + 0.034 * (1 - f), root_y, 0.65 + 0.36 * np.sin(np.pi * f)]))
    mid = compass(sign * az, np.full(n, 0.253))
    t = np.linspace(0.0, 1.0, 25)[None, :]
    ray = slerp(root[:, None, :], mid[:, None, :], t)
    sweepdir = np.sin(t * np.pi) * sign[:, None]
    ray = unit(ray + np.cross(ray, [0, 0, 1]) * (sweepdir * (0.055 + 0.078 * (1 - v[:, None])))[:, :, None])
    lift = -0.039 + 0.21 * ease(t / 0.26) + rng.uniform(0.03, 0.135, (n, 1)) * np.sin(t * np.pi)
    crown = (s.at(ray, lift) - local(s)) / s.w
    start = len(s.g.objects)
    # Fan the hanging lengths out around the ears, then tuck them in below.
    side = az[:, None]
    hand = sign[:, None]
    can_fall = az > 1.80
    if long:
        back = ease((az - 1.80) / 1.22)
        length = -1.76 - 0.81 * back + rng.uniform(-0.19, 0.18, n)
        hem = np.where(can_fall, length, hem)
    u = np.linspace(0, 1, 39 if long else 21)[None, :]
    z = 0.94 + (hem[:, None] - 0.94) * u
    ear = np.exp(-(((side - 1.73) / 0.449) ** 2))
    angle = side + 0.052 * np.sin(3.21 * u)
    r = 1.324 + 0.276 * ear + 0.036 * np.sin(4.2 * u) + rng.uniform(-0.014, 0.016, (n, 1))
    roll = ease((u - 0.726) / 0.274)
    r -= roll * (0.117 * ease((-z - 0.35) / 0.48) + 0.062 * ease((side - 2.0) / 0.55))
    # Do not roll the locks into the ears.
    r += roll * ear * 0.044
    x = r * np.sin(angle)
    y = -r * np.cos(angle)
    if long:
        # Switch from a fan around the head to a curtain across the shoulders.
        # The outer edge passes the ear higher when the collar rises.
        highest = max(ceiling[edge > 1.94])
        half = np.sin(np.clip((np.pi - side) / 1.29, 0, 1) * 1.48)
        arc = 1.48 * half
        backline = np.interp(z, rear, room) + 0.349 - 0.062 * half**2
        cross = ease((highest + 0.89 - z) / 0.95) * ease((side - 1.50) / 0.68)
        cross = np.where(can_fall[:, None], np.maximum(cross, ease((highest + 0.83 - z) / 0.79)), cross)
        x = x + (arc - x) * cross
        y = y + (backline - y) * cross
        wave = ease((0.39 - z) / 1.5) * can_fall[:, None]
        phase = 3.67 * hand * half + rng.uniform(-0.58, 0.58, (n, 1))
        x += wave * (0.089 * np.sin(6.7 * z + phase * 0.56) + 0.049 * np.cos(4.7 * z + phase))
        y += rng.uniform(-0.026, 0.061, (n, 1)) + 0.088 * wave * np.sin(6.6 * z + phase)
        x *= 1.0 - 0.134 * ease((-z - 1.25) / 1.48)
    else:
        # Tuck in the last few centimetres just over the collar.
        y -= 0.068 * ease((side - 2.27) / 0.64) * ease((u - 0.70) / 0.30)
    lower = np.stack([hand * x, y, z], -1)
    # Resample by arc length. Discard overlapping points around the join.
    chunks = []
    for i in range(n):
        a = crown[i, :19]
        b = lower[i, lower[i, :, 2] < 0.703]
        pts = np.vstack([a, b])
        d = np.r_[0, np.cumsum(norm(np.diff(pts, axis=0)))]
        step = np.linspace(0, d[-1], 59 if long else 45)
        chunks.append(np.stack([np.interp(step, d, dim) for dim in pts.T], -1))
    fall = _smooth(np.stack(chunks), 15)
    path = local(s) + s.w * fall
    u = np.linspace(0.0, 1.0, path.shape[1])[None, :]
    up = unit(path - s.center)
    out = unit(fall * [1.0, 1.0, 0.0])
    if long:
        out = unit(
            blend(out, np.array([0.0, 1.0, 0.04]), ease((0.66 - fall[:, :, 2]) / 1.36) * can_fall[:, None])
        )
    up = unit(blend(up, out, ease((0.86 - fall[:, :, 2]) / 0.674)))
    width = rng.uniform(0.093, 0.136, (n, 1)) * (0.36 + 0.933 * ease(u / 0.33))
    # Short tips taper late enough to stay together around the ears.
    taper = np.where(can_fall[:, None] & long, 0.205, 0.108)
    width = width * (1 - 0.967 * ease(1 + (u - 1) / taper))
    # A thin inner layer bridges the spaces between the locks and darkens the part.
    inside = path - s.w * up * (0.058 * np.sin(u * np.pi) ** 0.75)[:, :, None]
    sweep(s.g, "Inner layer", inside, up, width * 1.12, width * 0.48, s.colour * 0.78, sides=8)
    bundle(s, "Loose waves" if long else "Graduated lengths", path, up, width, width * 0.69, detail=4)
    if long:
        s.g.clearance = clearance
        s.g.loose = s.g.objects[start:]
        s.g.tip = s.g.head(path[-1, -1])
    else:
        s.g.draped = s.g.objects[start:]


def fringe(s):

    rng = s.rng
    n = 33
    u = np.linspace(0, 1, 26)[None, :]
    a = np.linspace(-1, 1, n) + rng.uniform(-0.012, 0.012, n)
    el = np.arcsin(
        (0.625 - 0.16 * a * a + 0.039 * np.sin(a * 4.5) + rng.uniform(-0.031, 0.034, n) - 0.175) / 1.255
    )
    end = compass(a, el)
    start = unit(np.column_stack([0.34 * a, -0.14 + 0.09 * a * a, np.ones(n)]))
    ray = slerp(start[:, None, :], end[:, None, :], u)
    ray = unit(ray + np.cross(ray, [0, 0, 1]) * (0.136 * np.sin(np.pi * u))[:, :, None])
    lift = -0.05 + 0.232 * ease(u / 0.22) + 0.142 * np.sin(np.pi * u) - 0.062 * ease((u - 0.77) / 0.23)
    path = s.at(ray, lift + rng.uniform(-0.023, 0.022, (n, 1)))
    width = (
        rng.uniform(0.064, 0.102, (n, 1))
        * (0.55 + 0.72 * ease(u / 0.53))
        * (1 - 0.972 * ease((u - 0.72) / 0.28))
    )
    return bundle(s, "Fringe", path, unit(path - s.center), width, width * 0.82, detail=5)


def down(s, style, poses):
    s.stain(draped=True)
    drape(s, style, poses)
    if style == "fringe":
        fringe(s)
    edges(s, temples=True)
