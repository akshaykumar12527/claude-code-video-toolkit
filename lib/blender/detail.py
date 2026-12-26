"""Frame a still detail on an existing orthographic camera."""

from contextlib import contextmanager
from math import isclose


@contextmanager
def ortho_detail(scene, box, scale=1):
    """Render a pixel window with the same view. Restore camera and frame on exit.

    box is (left, top, width, height) in the original full-resolution frame.
    Negative origins include space beyond the frame. Use a static camera and
    square pixels. Render the current frame inside the context.
    """
    left, top, width, height = box
    if not all(type(n) is int for n in (left, top, width, height, scale)) or min(width, height, scale) < 1:
        raise ValueError("use integer coordinates, positive dimensions and a positive integer scale")
    r = scene.render
    if (r.use_border or r.resolution_percentage != 100
            or r.pixel_aspect_x != r.pixel_aspect_y):
        raise ValueError("use square pixels, 100% resolution and no render border")
    if not scene.camera or scene.camera.type != "CAMERA" or scene.camera.data.type != "ORTHO":
        raise ValueError("select an orthographic scene camera")
    cam = scene.camera.data
    w, h = r.resolution_x, r.resolution_y
    span, sx, sy, fit = cam.ortho_scale, cam.shift_x, cam.shift_y, cam.sensor_fit
    extent = max(w, h) if fit == "AUTO" else (w if fit == "HORIZONTAL" else h)
    # Horizontal fit gives all three output properties the same unit, one window width.
    target = (span * width / extent,
              (sx * extent + left + (width - w) / 2) / width,
              (sy * extent - top + (h - height) / 2) / width)
    size = width * scale, height * scale
    try:
        r.resolution_x, r.resolution_y = size
        cam.sensor_fit = "HORIZONTAL"
        cam.ortho_scale, cam.shift_x, cam.shift_y = target
        actual = cam.ortho_scale, cam.shift_x, cam.shift_y
        if ((r.resolution_x, r.resolution_y) != size
                or not all(isclose(a, b, rel_tol=1e-6) for a, b in zip(actual, target))):
            raise ValueError("requested window exceeds Blender property limits")
        yield
    finally:
        r.resolution_x, r.resolution_y = w, h
        cam.ortho_scale, cam.shift_x, cam.shift_y, cam.sensor_fit = span, sx, sy, fit
