"""Check two rigid parts of one rig in a fresh background Blender process."""

import argparse
import json
import sys

import bpy
from mathutils.bvhtree import BVHTree


def faces(mesh, label):
    group = mesh.vertex_groups[label].index
    indices = set()
    for vertex in mesh.data.vertices:
        for weight in vertex.groups:
            if weight.group == group and weight.weight > 0:
                if weight.weight != 1:
                    raise ValueError(f"{label} needs unit weights")
                indices.add(vertex.index)
    selected = []
    for polygon in mesh.data.polygons:
        vertices = tuple(polygon.vertices)
        if indices.intersection(vertices):
            if not indices.issuperset(vertices):
                raise ValueError(f"Incomplete face in {label}")
            selected.append(vertices)
    if not selected:
        raise ValueError(f"No faces in {label}")
    return indices, selected


def overlaps(scene, first, second, start, end):
    """Return all sampled Blender frame numbers with a surface intersection."""
    if not scene.frame_start <= start <= end <= scene.frame_end:
        raise ValueError("Choose an inclusive interval inside the scene")
    candidates = [
        obj for obj in scene.objects
        if obj.type == "MESH" and first in obj.vertex_groups and second in obj.vertex_groups
    ]
    if len(candidates) != 1:
        raise ValueError("Expected one mesh with both groups")
    mesh = candidates[0]
    bpy.context.view_layer.update()
    if bpy.context.view_layer.objects.get(mesh.name) != mesh:
        raise ValueError("Include the mesh in the active view layer")
    if mesh.mode != "OBJECT" or any(m.type != "ARMATURE" for m in mesh.modifiers):
        raise ValueError("Use object mode and only armature modifiers")
    left, a = faces(mesh, first)
    right, b = faces(mesh, second)
    if left & right:
        raise ValueError("Choose disjoint parts")
    hits = []
    for number in range(start, end + 1):
        scene.frame_set(number)
        obj = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if not obj.is_evaluated or not mesh.visible_get() or obj.hide_viewport:
            raise ValueError(f"Mesh unavailable in viewport on frame {number}")
        for modifier in obj.modifiers:
            if not modifier.show_viewport or modifier.object is None:
                raise ValueError(f"Inactive armature on frame {number}")
        vertices = [v.co.copy() for v in obj.data.vertices]
        x = BVHTree.FromPolygons(vertices, a)
        y = BVHTree.FromPolygons(vertices, b)
        if x.overlap(y):
            hits.append(number)
    return hits


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first")
    parser.add_argument("second")
    parser.add_argument("start", type=int)
    parser.add_argument("end", type=int)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    hits = overlaps(bpy.context.scene, args.first, args.second, args.start, args.end)
    print(json.dumps({"frames_checked": args.end - args.start + 1, "overlap_frames": hits}), flush=True)
    if hits:
        raise ValueError(f"Surface overlap on {len(hits)} sampled frames")
