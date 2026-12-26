"""Measure clearance in a sequence of fitted shoulder poses, in skull half widths."""

from __future__ import annotations

import math
import numpy as np


def _points(data):
    points = np.asarray(data, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not len(points) or not np.isfinite(points).all():
        raise ValueError("Expected finite coordinates in a nonempty array with three columns")
    return points


def hem(samples):
    """Estimate a hem from all poses stacked together.

    Return absolute azimuths in radians from the forehead, and a smoothed
    estimate of the highest clothing at each azimuth. Leave room inside
    the ring for the ears. Add clearance and check the actual mesh.
    """
    x, y, z = _points(samples).T
    r = np.hypot(x, y)
    angle = np.arctan2(np.abs(x), -y)
    az = np.linspace(0.78, np.pi, 49)
    front = (angle > 0.91) & (angle < 1.46) & (r > 1.17)
    band = (front | (r > 1.426) | ((y > 0.74) & (r > 1.19))) & (r < 1.92) & (z < 0.22)
    a, h = angle[band], z[band]
    top = np.array([np.max(h[np.abs(a - q) < 0.133], initial=-1.42) for q in az])
    for _ in range(3):
        top = (np.r_[top[0], top[:-1]] + 2 * top + np.r_[top[1:], top[-1]]) * 0.25
    return az, top


class Clearance:
    """Depth to clear the back when loose hair moves across the shoulders.

    Pass a sequence of upper body point clouds, one per animation frame.
    Each array has three columns in a frame that moves with the head. X
    runs between the ears. Y increases towards the back. Z runs upwards
    from eye level. Use the horizontal centre of the fitted skull and
    measure in units of its half width. Exclude the crown.

    Build one rounded vertical profile per pose. The head turn changes the depth most
    near the ends. Represent that change with a few keyed displacements.
    """

    def __init__(self, poses):
        self.depth = depth = np.arange(-3.17, 0.88, 0.04)
        delta = depth[:, None] - depth[None, :]
        upper = np.maximum(0.0, np.abs(delta - 0.058) - 0.104)
        penalty = 0.95 * upper + 0.77 * upper**2
        lines = []
        for samples in poses:
            x, y, z = _points(samples).T
            band = (np.abs(x) < 1.86) & (y > 0.45) & (z >= depth[0]) & (z <= depth[-1])
            which = np.round((z[band] - depth[0]) / 0.04).astype(int).clip(0, len(depth) - 1)
            raw = np.full(len(depth), 1.025)
            np.maximum.at(raw, which, y[band])
            profile = np.max(raw[None, :] - penalty, 1)
            for _ in range(6):
                profile[1:-1] = 0.5 * profile[1:-1] + 0.25 * (profile[:-2] + profile[2:])
            lines.append(np.maximum(profile, raw))
        if not lines:
            raise ValueError("Supply at least one pose")
        self.poses = np.asarray(lines)
        self.room = self.poses.max(axis=0)
        # Keep the first part of the bend fixed through the turn.
        t = np.clip((-depth - 0.63) / 0.72, 0.0, 1.0)
        self.release = t * t * (3.0 - 2.0 * t)

    def changes(self, tol=0.014, limit=4):
        """Return pairs of frame coefficients and height profiles, plus a safety margin.

        Start at room plus margin. Add each coefficient times its profile.
        The approximation stays at or beyond the measured depth in each bin.
        This bound applies at those samples only. Test the final swept surfaces.
        """
        if not isinstance(limit, (int, np.integer)) or isinstance(limit, bool) or limit < 0:
            raise ValueError("Use a nonnegative integer for the number of shapes")
        if not np.isfinite(tol) or tol < 0:
            raise ValueError("Use a finite nonnegative tolerance")
        travel = (self.poses - self.room) * self.release
        u, d, q = np.linalg.svd(travel, full_matrices=False)
        basis = []
        residual = travel.copy()
        for column, sigma, row in zip(u.T, d, q):
            if np.max(np.abs(residual)) <= tol or len(basis) >= limit:
                break
            scale = np.max(np.abs(column))
            curve = row * (sigma * scale)
            coeff = column / scale
            basis.append((coeff, curve))
            residual -= np.outer(coeff, curve)
        # Truncation can err in either direction. Cover the largest shortfall in each bin.
        return basis, np.max(residual, axis=0).clip(min=0.0)


def spring(points, fps, period=0.49, damping=0.62, *, loop=False):
    """Lag of a mass about a moving target, with relative velocity in the damper.

    For a loop pass the target positions of one complete cycle. Omit the
    repeated first sample. The mass has the same position and velocity at
    the end of one cycle as at the start of the next. Otherwise start at rest.
    """
    points = _points(points)
    if not (math.isfinite(fps) and fps > 0 and math.isfinite(period) and period > 0 and 0 <= damping <= 2):
        raise ValueError("Use a positive rate and period, with damping between zero and two")
    if fps * period < 0.01:
        raise ValueError("The period is too short for the sample rate")
    if type(loop) is not bool or (loop and damping == 0):
        raise ValueError("Set loop to a boolean and use positive damping for a loop")
    w = math.tau / period
    if not math.isfinite(w * w) or not math.isfinite(1.0 / fps):
        raise ValueError("Use a representable period and frame rate")
    steps = max(8, math.ceil(8 * w / fps))
    dt = 1 / (fps * steps)
    if not 0 < dt or (loop and w * dt < 1e-10):
        raise ValueError("Choose a better resolved frame rate and period")

    def trace(pos, speed, previous):
        result = []
        for i, point in enumerate(points):
            old = points[i - 1] if loop or i else points[0]
            for sub in range(steps):
                aim = old + (point - old) * ((sub + 1) / steps)
                velocity = (aim - previous) / dt
                previous = aim
                accel = w * w * (aim - pos) - 2 * damping * w * (speed - velocity)
                speed += dt * accel
                pos += dt * speed
            result.append(pos - point)
        return np.asarray(result), pos, speed

    if not loop:
        return trace(points[0].copy(), np.zeros(3), points[0])[0]

    # The state is position and speed / w on each axis. A cycle maps it
    # to M @ state + b. Find the fixed point, then run one cycle from it.
    points = points - points[-1]
    h = w * dt
    decay = 1 - 2 * damping * h
    step = np.array([[1 - h * h, h * decay], [-h, decay]])
    system = np.eye(2) - np.linalg.matrix_power(step, steps * len(points))
    if np.linalg.svd(system, compute_uv=False)[-1] < 1e-8:
        raise ValueError("Choose a better resolved period and damping for the loop")
    _, pos, speed = trace(np.zeros(3), np.zeros(3), points[-1])
    start = np.linalg.solve(system, np.stack((pos, speed / w)))
    lag, end, velocity = trace(start[0].copy(), start[1] * w, points[-1])
    if not np.isfinite(lag).all() or not np.allclose(start, [end, velocity / w], rtol=1e-8, atol=1e-10):
        raise ValueError("Could not close the spring motion")
    return lag
