"""Place a complete, self-contained Blender portrait in a different shot."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def _vector(point):
    v = Vector(point)
    if len(v) != 3 or not all(isfinite(x) for x in v):
        raise ValueError("Use a finite three-dimensional position")
    return v


def placement(reference, target, *, scale=1.0, yaw=0.0):
    """Map a fixed point in the source file to the set. Yaw is in radians about Z."""
    if not isfinite(scale) or scale <= 0 or not isfinite(yaw):
        raise ValueError("Use positive scale and a finite yaw")
    return (
        Matrix.Translation(_vector(target))
        @ Matrix.Rotation(yaw, 4, "Z")
        @ Matrix.Scale(scale, 4)
        @ Matrix.Translation(-_vector(reference))
    )


def _retime(objects, actions, delay, source_start, source_step):
    """Match the shot clock on each freshly appended action exactly once."""
    if delay == 0 and source_start == 1 and source_step == 1:
        return
    for obj in objects:
        for owner in (obj, obj.data, getattr(obj.data, "shape_keys", None)):
            ad = getattr(owner, "animation_data", None)
            if ad and (ad.nla_tracks or (ad.action and ad.action not in actions)):
                raise ValueError("Timing needs independent keyframe actions without NLA")
    curves = []
    for action in actions:
        if action.library:
            raise ValueError("Cannot retime linked actions")
        for layer in action.layers:
            for strip in layer.strips:
                if strip.type != "KEYFRAME":
                    raise ValueError("Timing needs a keyframe strip")
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        if curve.modifiers or curve.sampled_points:
                            raise ValueError("Timing needs keyframes without modifiers or sampled points")
                        curves.append(curve)

    def point(v):
        # Blender stores key coordinates as floats. A valid time in Python can
        # overflow or round to the same float as the previous key in the action.
        x = 1.0 + ((v.x - source_start) + delay) / source_step
        if not isfinite(x) or abs(x) > 3.4028234e38:
            raise ValueError("A retimed key or handle is outside the float range")
        return Vector((x, v.y))

    for curve in curves:
        mapped = []
        for key in curve.keyframe_points:
            if source_step != 1 and key.interpolation not in {"BEZIER", "LINEAR", "CONSTANT"}:
                raise ValueError("Stretch only Bezier, linear or constant keys")
            co = point(key.co)
            if mapped and co.x <= mapped[-1][0].x:
                raise ValueError("Two retimed keys coincide")
            mapped.append((co, point(key.handle_left), point(key.handle_right)))
        for key, (co, left, right) in zip(curve.keyframe_points, mapped, strict=True):
            if source_step != 1:
                # Automatic handle length limits can change the curve when
                # key spacing changes. Keep the two original tangents.
                key.handle_left_type = key.handle_right_type = "FREE"
            key.co, key.handle_left, key.handle_right = co, left, right
        curve.update()
        if len(mapped) != len(curve.keyframe_points):
            raise ValueError("Blender combined retimed keys")


@dataclass
class Portrait:
    handle: bpy.types.Object
    objects: dict[str, bpy.types.Object]


def append_portrait(path, name, *, delay=0.0, source_start=1.0, source_step=1.0):
    """Append one trusted, single-character file to a disposable Blender 5.3 set.

    Use a local rig without linked assets, nested instances or scenery. Every object
    except lights and cameras belongs to the figure, including rig controls. The
    returned mapping uses names from the original file. Only the collection instance
    enters the active scene. A failure during import can leave unused data in memory.

    Scene frame f shows source_start + (f - 1) * source_step - delay.
    Positive delay starts the action later, measured in source frames. When
    stretching time, use Bezier, linear or constant keys. Bezier handles on
    stretched actions become free. Use only directly keyed motion and pose
    drivers. Scene-time drivers, simulations, animated materials, NLA and
    other time remapping are outside this helper's scope.
    """
    source = Path(path).resolve(strict=True)
    if not source.is_file() or source.suffix.lower() != ".blend":
        raise ValueError("Choose a portrait .blend file")
    if not name or not isfinite(delay):
        raise ValueError("Provide a name and a finite delay")
    if not isfinite(source_start) or not isfinite(source_step) or source_step <= 0:
        raise ValueError("Use a finite source start and a positive finite source step")
    previous = {a.as_pointer() for a in bpy.data.actions}
    with bpy.data.libraries.load(str(source), link=False) as (available, loaded):
        names = list(available.objects)
        # Blender replaces items of the assigned list with Object references.
        loaded.objects = names.copy()
    objects = {}
    for key, obj in zip(names, loaded.objects, strict=True):
        if obj is None or obj.library or obj.instance_type != "NONE":
            raise ValueError(f"Expected an ordinary local object for {key}")
        if obj.type not in {"CAMERA", "LIGHT"}:
            objects[key] = obj
    if not objects:
        raise ValueError("Portrait contains no character objects")
    fresh = {a for a in bpy.data.actions if a.as_pointer() not in previous}
    _retime(objects.values(), fresh, delay, source_start, source_step)
    collection = bpy.data.collections.new(name)
    for actor in objects.values():
        collection.objects.link(actor)
    handle = bpy.data.objects.new(name, None)
    handle.instance_type = "COLLECTION"
    handle.instance_collection = collection
    bpy.context.scene.collection.objects.link(handle)
    return Portrait(handle, objects)
