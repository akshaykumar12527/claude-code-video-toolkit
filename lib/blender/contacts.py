"""Measure prop contact on evaluated geometry inside Blender, in scene units."""

from math import isfinite

from mathutils import Vector
from mathutils.bvhtree import BVHTree


def geometry(obj, depsgraph):
    """Snapshot world coordinates and polygons, including modifiers and bevelled curves."""
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    if mesh is None:
        raise ValueError(f"{obj.name} has no mesh")
    try:
        matrix = evaluated.matrix_world
        polygons = [list(face.vertices) for face in mesh.polygons]
        # Mirroring a hand or prop reverses world-space winding.
        if matrix.is_negative:
            for polygon in polygons:
                polygon.reverse()
        return [matrix @ vert.co for vert in mesh.vertices], polygons
    finally:
        evaluated.to_mesh_clear()


class Surface:
    """One evaluated target at one frame. Rebuild after changing the scene."""

    def __init__(self, obj, depsgraph):
        points, polygons = geometry(obj, depsgraph)
        if not polygons:
            raise ValueError(f"{obj.name} has no faces")
        self.tree = BVHTree.FromPolygons(points, polygons)

    def overlaps(self, points, polygons):
        """Check surface intersections. A fully enclosed mesh can still return False."""
        if not polygons:
            return None
        return bool(self.tree.overlap(BVHTree.FromPolygons(points, polygons)))

    def sphere_clearance(self, centre, radius):
        """Return nearest face distance to a world centre minus a positive radius.

        A negative value means some surface enters the ball. A positive
        value also occurs for a ball enclosed entirely inside a solid.
        This tests surface points only, without classifying the interior.
        """
        point = Vector(centre)
        if len(point) != 3 or not all(map(isfinite, point)):
            raise ValueError("Expected a finite 3D centre")
        if not isfinite(radius) or radius <= 0:
            raise ValueError("Expected a finite positive radius")
        hit, _, _, distance = self.tree.find_nearest(point)
        if hit is None or not isfinite(distance):
            raise ValueError("No finite surface distance")
        return distance - radius

    def measure(self, points):
        """Return nearest absolute gap and deepest inward sample.

        Depth uses local face normals. Only interpret the sign on consistently
        oriented surfaces near the intended contact patch. A thin crossing
        between sampled vertices can be missed.
        """
        gap = float("inf")
        depth = 0.0
        for point in points:
            hit, normal, _, distance = self.tree.find_nearest(point)
            if hit is None:
                raise ValueError("No nearest surface")
            gap = min(gap, distance)
            depth = max(depth, (hit - point).dot(normal))
        if gap == float("inf"):
            raise ValueError("Provide at least one sample")
        return {"gap": gap, "depth": depth}


def relative_drift(prop_matrix, current, anchor):
    """Distance from an expected prop-local anchor, expressed in world units.

    Pass the current evaluated prop matrix, the current world point and the
    prop-local point recorded at first contact. Use a stable landmark, since
    a nearest vertex can change identity between frames.
    """
    return (current - prop_matrix @ anchor).length


class _FingerPatch:
    """Indices on one fitted mesh, fixed before animation is sampled."""

    def __init__(self, body, indices):
        self.body = body
        self.indices = indices
        self.count = len(body.data.vertices)

    def faces(self):
        """Remap complete faces only. Palm and neighbouring finger vertices stay out."""
        local = {index: i for i, index in enumerate(self.indices)}
        faces = []
        for face in self.body.data.polygons:
            indices = face.vertices
            if all(index in local for index in indices):
                faces.append([local[index] for index in indices])
        return faces

    def points(self, graph):
        evaluated = self.body.evaluated_get(graph)
        vertices = evaluated.data.vertices
        if len(vertices) != self.count:
            raise ValueError(f"{self.body.name} changed vertex count during evaluation")
        matrix = evaluated.matrix_world
        return [matrix @ vertices[i].co for i in self.indices]


def fitted_fingers(body, side):
    """Group vertices by strongest weight on a toolkit fitted hand.

    Both segments of each finger form one patch. Exclude vertices dominated
    by the palm or another bone. Requires stable vertex order after evaluation.
    """
    if side not in ("left", "right"):
        raise ValueError("Expected anatomical left or right")
    suffix = "L" if side == "left" else "R"
    patches = {name: [] for name in ("thumb", "index", "middle", "ring", "little")}
    names = {f"{name}.{part}.{suffix}": name for name in patches for part in "ab"}
    groups = {g.index: names[g.name] for g in body.vertex_groups if g.name in names}
    for vertex in body.data.vertices:
        dominant = max(vertex.groups, key=lambda g: g.weight, default=None)
        if dominant and dominant.weight > 0 and dominant.group in groups:
            patches[groups[dominant.group]].append(vertex.index)
    if not any(patches.values()):
        raise ValueError(f"No weighted {side} fingers on {body.name}")
    return {name: _FingerPatch(body, ids) for name, ids in patches.items() if ids}


