"""Frame portrait comparisons and place artwork with a Blender perspective camera."""

from __future__ import annotations

from numbers import Real

import numpy as np


def _perspective(projection, clip):
    p, clip = np.asarray(projection, dtype=float), np.asarray(clip, dtype=float)
    if clip.shape != (2,) or not np.isfinite(clip).all() or not 0 < clip[0] < clip[1]:
        raise ValueError("Supply increasing, positive clipping distances")
    if (
        p.shape != (4, 4)
        or not np.isfinite(p).all()
        or not np.array_equal(p[3], [0, 0, -1, 0])
        or np.any(p[:2, 3] != 0)
        or min(p[0, 0], p[1, 1]) <= 0
    ):
        raise ValueError("Use a Blender perspective projection without the view transform")
    return p, clip


def _check_depth(d, clip):
    if not np.isfinite(d).all() or d.min() < clip[0] or d.max() > clip[1]:
        raise ValueError("Keep every point between the near and far planes")


def camera_points(uv, depth, projection, *, clip):
    """Place artwork at specified depths and full frame coordinates in camera space.

    The (N, 2) coordinates run from (0, 0) at bottom left to (1, 1) at top
    right and can extend outside the frame. Depth is one distance or an (N,)
    array measured along the camera's negative Z axis. Supply the Blender
    perspective matrix and (clip_start, clip_end). Return (N, 3) camera points.
    """
    p, clip = _perspective(projection, clip)
    uv, depth = np.asarray(uv, dtype=float), np.asarray(depth, dtype=float)
    if uv.ndim != 2 or not len(uv) or uv.shape[1] != 2 or not np.isfinite(uv).all():
        raise ValueError("Supply one or more finite frame coordinates as pairs")
    if depth.ndim == 0:
        depth = np.full(len(uv), depth)
    if depth.shape != (len(uv),):
        raise ValueError("Supply a single depth or one per point")
    _check_depth(depth, clip)
    # The perspective divide subtracts the lens shift from the projected X and Y.
    try:
        xy = np.linalg.solve(p[:2, :2], (uv * 2 - 1 + p[:2, 2]).T).T * depth[:, None]
    except np.linalg.LinAlgError as error:
        raise ValueError("The projection cannot resolve both frame axes") from error
    if not np.isfinite(xy).all():
        raise ValueError("The camera coordinates overflowed")
    return np.column_stack((xy, -depth))


def wave_weights(phase):
    """Four relative shape weights for one phase in radians. Allow values from -2 to 1."""
    if not isinstance(phase, Real) or isinstance(phase, bool):
        raise ValueError("Supply a finite angle in radians")
    try:
        phase = float(phase)
    except OverflowError as error:
        raise ValueError("Supply a representable angle") from error
    if not np.isfinite(phase):
        raise ValueError("Supply a finite angle in radians")
    s, c = np.sin(phase), np.cos(phase)
    return np.array([s, c - 1, np.clip(2 * s * c, -1, 1), -2 * s * s])


def wave_shapes(centre, sine, cosine, projection, *, clip):
    """Move artwork in frame coordinates and depth using four relative shapes.

    Each (N, 3) input has columns u, v and depth, in camera_points units.
    The target is centre + sine * sin(phase) + cosine * cos(phase).
    Return the camera points at zero phase (N, 3) and four displacements
    (4, N, 3) in camera space. Add each displacement to the base for a
    relative key and animate its value with the corresponding wave_weights
    entry. Keep the camera projection constant across the cycle.
    """
    p, clip = _perspective(projection, clip)
    centre, sine, cosine = (np.asarray(a, dtype=float) for a in (centre, sine, cosine))
    if (
        centre.ndim != 2
        or not len(centre)
        or centre.shape[1] != 3
        or any(a.shape != centre.shape or not np.isfinite(a).all() for a in (centre, sine, cosine))
    ):
        raise ValueError("Supply three matching arrays of finite frame coordinates and depth")
    d, ds, dc = (a[:, 2:] for a in (centre, sine, cosine))
    radius = np.hypot(ds, dc)
    _check_depth(d - radius, clip)
    _check_depth(d + radius, clip)

    # In perspective the ray and its depth both oscillate. Their product
    # contains sin and cos at twice the frequency as well as the original.
    start = centre + cosine
    base = camera_points(start[:, :2], start[:, 2], p, clip=clip)
    xy = np.vstack((centre[:, :2] * 2 - 1 + p[:2, 2], sine[:, :2] * 2, cosine[:, :2] * 2))
    rays = np.linalg.solve(p[:2, :2], xy.T).T
    ray, rs, rc = np.split(np.column_stack((rays, np.zeros(len(rays)))), 3)
    ray[:, 2] = -1
    delta = np.stack(
        (ray * ds + rs * d, ray * dc + rc * d, (rs * dc + rc * ds) / 2, (rc * dc - rs * ds) / 2)
    )
    if not np.isfinite(delta).all():
        raise ValueError("The displacements overflowed")
    return base, delta


