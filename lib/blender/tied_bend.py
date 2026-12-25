"""Add one shared backward bend to the loose pieces of a fitted braid or ponytail."""

from __future__ import annotations

import bpy
import numpy as np
from hair_base import coords, put
from tied_clearance import Tail, bend_weight, envelope


def _local(g, xyz):
    origin = np.array([0, g.skull.centre[1], 0])
    return (g.frame.local(xyz * g.size - g.shift) - origin) / g.width


def _triangles(geo):
    indices = np.empty(3 * len(geo.loop_triangles), np.int32)
    geo.loop_triangles.foreach_get("vertices", indices)
    return indices.reshape(-1, 3)


def _section(g, first):
    meshes, triangles, travel = [], [], []
    offset = 0
    for ob in g.loose:
        geo = ob.data
        keys = geo.shape_keys
        if not keys or list(keys.key_blocks.keys()) != ["Basis", "Follow through"] or geo.users != 1:
            raise ValueError("Measure the original tied length and its lateral swing")
        act = keys.animation_data
        if not act or not act.action or act.use_nla and len(act.nla_tracks) or act.drivers:
            raise ValueError("Keep the original keyed action on the loose length")
        if tuple(act.action.frame_range) != (first, first + len(g.swing) - 1):
            raise ValueError("Use the original first frame and full turn")
        if (
            ob.parent != g.person.head
            or len(ob.modifiers)
            or ob.constraints
            or not np.allclose(np.asarray(ob.matrix_local), np.eye(4), rtol=0, atol=1.0e-6)
        ):
            raise ValueError("Use the unmodified tied length under the head")
        p = _local(g, coords(keys.key_blocks["Basis"].data))
        delta = _local(g, coords(keys.key_blocks["Follow through"].data)) - p
        if np.max(np.abs(delta[:, 1:])) > 1.0e-5:
            raise ValueError("Use a purely lateral swing")
        meshes.append(p)
        travel.append(delta[:, 0])
        triangles.append(offset + _triangles(geo))
        offset += len(p)
    return Tail(np.vstack(meshes), np.vstack(triangles), np.concatenate(travel)), meshes


def protect(g, first):
    """Key a moving braid or ponytail after hairstyles.fit on the finished body.

    Pass the original first frame. Work on a fresh fit and discard the copy
    on failure. Sample the full action at half-frame intervals. Returns the
    demand and smoothed curve in skull half widths, and the peak tip offset
    in metres. Call hair_check.measure independently after the change. Other
    garments, props and contacts near the upper tie are outside this model.
    """
    if not g.loose or not len(g.swing) or getattr(g, "clearance", None) is not None:
        raise ValueError("Fit a moving braid or ponytail first")
    sc = bpy.context.scene
    bound = sc.bl_rna.functions["frame_set"].parameters["frame"]
    if type(first) is not int or first < bound.hard_min or first + len(g.swing) - 1 > bound.hard_max:
        raise ValueError("Use the starting frame of the fitted action")
    layer = bpy.context.view_layer
    layer.update()
    if not {g.body, g.person.head, *g.loose}.issubset(layer.objects):
        raise ValueError("Keep the body, head and loose pieces in the active view layer")
    current, sub = sc.frame_current, sc.frame_subframe
    metres = g.frame.scale * g.width
    try:
        # Match the non-scalp triangles in the independent crossing check.
        triangles = g.tri[~g.mask[g.tri].any(axis=1)]
        bands, meshes = _section(g, first)
        demand = []
        for i in range(2 * len(g.swing) - 1):
            sc.frame_set(first + i // 2, subframe=(i % 2) * 0.5)
            dg = bpy.context.evaluated_depsgraph_get()
            mesh = g.body.evaluated_get(dg)
            if not mesh.is_evaluated or not g.person.head.evaluated_get(dg).is_evaluated:
                raise ValueError("Keep the body and head enabled in the viewport")
            if len(mesh.data.vertices) != len(g.mask) or not np.array_equal(_triangles(mesh.data), g.tri):
                raise ValueError("Keep the original fitted body topology")
            m = np.asarray(g.person.head.evaluated_get(dg).matrix_world.inverted() @ mesh.matrix_world)
            v = _local(g, coords(mesh.data.vertices) @ m[:3, :3].T + m[:3, 3])
            evaluated = [ob.evaluated_get(dg) for ob in g.loose]
            if not all(ob.is_evaluated for ob in evaluated):
                raise ValueError("Keep the whole length enabled in the viewport")
            swings = [ob.data.shape_keys.key_blocks["Follow through"].value for ob in evaluated]
            if not np.isfinite(swings).all() or max(swings) - min(swings) > 1.0e-6:
                raise ValueError("Use the same swing on all loose pieces")
            if i % 2 == 0 and not np.isclose(
                0.28 * metres * swings[0], g.swing[i // 2], atol=1.0e-7, rtol=0
            ):
                raise ValueError("Use the original swing and first frame")
            demand.append(bands.required(v, triangles, swings[0]))
        smooth = envelope(demand)
        amplitude = float(smooth.max())
        if amplitude > 1.0:
            raise ValueError("Clearance needs more than a skull half width. Recheck the motion and fit.")
        if amplitude > 0:
            for obj, p in zip(g.loose, meshes):
                data = coords(obj.data.shape_keys.key_blocks["Basis"].data)
                key = obj.shape_key_add(name="Clear the shoulder", from_mix=False)
                length = amplitude * metres / g.size
                put(key.data, data + length * bend_weight(p[:, 2])[:, None] * g.frame.axes[1])
                for i, value in enumerate(smooth):
                    key.value = float(value / amplitude)
                    if not key.keyframe_insert("value", frame=first + i * 0.5):
                        raise RuntimeError("Cannot key the bend")
        return dict(
            samples=demand, curve=smooth.tolist(), amount=amplitude, peak_m=float(amplitude * metres)
        )
    finally:
        sc.frame_set(current, subframe=sub)
