"""Smooth abrupt changes from the neck to the torso over a strip measured on the surface."""

from __future__ import annotations

import heapq
import numpy as np


def _strip(points, edges, neck, width):
    """Distance to a fast change of neck weight along mesh edges."""
    a, b = edges.T
    length = np.linalg.norm(points[a] - points[b], axis=1)
    jump = np.abs(neck[a] - neck[b])
    seeds = (jump > 0.04) & (jump > length / width)
    starts = np.unique(edges[seeds])
    # Distance along the mesh keeps the inside of a sleeve off the chest.
    dist = np.full(len(points), np.inf)
    dist[starts] = 0.0
    close = np.max(points[starts], 0) if len(starts) else None
    if close is not None:
        low = np.min(points[starts], 0) - width
        near = ((points >= low) & (points <= close + width)).all(1)
        use = near[a] & near[b]
        near_edges = [[] for _ in range(len(points))]
        for (u, v), d in zip(edges[use].tolist(), length[use].tolist()):
            near_edges[u].append((v, d))
            near_edges[v].append((u, d))
        queue = [(0.0, i) for i in starts.tolist()]
        while queue:
            s, i = heapq.heappop(queue)
            if s > dist[i]:
                continue
            for j, d in near_edges[i]:
                t = s + d
                if t < width and t < dist[j]:
                    dist[j] = t
                    heapq.heappush(queue, (t, j))
    return dist < width


def _check_boundary(edges, region):
    # A strip that covers an entire component has no fixed weights on its
    # rim. Its graph Laplacian would be singular, even on a closed mesh.
    neighbours = {}
    stack = []
    for a, b in edges[region[edges].any(1)].tolist():
        if region[a] and region[b]:
            neighbours.setdefault(a, []).append(b)
            neighbours.setdefault(b, []).append(a)
        else:
            stack.append(a if region[a] else b)
    remaining = region.copy()
    while stack:
        i = stack.pop()
        if remaining[i]:
            remaining[i] = False
            stack.extend(neighbours.get(i, ()))
    if remaining.any():
        raise ValueError("Collar strip covers a whole component. Reduce the width or pin more vertices.")


def _smooth(points, edges, values, region):
    target = np.flatnonzero(region)
    if not len(target):
        return values.copy()
    _check_boundary(edges, region)
    idx = np.full(len(region), -1)
    idx[target] = np.arange(len(target))
    a, b = edges[region[edges].any(1)].T
    i, j = np.r_[a, b], np.r_[b, a]
    use = region[i]
    i, j = i[use], j[use]
    length = np.linalg.norm(points[i] - points[j], axis=1)
    # A jump on a short edge shows up first. Give short edges more
    # influence and cap the contribution of points under a millimetre apart.
    weight = (np.maximum(length, 0.0010) / 0.005) ** -1.6
    channels = np.flatnonzero(values[np.r_[target, j]].max(0) > 0)
    out = values.copy()
    if not len(channels):
        return out

    def add(x, weights):
        return np.column_stack([np.bincount(x, weights=col, minlength=len(target)) for col in weights.T])

    row = idx[i]
    degree = np.bincount(row, weights=weight, minlength=len(target))
    interior = region[j]
    col = idx[j[interior]]
    row0 = row[interior]
    scale = weight[interior, None]

    def apply(x):
        return degree[:, None] * x - add(row0, x[col] * scale)

    x = values[target][:, channels]
    fixed = ~interior
    rhs = add(row[fixed], weight[fixed, None] * values[j[fixed]][:, channels])
    residual = rhs - apply(x)
    direction = residual / degree[:, None]
    rho = np.sum(direction * residual)
    for _ in range(1200):
        if rho < 1e-14:
            break
        change = apply(direction)
        den = np.sum(direction * change)
        if not den > 0:
            raise ValueError("Invalid collar boundary")
        step = rho / den
        x += step * direction
        residual -= step * change
        preconditioned = residual / degree[:, None]
        new = np.sum(preconditioned * residual)
        direction = preconditioned + (new / rho) * direction
        rho = new
    else:
        raise ValueError("collar did not converge")
    x = np.clip(x, 0.0, 1.0)
    if not np.all(x.sum(1) > 0):
        raise ValueError("Missing boundary weights")
    out[target] = 0.0
    out[np.ix_(target, channels)] = x / x.sum(1, keepdims=True)
    return out


