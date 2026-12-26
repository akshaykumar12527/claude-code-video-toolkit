"""A long straight walk out of a motion capture clip recorded in a small room.

A capture room is a few metres across, so its walks go round in circles. These functions read a BVH file, find
the straightest strides, take the bend out of them, join them end to end and scale them to another body, then
hold each planted foot still. They need numpy only: turning a character's own bones by the result is left to
its rig. Places are metres with Z up, and a walker with no turn faces -Y, as the toolkit's characters do.
"""

import numpy as np


def _axis(axis, degrees):
    a = np.radians(degrees)
    i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[axis]
    out = np.tile(np.eye(3), (len(a), 1, 1))
    out[:, i, i] = out[:, j, j] = np.cos(a)
    out[:, i, j], out[:, j, i] = -np.sin(a), np.sin(a)
    return out


def read_bvh(path, metres=0.01):
    """The joints of a Y-up BVH that faces +Z: names, places (frames, joints, 3), world turns (frames, joints,
    3, 3) and frames a second. `metres` is the length of one of the file's units."""
    with open(path) as f:
        head, motion = f.read().split("MOTION")
    names, parents, offsets, channels, stack, at = [], [], [], [], [], -1
    for line in head.splitlines():
        w = line.split()
        if not w:
            continue
        if w[0] in ("ROOT", "JOINT", "End"):
            names.append(w[1] if w[0] != "End" else names[at] + "End")
            parents.append(at)
            offsets.append(np.zeros(3))
            channels.append([])
        elif w[0] == "{":
            stack.append(at)
            at = len(names) - 1
        elif w[0] == "}":
            at = stack.pop()
        elif w[0] == "OFFSET":
            offsets[at] = np.array(w[1:4], float)
        elif w[0] == "CHANNELS":
            channels[at] = w[2:]
    lines = motion.strip().splitlines()
    fps, rows = 1 / float(lines[1].split()[-1]), np.array([line.split() for line in lines[2:] if line.strip()], float)
    if rows.shape[1] != sum(map(len, channels)):
        raise ValueError("The motion does not have one number for each channel")
    turns, places, c = [], [], 0
    for i, parent in enumerate(parents):
        local, turn = np.tile(offsets[i], (len(rows), 1)), np.tile(np.eye(3), (len(rows), 1, 1))
        for channel in channels[i]:
            if channel.endswith("position"):
                local[:, "XYZ".index(channel[0])] = rows[:, c]
            else:
                turn = turn @ _axis(channel[0], rows[:, c])
            c += 1
        if parent >= 0:
            local = places[parent] + np.einsum("nij,nj->ni", turns[parent], local)
            turn = turns[parent] @ turn
        places.append(local)
        turns.append(turn)
    up = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    return names, np.stack(places, 1) @ up.T * metres, up @ np.stack(turns, 1) @ up.T, fps


def quaternions(turns):
    """Rotation matrices as quaternions (w, x, y, z), of either sign."""
    m = np.asarray(turns, float)
    a, b, c = m[..., 0, 0], m[..., 1, 1], m[..., 2, 2]
    k = np.empty(m.shape[:-2] + (4, 4))
    k[..., 0, 0], k[..., 1, 1], k[..., 2, 2], k[..., 3, 3] = a + b + c, a - b - c, b - a - c, c - a - b
    for i, j, v in ((0, 1, m[..., 2, 1] - m[..., 1, 2]), (0, 2, m[..., 0, 2] - m[..., 2, 0]),
                    (0, 3, m[..., 1, 0] - m[..., 0, 1]), (1, 2, m[..., 0, 1] + m[..., 1, 0]),
                    (1, 3, m[..., 0, 2] + m[..., 2, 0]), (2, 3, m[..., 1, 2] + m[..., 2, 1])):
        k[..., i, j] = k[..., j, i] = v
    return np.linalg.eigh(k)[1][..., :, -1]


def matrices(q):
    """Quaternions (w, x, y, z) as rotation matrices."""
    w, x, y, z = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                     2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                     2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1).reshape(q.shape[:-1] + (3, 3))


def share(turns, t):
    """A part `t` (0 to 1) of each turn."""
    q = quaternions(turns)
    q = q * np.where(q[..., :1] < 0, -1, 1)
    half = np.arccos(np.clip(q[..., :1], -1, 1))
    s = np.sin(half)
    axis = np.where(s > 1e-8, q[..., 1:] / np.maximum(s, 1e-8), 0)
    t = np.asarray(t, float)[..., None]
    return matrices(np.concatenate([np.cos(half * t), axis * np.sin(half * t)], -1))