def frame_bounds(points, projection, *, clip):
    """Project (N, 3) camera points and return left, bottom, right, top.

    Use the same perspective projection and clipping distances as camera_points.
    Bounds are fractions of the full frame. Values outside [0, 1] show overscan.
    A point outside the clipping planes raises ValueError.
    """
    p, clip = _perspective(projection, clip)
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or not len(points) or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("Supply one or more finite camera points as triples")
    depth = -points[:, 2]
    _check_depth(depth, clip)
    uv = 0.5 * (1 + (points @ p[:2, :3].T) / depth[:, None])
    if not np.isfinite(uv).all():
        raise ValueError("The frame coordinates overflowed")
    return tuple(map(float, (*uv.min(axis=0), *uv.max(axis=0))))


def _projection(points, centre, projection, clip, margin):
    points = np.asarray(points, dtype=float)
    centre = np.asarray(centre, dtype=float)
    p, clip = _perspective(projection, clip)
    if points.ndim != 2 or not len(points) or points.shape[1] != 3 or centre.shape != (3,):
        raise ValueError("Supply world coordinates and one target")
    if not all(np.isfinite(a).all() for a in (points, centre)):
        raise ValueError("Use finite coordinates and camera parameters")
    if not isinstance(margin, Real) or isinstance(margin, bool) or not 0 <= margin < 0.5:
        raise ValueError("Use a margin from zero to less than half the frame")
    limit = 1 - 2 * margin
    if np.max(np.abs(p[:2, 2])) >= limit:
        raise ValueError("The lens shift puts the target outside the requested margin")

    # For depth d and local coordinates x and y, image X is
    # (p00*x + p01*y) / d - p02. Each edge gives a lower bound on d.
    sides = np.vstack((p[:2, :3], -p[:2, :3]))
    slopes = sides[:, :2] / (limit + sides[:, 2, None])
    return points - centre, slopes, clip


def common_distance(points, centre, rotations, projection, *, clip, margin=0.045):
    """Minimum distance to fit every point under every view, including near and far clipping.

    Supply world points (N, 3), one target (3,), camera-to-world rotations (K, 3, 3)
    and one Blender perspective matrix from calc_matrix_camera. Use the same camera's
    (clip_start, clip_end). The margin is a fraction of each full image dimension on
    each side. Position the camera at centre + distance * rotation[:, 2].
    """
    return _bounds(points, centre, rotations, projection, clip, margin)[0]


def comparison_range(samples, centre, projection, *, clip, margin=0.045):
    """Fit multiple takes at a fixed target, one pose and its camera angles at a time.

    Yield (world points, camera-to-world rotations) for each pose. Shapes
    are (N, 3) and (K, 3, 3) as in common_distance. Each pose needs only
    the views that show it. Both counts can change between poses.

    Return the inclusive range of distances shared by all the samples.
    Pick a distance once, before rendering any of the takes.
    """
    lower, upper = 0.0, np.inf
    for points, rotations in samples:
        near, far = _bounds(points, centre, rotations, projection, clip, margin)
        lower, upper = max(lower, near), min(upper, far)
        if lower > upper:
            raise ValueError("No common camera distance fits the whole comparison")
    if lower == 0:
        raise ValueError("Supply at least one pose and its views")
    return lower, upper


