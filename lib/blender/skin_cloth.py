"""Turn a baked cloth simulation into a mesh that ordinary bones can carry. Needs only NumPy.

A game engine plays bones everywhere, while a point cache needs its own importer. `fit` lays a grid
of bones over a sheet of cloth, finds where each one goes on every frame and how much each vertex
follows its neighbours, then reports what was lost in millimetres.

    sheet = fit(points, cols, rows, 37, 19)       # points is (frames, cols * rows, 3), in metres
    sheet["rest"], sheet["weights"], sheet["turn"], sheet["move"], sheet["error_mm"]
"""

import numpy as np

NEAR = 9  # bones each vertex may follow while fitting
KEEP = 6  # and how many it keeps


def nodes(cols, rows, across, down):
    """Vertices that carry a bone, and every vertex's and bone's place on the bone grid."""
    if not (2 <= across <= cols and 2 <= down <= rows):
        raise ValueError("The bone grid must have at least two each way and no more than the cloth")
    i = np.unique(np.round(np.linspace(0, cols - 1, across)).astype(int))
    j = np.unique(np.round(np.linspace(0, rows - 1, down)).astype(int))
    bones = (i[:, None] * rows + j[None]).ravel()
    c, r = np.divmod(np.arange(cols * rows), rows)
    place = np.stack([c / (cols - 1) * (across - 1), r / (rows - 1) * (down - 1)], axis=1)
    return bones, place, place[bones]


def rigid(rest, moved, weight):
    """The turn and move that best carry `rest` (n, 3) to `moved` (frames, n, 3)."""
    weight = weight / weight.sum()
    a = weight @ rest
    b = np.einsum("n,fni->fi", weight, moved)
    spread = np.einsum("ni,fnj->fij", (rest - a) * weight[:, None], moved - b[:, None])
    u, _, vt = np.linalg.svd(spread)
    vt[:, 2] *= np.sign(np.linalg.det(u @ vt))[:, None]
    turn = np.swapaxes(u @ vt, 1, 2)
    return turn, b - turn @ a


def weigh(rest, points, turn, move, near, pull=0.02):
    """How much each vertex follows its near bones: least squares, never negative, adding up to one."""
    out = np.zeros(near.shape)
    for start in range(0, len(near), 512):
        some = near[start:start + 512]
        n = np.arange(start, start + len(some))
        guess = np.einsum("fnkij,nj->fnki", turn[:, some], rest[n]) + move[:, some]
        off = guess - points[:, n][:, :, None]
        gram = np.einsum("fnki,fnli->nkl", off, off)
        size = np.trace(gram, axis1=1, axis2=2)[:, None, None] / gram.shape[1]
        gram = gram + np.eye(gram.shape[1]) * (pull * size + 1e-12)
        live = np.ones(some.shape, bool)
        for _ in range(gram.shape[1]):
            held = np.where(live[:, :, None] & live[:, None, :], gram, 0)
            held = held + np.eye(gram.shape[1]) * np.where(live, 0, 1)[:, :, None]
            w = np.linalg.solve(held, live[..., None].astype(float))[..., 0] * live
            w /= w.sum(1, keepdims=True)
            worst = np.where(live, w, np.inf)
            drop = worst.min(1) < 0
            crowded = ~drop & (live.sum(1) > KEEP)
            drop |= crowded
            if not drop.any():
                break
            live[np.where(drop)[0], worst.argmin(1)[drop]] = False
        out[start:start + len(some)] = w
    return out


def fit(points, cols, rows, across, down, rest_frame=None, passes=4, sample=5):
    points = np.asarray(points, float)
    if points.ndim != 3 or points.shape[1:] != (cols * rows, 3) or not np.isfinite(points).all():
        raise ValueError("Expected finite points shaped (frames, cols * rows, 3)")
    if passes < 1 or sample < 1:
        raise ValueError("Use at least one pass and a sample step of at least one frame")
    rest = points[len(points) // 2 if rest_frame is None else rest_frame]
    bones, place, home = nodes(cols, rows, across, down)
    far = np.abs(place[:, None] - home[None])
    distance = (far ** 2).sum(2)
    near = np.argsort(distance, 1, kind="stable")[:, :min(NEAR, len(bones))]
    turn = np.empty((len(points), len(bones), 3, 3))
    move = np.empty((len(points), len(bones), 3))
    for b in range(len(bones)):
        w = np.exp(-1.2 * distance[:, b])
        s = w > 0.02
        turn[:, b], move[:, b] = rigid(rest[s], points[:, s], w[s])
    # Weights come from every `sample`th frame, but never from fewer than 24 when the clip has them.
    frames = np.arange(0, len(points), min(sample, max(1, len(points) // 24)))
    best = None
    for step in range(passes):
        part = weigh(rest, points[frames], turn[frames], move[frames], near)
        weights = np.zeros((len(rest), len(bones)))
        np.put_along_axis(weights, near, part, 1)
        now = bend(rest, weights, turn, move)
        error = np.linalg.norm(now - points, axis=2) * 1000
        if best is None or error.mean() < best["error_mm"]["mean"]:
            best = dict(rest=rest, bones=bones, weights=weights, turn=turn.copy(), move=move.copy(),
                        error_mm=dict(mean=float(error.mean()), p99=float(np.percentile(error, 99)),
                                      worst=float(error.max())))
        if step == passes - 1:
            break
        for b in range(len(bones)):  # each bone in turn takes up what its neighbours leave over
            s = np.where(weights[:, b] > 0.01)[0]
            if len(s) < 4:
                continue
            w = weights[s, b]
            every = np.where(weights[:, b] > 0)[0]
            old = np.einsum("fij,nj->fni", turn[:, b], rest[every]) + move[:, b][:, None]
            own = np.einsum("fij,nj->fni", turn[:, b], rest[s]) + move[:, b][:, None]
            want = own + (points[:, s] - now[:, s]) / w[None, :, None]
            turn[:, b], move[:, b] = rigid(rest[s], want, w ** 2)
            # Every vertex that follows this bone has moved, including those too light to steer it.
            new = np.einsum("fij,nj->fni", turn[:, b], rest[every]) + move[:, b][:, None]
            now[:, every] += weights[every, b][None, :, None] * (new - old)
    return best


def bend(rest, weights, turn, move):
    """Every vertex on every frame, the way an engine bends a mesh: a weighted mix of its bones."""
    order = np.argsort(-weights, 1)[:, :NEAR]
    share = np.take_along_axis(weights, order, 1)
    out = np.zeros((len(turn), len(rest), 3))
    for k in range(order.shape[1]):
        b = order[:, k]
        out += share[None, :, k, None] * (np.einsum("fnij,nj->fni", turn[:, b], rest) + move[:, b])
    return out
