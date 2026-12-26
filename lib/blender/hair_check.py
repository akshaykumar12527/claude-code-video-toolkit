"""Measure a fresh hairstyle on evaluated poses in Blender. One scene unit is one metre."""

from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from hair_base import coords
from hair_fit import _coat


def _triangles(mesh):
    indices = np.empty(3 * len(mesh.loop_triangles), np.int32)
    if not len(indices):
        raise ValueError("Expected a visible mesh with faces")
    mesh.loop_triangles.foreach_get("vertices", indices)
    return indices.reshape(-1, 3)


def _transform(points, matrix):
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def _world(evaluated):
    points = _transform(coords(evaluated.data.vertices), np.asarray(evaluated.matrix_world))
    if not len(points) or not np.isfinite(points).all():
        raise ValueError(f"Missing or non-finite vertices on {evaluated.name}")
    return points


def _box(points, triangles, other):
    """Retain triangles whose bounds touch the other mesh on all three axes."""
    low = (points >= other.min(0))[triangles].any(1).all(1)
    high = (points <= other.max(0))[triangles].any(1).all(1)
    return triangles[low & high]


def _tree(points, triangles):
    used, indices = np.unique(triangles.ravel(), return_inverse=True)
    return BVHTree.FromPolygons(points[used].tolist(), indices.reshape(-1, 3).tolist(), all_triangles=True)


def _overlaps(body, region, points, mesh):
    # First cut down the body region. For dense curls most of the time there
    # is no need even to fetch the hair triangles.
    patch = _box(body, region, points)
    if not len(patch):
        return 0
    pieces = _box(points, _triangles(mesh), body[patch.ravel()])
    if not len(pieces):
        return 0
    return len(_tree(body, patch).overlap(_tree(points, pieces)))


def _weights(result):
    bones = result.person.rig.data.bones
    group_ids = {g.index for g in result.body.vertex_groups if g.name in bones and bones[g.name].use_deform}
    totals = np.array(
        [sum(m.weight for m in v.groups if m.group in group_ids) for v in result.body.data.vertices]
    )
    if not np.isfinite(totals).all():
        raise ValueError("Non-finite deform weights")
    return {"over": int((totals > 1.0001).sum()), "under": int((totals < 0.9999).sum())}


def _anchors(result, rest):
    anchors = {}
    for obj, tri, weights in result.anchors:
        # One representative vertex per root. Each vertex of this strip
        # receives the same displacement from the facial keys.
        count = len(obj.data.vertices)
        if count % len(tri) or obj.modifiers:
            raise ValueError(f"Use the unmodified facial mesh for {obj.name}")
        stride = count // len(tri)
        bases = coords(obj.data.vertices)[::stride]
        offset = bases - (rest[tri] * weights[:, :, None]).sum(1)
        anchors[obj] = tri, weights, stride, offset
    return anchors


def _error(a, b):
    value = float(np.linalg.norm(a - b, axis=1).max() * 1000)
    if not math.isfinite(value):
        raise ValueError("Non-finite attachment error")
    return value


def measure(result, frames):
    """Inspect the in-memory result of hairstyles.fit at one or more times.

    Supply integer frames or fractional frames. Uses the active view layer,
    restores the playhead and returns a JSON-friendly report. Keep the fitted
    body topology and the original facial hair meshes. Use a scene in metres.
    Other garments, enclosed geometry and hair against hair are outside this
    check. An empty collar region means no collar was available to test.
    """
    weights = _weights(result)
    scene = bpy.context.scene
    bound = scene.bl_rna.functions["frame_set"].parameters["frame"]
    frames = list(frames)
    if not frames or any(
        type(t) not in (int, float) or not bound.hard_min <= t <= bound.hard_max for t in frames
    ):
        raise ValueError("Choose at least one frame within Blender's range")
    head = result.person.head
    layer = bpy.context.view_layer
    # Newly linked pieces may not have reached the active layer yet.
    layer.update()
    for obj in [result.body, head, *result.objects]:
        if layer.objects.get(obj.name) != obj:
            raise ValueError(f"Missing {obj.name} in this view layer")
    coat, _ = _coat(result.p, result.colour, result.skin, result.source_hair, result.mask, result.skull)
    collar = result.tri[coat[result.tri].all(1)]
    body_region = result.tri[~result.mask[result.tri].any(1)]
    hanging = set(result.loose + result.draped)
    rest = result.head(result.v)
    # Exclude the forehead. Raising the brows moves that part of the skin.
    crown = result.mask & ((result.v[:, 2] > 1.05) | (result.v[:, 1] > result.skull.centre[1] + 0.5))
    if not crown.any():
        raise ValueError("No rigid crown to measure")
    anchors = _anchors(result, rest)
    samples = []
    current, sub = scene.frame_current, scene.frame_subframe
    try:
        for t in frames:
            first = math.floor(t)
            scene.frame_set(first, subframe=t - first)
            graph = bpy.context.evaluated_depsgraph_get()
            mesh = result.body.evaluated_get(graph)
            body = _world(mesh)
            if len(body) != len(rest) or not np.array_equal(_triangles(mesh.data), result.tri):
                raise ValueError("Keep the original fitted body topology")
            matrix = np.asarray(head.evaluated_get(graph).matrix_world)
            slip = _error(body[crown], _transform(rest[crown], matrix))
            roots = {}
            contacts = {}
            for obj in result.objects:
                ev = obj.evaluated_get(graph)
                points = _world(ev)
                if obj in anchors:
                    tri, bary, stride, offset = anchors[obj]
                    if len(points) != stride * len(tri):
                        raise ValueError(f"Facial mesh changed on {obj.name}")
                    expected = (body[tri] * bary[:, :, None]).sum(1) + offset @ matrix[:3, :3].T
                    roots[obj.name] = _error(points[::stride], expected)
                region = body_region if obj in hanging else collar
                hits = _overlaps(body, region, points, ev.data)
                if hits:
                    contacts[obj.name] = hits
            samples.append(dict(frame=t, crown_mm=slip, roots_mm=roots, intersections=contacts))
    finally:
        scene.frame_set(current, subframe=sub)
    return dict(
        weights=weights,
        collar_triangles=len(collar),
        body_checks=[obj.name for obj in result.objects if obj in hanging],
        collar_checks=[obj.name for obj in result.objects if obj not in hanging],
        samples=samples,
    )