def _bounds(points, centre, rotations, projection, clip, margin):
    rotations = np.asarray(rotations, dtype=float)
    if rotations.ndim != 3 or not len(rotations) or rotations.shape[1:] != (3, 3):
        raise ValueError("Supply one or more 3 by 3 camera rotations")
    if not np.isfinite(rotations).all():
        raise ValueError("Use finite camera rotations")
    if not np.allclose(rotations.transpose(0, 2, 1) @ rotations, np.eye(3), rtol=0, atol=2e-6) or np.any(
        np.linalg.det(rotations) <= 0
    ):
        raise ValueError("Remove scale, reflections and shear from camera rotations")
    relative, slopes, (near, far) = _projection(points, centre, projection, clip, margin)
    lower, upper = near, far
    for rotation in rotations:
        local = relative @ rotation
        z = local[:, 2]
        lower = max(lower, z.max() + near)
        upper = min(upper, z.min() + far)
        for slope in slopes:
            lower = max(lower, (local[:, :2] @ slope + z).max())
    if not np.isfinite(lower) or lower > upper:
        raise ValueError("No common camera distance fits within the clipping range")
    return float(lower), float(upper)


def orbit_distance(points, centre, projection, *, clip, margin=0.045):
    """Fit every rotation about one target, including intermediate and rolled views.

    Inputs match common_distance with the rotations omitted. The target stays fixed.
    Rotate the camera about it, taking the camera's positive Z axis as the direction
    from target to camera. The result can leave extra space for a limited turn.
    """
    relative, slopes, (near, far) = _projection(points, centre, projection, clip, margin)
    radius = np.max(np.hypot.reduce(relative, axis=1))
    # Each edge requires distance >= slope_x*x + slope_y*y + z.
    # A full rotation can align the furthest point with any one of these normals.
    length = np.hypot(1.0, np.hypot(slopes[:, 0], slopes[:, 1]))
    lower = max(radius + near, radius * length.max())
    if not np.isfinite(lower) or lower > far - radius:
        raise ValueError("No orbit fits within the clipping range")
    return float(lower)


def smooth_targets(targets):
    """Filter one uninterrupted camera path with a centred seven-sample triangle.

    Supply world positions in time order at equal intervals. Repeat the end
    positions for the three missing samples on either side. Use this offline,
    before fitting the camera distance. The endpoints can move too.
    """
    targets = np.asarray(targets, dtype=float)
    if targets.ndim != 2 or not len(targets) or targets.shape[1] != 3 or not np.isfinite(targets).all():
        raise ValueError("Supply a finite sequence of camera targets with three coordinates each")
    padded = np.pad(targets, ((3, 3), (0, 0)), mode="edge")
    weights = np.array([1, 2, 3, 4, 3, 2, 1]) / 16
    return np.column_stack([np.convolve(axis, weights, mode="valid") for axis in padded.T])


def tracking_range(clouds, targets, rotation, projection, *, clip, margin=0.045):
    """Return the inclusive distance range for a tracking camera with fixed orientation.

    Pair each world point cloud (N, 3) with its target (3,) in order. The
    number of points can change. Both sequences can be iterators. Pass one
    camera-to-world rotation (3, 3), keeping the lens and clipping planes
    fixed. As in common_distance, the target itself must stay in the shot.
    """
    rotation = np.asarray(rotation, dtype=float)
    minimum, maximum = 0.0, np.inf
    for points, target in zip(clouds, targets, strict=True):
        near, far = _bounds(points, target, [rotation], projection, clip, margin)
        minimum, maximum = max(minimum, near), min(maximum, far)
        if minimum > maximum:
            raise ValueError("No fixed distance fits the whole camera track within the clipping range")
    if minimum == 0:
        raise ValueError("Supply at least one pose and target")
    return float(minimum), float(maximum)