def repair(co, edges, w, neck, width=0.062, protected=None):
    """Return a new weight matrix and mask for an abrupt neck transition.

    Use a welded mesh in metres, its undirected edges and one column per
    deform bone. The neck column is an integer index. Fixed points under
    the face, hair or a prop can be supplied as a Boolean vertex mask.
    Width is distance from each side of a jump, measured along the mesh.
    """
    co = np.asarray(co, dtype=float)
    w = np.asarray(w, dtype=float)
    edges = np.asarray(edges)
    if co.ndim != 2 or co.shape[1] != 3 or not len(co) or not np.isfinite(co).all():
        raise ValueError("Expected finite rest coordinates (N, 3)")
    if edges.ndim != 2 or edges.shape[1] != 2 or not np.issubdtype(edges.dtype, np.integer):
        raise ValueError("Expected edge pairs of vertex indices")
    if np.any(edges < 0) or np.any(edges >= len(co)) or np.any(edges[:, 0] == edges[:, 1]):
        raise ValueError("Invalid edge indices")
    if (
        w.ndim != 2
        or len(w) != len(co)
        or not np.all((0 <= w) & (w <= 1))
        or np.any(np.abs(w.sum(1) - 1.0) > 0.0001)
    ):
        raise ValueError("Check each vertex has a full set of normalised bone weights")
    if (
        isinstance(neck, (bool, np.bool_))
        or not isinstance(neck, (int, np.integer))
        or not 0 <= neck < w.shape[1]
    ):
        raise ValueError("Invalid neck column")
    if not np.isfinite(width) or width <= 0:
        raise ValueError("Use a positive strip width in metres")
    use = _strip(co, edges, w[:, neck], width)
    if protected is not None:
        protected = np.asarray(protected)
        if protected.dtype != bool or protected.shape != use.shape:
            raise ValueError("Expected one Boolean per vertex in the protected mask")
        use &= ~protected
    return _smooth(co, edges, w, use), use


def adjust(p, protected, width=0.062):
    """Apply the strip to a private copy of a fitted Blender character.

    Invoke in Object Mode. Pass a Boolean mask of rigid landmarks to keep.
    The method replaces only weights on the rig's bones, leaving masks intact.
    """
    body = p.body
    if body.mode != "OBJECT" or body.data.users != 1:
        raise ValueError("Use Object Mode and an unshared character mesh")
    groups = [
        g for g in body.vertex_groups if g.name in p.rig.data.bones and p.rig.data.bones[g.name].use_deform
    ]
    if not any(g.name == "neck" for g in groups):
        raise ValueError("Missing neck group")
    cols = {g.index: i for i, g in enumerate(groups)}
    neck = cols[body.vertex_groups["neck"].index]
    verts = body.data.vertices
    weights = np.zeros((len(verts), len(groups)))
    for v in verts:
        for m in v.groups:
            if m.group in cols:
                weights[v.index, cols[m.group]] = m.weight
    co = np.array([v.co[:] for v in verts])
    edges = np.array([e.vertices[:] for e in body.data.edges], dtype=np.int64).reshape(-1, 2)
    fixed, region = repair(co, edges, weights, neck, width=width, protected=protected)
    indices = np.flatnonzero(region).tolist()
    if not indices:
        return 0
    for g in groups:
        g.remove(indices)
    for i in indices:
        for k in np.flatnonzero(fixed[i]):
            groups[k].add([i], float(fixed[i, k]), "REPLACE")
    return len(indices)