def grip_samples(context, handle, fingers, frames, *, contact_start=None, contact_end=None, check_faces=False):
    """Yield per-finger measurements for ordered (frame, phase) pairs in Blender.

    With check_faces, face_overlap flags surface intersections between samples
    or is None without complete faces. Fitted meshes must retain their topology.

    Pass fitted_fingers(body, side) or a map of names to finger objects. Include
    the first contact frame or omit both limits for an unlocked approach.
    Drift tracks the largest vertex displacement in the rigid handle's frame
    during the inclusive locked interval. Singular transforms fail, but a
    copy hidden by a small nonzero scale can still be sampled. The scene
    stays on the sampled frame so callers can inspect the camera or wrist.
    """
    if (contact_start is None) != (contact_end is None):
        raise ValueError("Provide both contact limits or neither")
    if contact_start is not None and contact_start > contact_end:
        raise ValueError("Contact ends before it starts")
    patches = {name: pad.faces() for name, pad in fingers.items()
               if isinstance(pad, _FingerPatch)} if check_faces else {}
    anchors = {}
    for frame, phase in frames:
        context.scene.frame_set(frame)
        graph = context.evaluated_depsgraph_get()
        matrix = handle.evaluated_get(graph).matrix_world
        if matrix.to_3x3().determinant() == 0:
            raise ValueError(f"{handle.name} has a singular transform at frame {frame}")
        surface = Surface(handle, graph)
        if frame == contact_start:
            inverse = matrix.inverted()
        for name, finger in fingers.items():
            if isinstance(finger, _FingerPatch):
                points = finger.points(graph)
                faces = patches.get(name)
            else:
                points, faces = geometry(finger, graph)
            distances = surface.measure(points)
            if check_faces:
                distances["face_overlap"] = surface.overlaps(points, faces)
            drift = None
            if contact_start is not None and contact_start <= frame <= contact_end:
                if frame == contact_start:
                    anchors[name] = [inverse @ point for point in points]
                if name not in anchors:
                    raise ValueError("Sample the first contact frame before measuring drift")
                drift = max(
                    relative_drift(matrix, point, anchor)
                    for point, anchor in zip(points, anchors[name], strict=True)
                )
            yield dict(frame=frame, phase=phase, finger=name, drift=drift, **distances)


def check_hand(side, forward, palm, across, nail, *, contact_normal=None, min_alignment=0.0):
    """Check a grip with the thumbnail facing away from the pads and towards the index side.

    Use world directions from wrist to middle knuckle, towards the pads, little to
    index knuckle and thumb centre to nail. The optional prop normal points out.
    Returns signed, dimensionless margins. Opposed poses need their own nail reference.
    """
    import math

    def unit(direction):
        if not math.isfinite(direction.length) or direction.length < 1e-8:
            raise ValueError("Invalid hand direction")
        return direction.normalized()

    if side not in ("left", "right") or not 0 <= min_alignment < 1:
        raise ValueError("Expected anatomical left or right and a margin in [0, 1)")
    forward, palm, across, nail = map(unit, (forward, palm, across, nail))
    scores = {
        "handedness": forward.cross(palm).dot(across) * (-1 if side == "left" else 1),
        "thumbnail towards index": nail.dot(across),
        "thumbnail away from palm": -nail.dot(palm),
    }
    if contact_normal is not None:
        scores["thumbnail away from prop"] = nail.dot(unit(contact_normal))
    for label, score in scores.items():
        if score <= min_alignment:
            raise ValueError(f"Failed {label} for {side} hand ({score:.4f})")
    return scores


def swivel_grip(wrist, orientation, centre, axis, radians):
    """Turn a world-space wrist pose about a round handle without moving the prop.

    Supply a point on the handle centre line, its direction and the wrist's
    world quaternion. Apply the result to the whole hand before solving the elbow.
    Use the original pose at each frame to avoid accumulating rotation.
    """
    import math
    from mathutils import Quaternion

    if not math.isfinite(axis.length) or axis.length < 1e-8 or not math.isfinite(radians):
        raise ValueError("Expected a nonzero handle axis and a finite angle")
    turn = Quaternion(axis.normalized(), radians)
    return centre + turn @ (wrist - centre), turn @ orientation


def box_clearance(objects, container, lower, upper, depsgraph):
    """Signed distances to six inner planes in container-local units at this frame.

    Pass explicit mesh or curve parts and an axis-aligned interior in the
    container's coordinates. Negative values identify protruding geometry.
    """
    from math import isfinite

    lower, upper = tuple(lower), tuple(upper)
    if (len(lower) != 3 or len(upper) != 3
            or not all(isfinite(x) for x in lower + upper)
            or any(a >= b for a, b in zip(lower, upper))):
        raise ValueError("Expected finite, increasing 3D bounds")
    inverse = container.evaluated_get(depsgraph).matrix_world.inverted()
    low = [float("inf")] * 3
    high = [float("-inf")] * 3
    found = False
    for part in objects:
        vertices, _ = geometry(part, depsgraph)
        if not vertices:
            raise ValueError(f"No vertices in {part.name}")
        found = True
        for vertex in vertices:
            for i, value in enumerate(inverse @ vertex):
                if not isfinite(value):
                    raise ValueError(f"Nonfinite vertex in {part.name}")
                low[i] = min(low[i], value)
                high[i] = max(high[i], value)
    if not found:
        raise ValueError("Provide at least one part")
    return {axis: (low[i] - lower[i], upper[i] - high[i])
            for i, axis in enumerate("xyz")}
