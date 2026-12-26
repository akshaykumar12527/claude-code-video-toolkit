"""Read the fitted shoulders in each pose of the finished animation."""

from __future__ import annotations

import bpy
import numpy as np

from mathutils import Vector

from hair_base import coords, put
from hair_drape import spring
from hair_fit import ease


def cloud(g, frames):
    """Sweep the collar and shoulders through a turn, in skull half widths."""
    sc = bpy.context.scene
    current, sub = sc.frame_current, sc.frame_subframe
    out = []
    try:
        for i in frames:
            if i is not None:
                sc.frame_set(i)
            ev = bpy.context.evaluated_depsgraph_get()
            mesh = g.body.evaluated_get(ev)
            if len(mesh.data.vertices) != len(g.mask):
                raise ValueError("Measure the original body without topology changes")
            m = np.asarray(g.person.head.matrix_world.inverted() @ mesh.matrix_world)
            points = coords(mesh.data.vertices) @ m[:3, :3].T + m[:3, 3]
            v = g.frame.local(points * g.size - g.shift)
            x, y, z = ((v - np.array([0, g.skull.centre[1], 0])) / g.width).T
            select = (np.abs(x) < 2.5) & (z < 0.6) & (z > -3.1) & (~g.mask)
            out.append(np.column_stack([x[select], y[select], z[select]]))
    finally:
        sc.frame_set(current, subframe=sub)
    return out


def _key_motion(key, frames, values, loop):
    if loop:
        frames = range(frames.start - 1, frames.stop + 1)
        values = np.r_[values[-1], values, values[0]]
    for frame, value in zip(frames, values, strict=True):
        key.value = float(value)
        if not key.keyframe_insert("value", frame=frame):
            raise ValueError(f"Could not key {key.name}")
    if loop:
        # Keep identical half frames on both sides of the boundary, even
        # with automatic Bezier handles or a different user preference.
        from kit import fcurves

        path = key.path_from_id("value")
        for curve in fcurves(key.id_data):
            if curve.data_path == path:
                for pt in curve.keyframe_points:
                    pt.interpolation = "LINEAR"
                curve.update()
                return
        raise ValueError(f"Could not find keys for {key.name}")


def sway(g, first, last, *, loop=False):
    """Read the finished turn and key a single horizontal bend, strongest at the free ends."""
    if not g.loose:
        return []
    sc = bpy.context.scene
    current, sub = sc.frame_current, sc.frame_subframe
    frames = range(first, last + 1)
    tip = Vector(g.tip)
    points = []
    axes = []
    head = g.person.head
    try:
        for i in frames:
            sc.frame_set(i)
            points.append((head.matrix_world @ tip)[:])
            axes.append((head.matrix_world.to_3x3() @ Vector(g.frame.axes[0])).normalized()[:])
    finally:
        sc.frame_set(current, subframe=sub)
    diff = spring(np.array(points), sc.render.fps / sc.render.fps_base, loop=loop)
    metres = g.frame.scale * g.width
    cap = 0.28 * metres
    values = np.tanh(np.sum(diff * np.asarray(axes), 1) / cap)
    # A two-sided shape key keeps both sides of the lower band with the braid.
    clearance = getattr(g, "clearance", None)
    if clearance:
        if len(clearance.poses) != len(values):
            raise ValueError("Use the same frames for measuring clearance and moving the hair")
        curves, margin = clearance.changes()
    for obj in g.loose:
        data = coords(obj.data.vertices)
        local = g.frame.local(data * g.size - g.shift)
        height = local[:, 2] / g.width
        # The weight reaches one before the lower tie.
        weights = ease((0.70 - height) / 2.30)
        if clearance:
            back = (local[:, 1] - g.skull.centre[1]) / g.width
            # Keep the jaw-length locks still. Only the free ends need extra room.
            free = ease((back - 0.86) / 0.51)
            weights *= free
            along = free[:, None] * metres / g.size * g.frame.axes[1]
            data = data + along * np.interp(height, clearance.depth, margin)[:, None]
            put(obj.data.vertices, data)
        obj.shape_key_add(name="Basis", from_mix=False)
        key = obj.shape_key_add(name="Follow through", from_mix=False)
        key.slider_min = -1.0
        put(key.data, data + (cap / g.size) * weights[:, None] * g.frame.axes[0])
        _key_motion(key, frames, values, loop)
        if clearance:
            for i, (coeff, profile) in enumerate(curves):
                key = obj.shape_key_add(name=f"Shoulder {i + 1}", from_mix=False)
                key.slider_min = -1.0
                put(key.data, data + along * np.interp(height, clearance.depth, profile)[:, None])
                _key_motion(key, frames, coeff, loop)
    sc.frame_set(current, subframe=sub)
    return (values * cap).tolist()
