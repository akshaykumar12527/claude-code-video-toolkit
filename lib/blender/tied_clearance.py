"""Measure how far a tied length needs to bend back when it swings over a shoulder."""

import numpy as np


def bend_weight(height):
    """The root stays still. The last part and the lower tie move as a unit."""
    t = np.clip((0.58 - height) / 1.91, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def envelope(values, radius=4):
    """Smooth over a short time without cutting a corner on the required clearance."""
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all() or x.min() < 0:
        raise ValueError("Supply finite nonnegative samples")
    if type(radius) is not int or radius < 0:
        raise ValueError("Use a nonnegative integer for the smoothing radius")
    if not radius:
        return x.copy()
    # Each output averages a window of maxima. Every maximum covers
    # the original sample, including at the two ends of the clip.
    padded = np.pad(x, radius, mode="edge")
    peaks = np.lib.stride_tricks.sliding_window_view(padded, radius + 1).max(axis=1)
    weights = np.sin(np.linspace(0, np.pi, radius + 3)[1:-1]) ** 2
    return np.maximum(x, np.convolve(peaks, weights / weights.sum(), "valid"))


def _validate(points, triangles):
    v = np.asarray(points, dtype=float)
    t = np.asarray(triangles)
    if v.ndim != 2 or v.shape[1] != 3 or not len(v) or not np.isfinite(v).all():
        raise ValueError("Use a nonempty array of finite 3D points")
    if (
        t.ndim != 2
        or t.shape[1] != 3
        or not len(t)
        or t.dtype.kind not in "ui"
        or t.min() < 0
        or t.max() >= len(v)
    ):
        raise ValueError("Use triangles indexed into the measured vertices")
    return v, t


class Tail:
    """Bound a tied length and its lateral shape key in horizontal slices.

    Use skull half widths. Positive Y runs towards the back, Z rises from eye
    level. Only measure the hanging part, up to 0.06 above the eyes.
    """

    def __init__(self, points, triangles, travel):
        v, tri = _validate(points, triangles)
        dx = np.asarray(travel, dtype=float)
        if dx.shape != (len(v),) or not np.isfinite(dx).all():
            raise ValueError("Supply one finite lateral change per vertex")
        height = v[tri, 2]
        low, high = height.min(1), height.max(1)
        if np.min(low) >= 0.06:
            raise ValueError("The hanging length must reach the level of the eyes")
        rows = []
        for top in np.arange(0.06, np.min(low) - 0.07, -0.07):
            bottom = top - 0.07
            corners = tri[(high >= bottom) & (low <= top)]
            if not len(corners):
                continue
            x, y, z = v[corners.ravel()].T
            weight = float(bend_weight(z.max()))
            if weight <= 0.001:
                raise ValueError("A triangle spans the fixed and moving parts of the length")
            shift = dx[corners]
            # Every corner of a crossing triangle counts, even when the slice
            # contains none of the triangle's vertices.
            rows.append((bottom, top, x.min(), x.max(), y.min(), weight, shift.min(), shift.max()))
        self.slices = np.asarray(rows)

    def required(self, body, triangles, swing, gap=0.035):
        """Depth of one backward bend needed for this pose. Recheck the fitted mesh."""
        v, tri = _validate(body, triangles)
        if not np.isfinite(swing) or not np.isfinite(gap) or gap < 0:
            raise ValueError("Use finite motion and a nonnegative gap")
        lo, hi, x0, x1, y0, weight, dl, dh = self.slices.T
        x0 = x0 + np.minimum(dl * swing, dh * swing)
        x1 = x1 + np.maximum(dl * swing, dh * swing)
        limit = y0.min() - gap
        # First reject triangles entirely forward of the nearest slice.
        near = tri[(v[:, 1] >= limit)[tri].any(1)]
        if not len(near):
            return 0.0
        box = v[near]
        left, _, bottom = box.min(axis=1).T
        right, back, top = box.max(axis=1).T
        margin = 0.012
        answer = 0.0
        for a, b, l, r, y, w in zip(lo, hi, x0, x1, y0, weight):
            mask = (
                (left <= r + margin) & (right >= l - margin) & (top >= a - margin) & (bottom <= b + margin)
            )
            if np.any(mask):
                answer = max(answer, (back[mask].max() + gap - y) / w)
        return float(answer)