def strides(places, turns, pelvis, ankle, fps, count, speed=(0.0, 9.0), longest=1.7):
    """The `count` straightest strides, each from one forward reach of `ankle` to the next, as parts for `join`.

    A part is (path, turns): the pelvis from the origin along -Y with its own height, and every joint's turn. A
    stride that curves has the steady part of its bend taken out. `speed` keeps strides of a pace (m/s)."""
    hip, half = places[:, pelvis], max(1, round(fps / 3))
    window = np.ones(2 * half + 1) / (2 * half + 1)
    smooth = np.stack([np.convolve(np.pad(hip[:, i], half, mode="edge"), window, "valid") for i in (0, 1)], 1)
    going = np.gradient(smooth, axis=0)
    heading = np.unwrap(np.arctan2(going[:, 1], going[:, 0]))
    ahead = ((places[:, ankle] - hip)[:, :2] * np.stack([np.cos(heading), np.sin(heading)], 1)).sum(1)
    near = max(2, round(fps / 2))
    reach = []
    for i in range(near, len(ahead) - near):
        if ahead[i] > 0.1 and ahead[i] == ahead[i - near:i + near + 1].max():
            # (a new reach only if there was time for a stride and the foot swung back since the last: level or
            # shaky frames at the top are one)
            if not reach or (i - reach[-1] > near and ahead[reach[-1]:i].min() < ahead[i] - 0.1):
                reach.append(i)
    found = []
    for a, b in zip(reach, reach[1:]):
        pace = float(np.linalg.norm(smooth[b] - smooth[a]) * fps / (b - a))
        if speed[0] <= pace <= speed[1] and b - a <= longest * fps:
            found.append((float(np.ptp(heading[a:b + 1])), a, b))
    if len(found) < count:
        raise ValueError(f"Only {len(found)} strides fit; {count} were asked for")
    parts = []
    for _bend, a, b in sorted(found)[:count]:
        t = np.arange(a, b + 1)
        line = np.polyval(np.polyfit(t - a, heading[a:b + 1], 1), t - a)
        back = _axis("Z", np.degrees(-np.pi / 2 - line))
        step = np.diff(hip[a:b + 1, :2], axis=0, prepend=hip[a:a + 1, :2])
        path = np.cumsum(np.einsum("nij,nj->ni", back[:, :2, :2], step), 0)
        parts.append((np.c_[path, hip[a:b + 1, 2]], np.einsum("nij,nkjl->nkil", back, turns[a:b + 1])))
    return parts


def join(parts, fade=30):
    """Parts end to end along -Y. What differs at a join fades out over `fade` frames, so nothing jumps."""
    path, turns = [parts[0][0]], [parts[0][1]]
    for at, turn in parts[1:]:
        at, turn, m = at.copy(), turn.copy(), min(fade, len(at))
        t = np.arange(m) / m
        left = 1 - t ** 3 * (10 - 15 * t + 6 * t * t)
        jump = path[-1][-1] - at[0]
        at[:, 1] += jump[1]
        at[:m, 0] += left * jump[0]
        at[:m, 2] += left * jump[2]
        off = np.einsum("kij,klj->kil", turns[-1][-1], turn[0])
        for k in range(turn.shape[1]):
            turn[:m, k] = share(np.tile(off[k], (m, 1, 1)), left) @ turn[:m, k]
        path.append(at[1:])
        turns.append(turn[1:])
    return np.concatenate(path), np.concatenate(turns)


def fit(path, turns, fps, to_fps, scale):
    """The walk on a body whose legs are `scale` times the actor's, at `to_fps`. Shorter legs also step sooner,
    by the square root of the scale, as a pendulum does. The last frame is always the walk's last pose, even when that
    falls a part of a frame early."""
    if scale <= 0:
        raise ValueError("The scale is the character's leg over the actor's, above zero")
    rate = scale ** -0.5
    last = len(path) - 1
    t = np.minimum(np.arange(int(np.ceil(last / fps / rate * to_fps - 1e-6)) + 1) / to_fps * fps * rate, last)
    i = np.minimum(t.astype(int), len(path) - 2)
    f = (t - i)[:, None]
    q = quaternions(turns)
    a, b = q[i], q[i + 1]
    b = b * np.where((a * b).sum(-1, keepdims=True) < 0, -1, 1)
    return (path[i] * (1 - f) + path[i + 1] * f) * scale, matrices(a * (1 - f[..., None]) + b * f[..., None])


def plant(ankle, turns, sole, fps, slow=0.45, near=0.05, clear=0.03, least=5):
    """Hold a planted foot still on a floor at height 0, and carry a lifted one clear of it.

    `ankle` is (frames, 3), `turns` the foot's turn on each frame and `sole` points of the underside of the
    character's own shoe about the ankle, as it rests flat. Guessing the sole leaves the toe scraping. Returns the
    corrected ankle and which frames the foot is down."""
    ankle, sole = np.array(ankle, float), np.asarray(sole, float)
    under = np.einsum("nij,pj->npi", turns, sole)
    ball = np.array([sole[:, 0].mean(), sole[:, 1].min() * 0.65 + sole[:, 1].max() * 0.35, sole[:, 2].min()])
    at = ankle + turns @ ball
    low = under[:, :, 2].min(1)
    speed = np.linalg.norm(np.gradient(at[:, :2], axis=0), axis=1) * fps
    still = (speed < slow) & (ankle[:, 2] + low < near)
    edges = np.flatnonzero(np.diff(np.r_[0, still.astype(int), 0]))
    down, move = np.zeros(len(ankle), bool), np.zeros((len(ankle), 2))
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a >= least:
            down[a:b] = True
            move[a:b] = np.median(at[a:b, :2], 0) - at[a:b, :2]
    if not down.any():
        raise ValueError("The foot is never still near the floor")
    known, frames, height = np.flatnonzero(down), np.arange(len(ankle)), np.zeros(len(ankle))
    for a, b in zip(known, known[1:]):
        if b - a > 1:
            height[a + 1:b] = clear * np.sqrt(np.sin(np.pi * np.arange(1, b - a) / (b - a)))
    rise = max(1, round(fps / 8))   # before the first plant and after the last the foot is only on one side of a step
    for lifted, gap in ((frames < known[0], known[0] - frames), (frames > known[-1], frames - known[-1])):
        height[lifted] = clear * np.sqrt(np.minimum(1, gap[lifted] / rise))
    ankle[:, :2] += np.stack([np.interp(frames, known, move[known, i]) for i in (0, 1)], 1)
    ankle[:, 2] = np.where(down, -low, np.maximum(ankle[:, 2], height - low))
    return ankle, down
