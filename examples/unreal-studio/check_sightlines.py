"""Measure blocking along a finite sightline in a shared 3D coordinate space."""

import math
import numpy as np


def clearance(viewers, blockers, targets, radius):
    """Signed distance from each segment to a spherical stand-in, one row per frame."""
    rows = [np.asarray(track, dtype=float) for track in (viewers, blockers, targets)]
    eye, centre, point = rows
    if (
        eye.ndim != 2
        or eye.shape[1] != 3
        or not len(eye)
        or any(v.shape != eye.shape or not np.isfinite(v).all() for v in rows)
    ):
        raise ValueError(
            "Expected three matching nonempty tracks of finite XYZ positions"
        )
    if type(radius) not in (int, float) or not math.isfinite(radius) or radius <= 0:
        raise ValueError("Expected a positive finite radius")

    def length(x):
        return np.linalg.norm(x, axis=1)

    with np.errstate(over="raise", invalid="raise", divide="raise"):
        ray = point - eye
        distance = length(ray)
        if np.any(distance == 0):
            raise ValueError("Coincident viewer and target")
        if np.any(length(centre - eye) <= radius) or np.any(
            length(centre - point) <= radius
        ):
            raise ValueError("Viewer or target inside the stand-in")
        unit = ray / distance[:, None]
        along = np.clip(np.sum((centre - eye) * unit, axis=1), 0, distance)
        nearest = eye + unit * along[:, None]
        return length(centre - nearest) - radius


def check_beat(viewers, blockers, targets, radius, *, hidden, margin):
    """Require the indicated side of the silhouette for the entire supplied beat."""
    if (
        type(hidden) is not bool
        or type(margin) not in (int, float)
        or not math.isfinite(margin)
        or margin <= 0
    ):
        raise ValueError("Expected a boolean and a positive finite margin")
    gaps = clearance(viewers, blockers, targets, radius)
    signed = -gaps if hidden else gaps
    worst = int(signed.argmin())
    if signed[worst] < margin:
        raise ValueError(
            f"Check sightline at relative frame {worst}, margin {signed[worst]:.4f}"
        )
    return dict(
        frames=len(gaps), minimum_margin=float(signed[worst]), relative_frame=worst
    )
