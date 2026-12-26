"""Optional fitted left hand calibration for a kitchen pickup and release."""

import math

import bpy
import numpy as np
from mathutils import Quaternion, Vector

import kit
from acting import _ease
from timeline import SpecError


def _numbers(values, count):
    return (isinstance(values, list) and len(values) == count
            and all(type(x) in (float, int) and math.isfinite(x) for x in values))


def validate(profile):
    """Reject partial calibrations before changing the action."""
    fields = {"curl", "path", "frames", "align_pickup", "fold", "ring_tip", "free_hand", "initial_curl",
              "carry", "rest", "sip", "put_down_first"}
    if not isinstance(profile, dict) or set(profile) - fields:
        raise SpecError("mug.grip expects a calibration object with known fields")
    curl = profile.get("curl")
    if (not isinstance(curl, dict) or not curl or set(curl) - {"thumb", "index", "middle", "ring", "little"}
            or not all(_numbers(pair, 2) for pair in curl.values())):
        raise SpecError("mug.grip.curl needs two angles per named finger")
    if "initial_curl" in profile:
        initial = profile["initial_curl"]
        if (not isinstance(initial, dict) or not initial or set(initial) - set(curl)
                or not all(_numbers(pair, 2) for pair in initial.values())):
            raise SpecError("mug.grip.initial_curl needs two angles per calibrated finger")
    frames = profile.get("frames")
    required = {"span", "close", "open", "delay", "retreat"}
    if (not isinstance(frames, dict) or set(frames) - {"release_span"} != required
            or any(type(x) != int or x < 1 for x in frames.values())
            or frames["span"] <= 4 or frames.get("release_span", frames["span"]) <= 4):
        raise SpecError("mug.grip.frames needs positive span, close, open, delay and retreat. Both spans must exceed four.")
    if not _numbers(profile.get("path"), 3):
        raise SpecError("mug.grip.path needs three offsets in metres")
    if not isinstance(profile.get("align_pickup", False), bool):
        raise SpecError("mug.grip.align_pickup must be a boolean")
    if "put_down_first" in profile:
        paths = profile["put_down_first"]
        if not isinstance(paths, dict) or set(paths) - {"pole"} != {"arrival", "empty", "departure"}:
            raise SpecError("mug.grip.put_down_first needs arrival, empty and departure paths")
        for stage, keys in paths.items():
            if (not isinstance(keys, list) or len(keys) < 2
                    or not all(_numbers(key, 4) and type(key[0]) is int for key in keys)
                    or any(a[0] >= b[0] for a, b in zip(keys, keys[1:]))
                    or (stage != "arrival" and any(keys[0][1:]))
                    or (stage != "departure" and any(keys[-1][1:]))):
                raise SpecError("put_down_first needs increasing frame and XYZ keys with zero offsets near transfers")
    if "free_hand" in profile:
        free = profile["free_hand"]
        if (not isinstance(free, list) or len(free) < 2
                or not all(_numbers(key, 4) and type(key[0]) is int for key in free)
                or any(a[0] >= b[0] for a, b in zip(free, free[1:]))
                or any(free[0][1:] + free[-1][1:])):
            raise SpecError("mug.grip.free_hand needs increasing frame and XYZ keys starting and ending at zero offset")
    if "rest" in profile:
        rest = profile["rest"]
        if not (_numbers(rest, 3) and all(type(f) is int for f in rest[:2]) and rest[0] < rest[1]):
            raise SpecError("mug.grip.rest needs two increasing frames and a sideways offset")
    if not isinstance(profile.get("carry", []), list):
        raise SpecError("mug.grip.carry needs a list of moves")
    for move in profile.get("carry", []):
        if not isinstance(move, dict) or set(move) != {"forward", "pause"}:
            raise SpecError("Each carry move needs forward and pause")
        keys, pause = move["forward"], move["pause"]
        if (not isinstance(keys, list) or len(keys) < 3
                or not all(_numbers(k, 2) and type(k[0]) is int for k in keys)
                or any(a[0] >= b[0] for a, b in zip(keys, keys[1:]))
                or keys[0][1] or keys[-1][1]):
            raise SpecError("Carry forward needs increasing frame and distance keys with zero ends")
        if (not _numbers(pause, 3) or not all(type(f) is int for f in pause[:2])
                or not keys[0][0] < pause[0] < pause[1] < keys[-1][0] or not 0 <= pause[2] <= 1):
            raise SpecError("Carry pause needs two interior frames and a turn fraction")
    if "sip" in profile:
        sip = profile["sip"]
        if not isinstance(sip, dict) or set(sip) != {"peak", "path"} or type(sip["peak"]) is not int:
            raise SpecError("mug.grip.sip needs a peak frame and a path")
        keys = sip["path"]
        if (not isinstance(keys, list) or len(keys) < 3
                or not all(_numbers(k, 3) and type(k[0]) is int for k in keys)
                or any(a[0] >= b[0] for a, b in zip(keys, keys[1:]))
                or any(keys[0][1:] + keys[-1][1:]) or not keys[0][0] < sip["peak"] < keys[-1][0]):
            raise SpecError("Sip path needs increasing frame, Y and Z keys with zero ends around the peak")
    if "fold" in profile:
        fold = profile["fold"]
        if ("little" not in curl or not isinstance(fold, dict)
                or set(fold) != {"curl", "axis", "swing", "twist", "low", "lift"}
                or not _numbers(fold["curl"], 2) or not _numbers(fold["axis"], 3)
                or not any(fold["axis"])
                or not _numbers([fold[k] for k in ("swing", "twist", "low", "lift")], 4)
                or fold["lift"] <= 0):
            raise SpecError("mug.grip.fold needs a little finger, curl, nonzero axis, swing, twist, low and positive lift")
    if "ring_tip" in profile:
        knots = profile["ring_tip"]
        if ("ring" not in curl or not isinstance(knots, list) or len(knots) < 2
                or not all(_numbers(pair, 2) for pair in knots)
                or any(a[0] >= b[0] for a, b in zip(knots, knots[1:]))):
            raise SpecError("mug.grip.ring_tip needs a ring finger and pairs in increasing tilt order")


def _turn(q, degrees):
    return q @ Quaternion(q.axis, math.radians(degrees))


def _closed(profile, base, tilt, height):
    pose = {}
    for finger, (root, tip) in profile["curl"].items():
        if finger == "ring" and "ring_tip" in profile:
            turns, corrections = zip(*profile["ring_tip"])
            tip += float(np.interp(tilt, turns, corrections))
        a, b = base[finger]
        first, second = _turn(a, root), _turn(b, tip)
        if finger == "little" and "fold" in profile:
            fold = profile["fold"]
            bend, end = fold["curl"]
            tucked = _turn(a, bend) @ Quaternion(fold["axis"], math.radians(fold["swing"]))
            tucked @= Quaternion((0, 1, 0), math.radians(fold["twist"]))
            share = _ease((height - fold["low"]) / fold["lift"])
            first = tucked.slerp(first, share)
            second = _turn(b, end).slerp(second, share)
        pose[finger] = first, second
    return pose


def _carry_turn(scene, wrist, pole, move):
    """Ease the elbow and hand together, retaining the interrupted sip's pause."""
    start, end = move["forward"][0][0], move["forward"][-1][0]
    stop, resume, fraction = move["pause"]
    scene.frame_set(start)
    a, first = pole.location.copy(), wrist.matrix.to_quaternion()
    scene.frame_set(end)
    b, last = pole.location.copy(), wrist.matrix.to_quaternion()
    turns = {}
    for f in range(start + 1, end):
        u = fraction * _ease((f - start) / (stop - start)) + (1 - fraction) * _ease((f - resume) / (end - resume))
        kit.key(pole, "location", f, a.lerp(b, u))
        turns[f] = first.slerp(last, u)
    _wrist_keys(scene, wrist, turns)


def _wrist_keys(scene, wrist, turns):
    # Convert the rig space turn back to a local key after the arm IK solve.
    poses = {}
    for f, turn in turns.items():
        scene.frame_set(f)
        q = wrist.rotation_quaternion.normalized() @ wrist.matrix.to_quaternion().inverted() @ turn
        if q.dot(wrist.rotation_quaternion) < 0:
            q.negate()
        poses[f] = q
    for f, q in poses.items():
        kit.key(wrist, "rotation_quaternion", f, q)


def calibrate(rig, targets, cup, table, events, profile):
    """Sample the original action first. Apply optional carry turns after the free hand paths."""
    validate(profile)
    scene = bpy.context.scene
    target = targets[1]
    sip_frames = [e["frame"] for e in events if e["kind"] == "sip"]
    events = [e for e in events if e["kind"] in ("pick_up", "put_down")]
    times = {e["kind"]: e["frame"] for e in events}
    if (len(events) != 2 or set(times) != {"pick_up", "put_down"} or cup.parent_bone != "hand.L"
            or cup.parent != rig or "ring.a.L" not in rig.pose.bones):
        raise SpecError("mug.grip requires one left pickup and release on a fitted hand")
    pickup, release = times["pick_up"], times["put_down"]
    timing = profile["frames"]
    pickup_span = timing["span"]
    release_span = timing.get("release_span", pickup_span)
    close, opening = timing["close"], timing["open"]
    delay, retreat = timing["delay"], timing["retreat"]
    if (pickup - close < scene.frame_start or release + opening > scene.frame_end or pickup + 1 > scene.frame_end
            or (release < pickup and pickup - release <= max(close + opening, 3 * max(pickup_span, release_span)))
            or (release > pickup and release <= pickup + 1)
            or ("release_span" in timing and release + math.ceil(1.2 * release_span) > scene.frame_end)):
        raise SpecError("mug.grip needs room for the approach and withdrawal")
    if "free_hand" in profile:
        free = profile["free_hand"]
        if free[0][0] < scene.frame_start or free[-1][0] > scene.frame_end:
            raise SpecError("mug.grip.free_hand keys must lie within the scene")
    if "initial_curl" in profile and (release < pickup or pickup - close <= scene.frame_start):
        raise SpecError("mug.grip.initial_curl needs a free first frame before the approach")
    moves = profile.get("carry", [])
    previous = pickup + 1
    for move in moves:
        start, end = move["forward"][0][0], move["forward"][-1][0]
        if start <= previous or end >= release - 1:
            raise SpecError("Carry moves must be ordered and clear of both transfers")
        previous = end
    if "rest" in profile:
        rest_start, rest_end, sideways = profile["rest"]
        if release < pickup or rest_start <= release + opening or rest_end > scene.frame_end:
            raise SpecError("Rest must follow opening and finish within the scene")
    sip = profile.get("sip")
    if sip:
        path = sip["path"]
        first, last = path[0][0], path[-1][0]
        if not any(a["forward"][-1][0] == first and b["forward"][0][0] == last
                   for a, b in zip(moves, moves[1:])):
            raise SpecError("Sip path must join two consecutive carry moves")
        if [f for f in sip_frames if first < f < last] != [sip["peak"]]:
            raise SpecError("Sip peak must match the one sip event between the moves")
    paths = profile.get("put_down_first")
    if paths:
        arrival, empty, departure = paths["arrival"], paths["empty"], paths["departure"]
        stop, resume = arrival[-1][0], departure[0][0]
        if (arrival[0][0] != scene.frame_start or departure[-1][0] != scene.frame_end
                or not stop < release - 1 < pickup < resume - 1
                or empty[0][0] <= release + max(opening, math.ceil(1.2 * release_span))
                or empty[-1][0] >= pickup - max(close, math.ceil(1.2 * pickup_span))):
            raise SpecError("put_down_first must span the scene and leave room for both transfers")
        if "pole" in paths and (paths["pole"][0][0] != empty[0][0] or paths["pole"][-1][0] != empty[-1][0]):
            raise SpecError("The pole and empty hand paths must start and finish together")
    wrist = rig.pose.bones["hand.L"]
    if moves or (paths and "pole" in paths):
        pole = next((c.pole_target for c in wrist.parent.constraints if c.type == "IK" and c.target == target), None)
        if pole is None:
            raise SpecError("Carry moves require an elbow pole on the fitted arm")
    if paths or moves:
        # Blender smooths Bezier handles across several neighbouring keys.
        # Pin the boundaries before editing, or the turn leaks into the sip
        # and even the last subframe before the release.
        boundaries = {k[0] for m in moves for k in (m["forward"][0], m["forward"][-1])}
        if paths:
            boundaries = {stop, resume}
        pins = []
        channels = [(rig, wrist.path_from_id("rotation_quaternion"), 4)]
        if moves:
            channels.insert(0, (pole, "location", 3))
        for obj, path, size in channels:
            curves = [c for c in kit.fcurves(obj) if c.data_path == path]
            if {c.array_index for c in curves} != set(range(size)):
                raise SpecError("Carry moves require keyed elbow and wrist channels")
            for curve in curves:
                keys = [k for k in curve.keyframe_points if k.co.x in boundaries]
                if len(keys) != len(boundaries):
                    raise SpecError("Carry moves must start and end on elbow and wrist keys")
                pins.extend(keys)
        for point in pins:
            point.handle_left_type = point.handle_right_type = "FREE"
    pour = next(child for child in cup.children if child.name.endswith("_pour"))
    bones = {d: [rig.pose.bones[f"{d}.{part}.L"] for part in "ab"] for d in profile["curl"]}

    def read():
        return {d: tuple(b.rotation_quaternion.copy() for b in pair) for d, pair in bones.items()}

    frame, sub = scene.frame_current, scene.frame_subframe
    if "initial_curl" in profile:
        scene.frame_set(scene.frame_start)
        for d, angles in profile["initial_curl"].items():
            for bone, angle in zip(bones[d], angles):
                kit.key(bone, "rotation_quaternion", scene.frame_start, _turn(bone.rotation_quaternion, angle))
    scene.frame_set(pickup + 1)
    base = read()
    rest_z = table.location.z

    def closed():
        return _closed(profile, base, math.degrees(pour.rotation_euler.x), pour.matrix_world.translation.z - rest_z)

    # Store the wrist relative to the upright mug at each end of the hold.
    anchors = {}
    for event, free in ((pickup, pickup - close), (release, release + opening)):
        scene.frame_set(event)
        lock = pour.matrix_world.inverted() @ rig.matrix_world @ wrist.matrix
        grip = closed()
        scene.frame_set(free)
        anchors[event] = lock, grip, read(), abs(free - event)

    wrist_turns = {}
    poses, offsets = {}, {pickup - .5: Vector(), release + .5: Vector()}
    for f in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(f)
        if cup.scale.x > .5:
            if paths and (f < stop or f > resume):
                wrist_turns[f] = wrist.matrix.to_quaternion()
            poses[f] = closed()
            continue
        event = min(anchors, key=lambda k: abs(k - f))
        span = pickup_span if event == pickup else release_span
        t = abs(event - f)
        lock, grip, opened, duration = anchors[event]
        if t <= duration:
            u = _ease(t / duration)
            poses[f] = {d: tuple(a.slerp(b, u) for a, b in zip(grip[d], opened[d])) for d in bones}

        if t >= math.ceil(1.2 * span):
            if t == math.ceil(1.2 * span):
                offsets[f] = Vector()
            continue

        # Approach from the handle side, lifting the fingertips clear of the desk.
        m = table.matrix_world
        goal = m @ lock
        weight = 1 - _ease((t - 2) / (span - 2))
        loc = (rig.matrix_world @ wrist.head).lerp(goal.translation, weight)
        x, y, z = profile["path"]
        # Returning over a longer arc should not keep pushing the hand
        # along the handle once it has cleared the mug.
        outward = (min(pickup_span, span) + span) / 2
        x *= _ease((t - delay) / (.5 * outward)) * (1 - _ease((t - .6 * outward) / (.6 * outward)))
        y *= _ease(t / retreat) * (1 - _ease((t - 4) / (span - 4)))
        z *= _ease(t / 2) * (1 - _ease((t - 3) / 5))
        loc += m.to_3x3() @ Vector((x, y, z))
        inverse = target.parent.matrix_world.to_3x3().inverted()
        offset = inverse @ (loc - target.matrix_world.translation)
        if event == pickup and weight and profile.get("align_pickup"):
            # Let IK turn the forearm. Translate the grip back to the bar
            # instead of forcing the wrist through a rapid counterturn.
            target.delta_location = offset
            bpy.context.view_layer.update()
            turn = (rig.matrix_world @ wrist.matrix).to_quaternion() @ goal.to_quaternion().inverted()
            radius = m @ Vector((cup["handle"], 0, cup["hold_drop"])) - loc
            offset += inverse @ (weight * (radius - turn @ radius))
            target.delta_location = Vector()
        offsets[f] = offset

    for f, pose in poses.items():
        for d, angles in pose.items():
            for bone, q in zip(bones[d], angles):
                kit.key(bone, "rotation_quaternion", f, q)
                if f in anchors:
                    kit.key(bone, "rotation_quaternion", f + (.5 if f == release else -.5), q)
    for move in moves:
        for f, forward in move["forward"]:
            offsets[f] = Vector((0, -forward, 0))
    if "rest" in profile:
        for f in range(rest_start, scene.frame_end + 1):
            distance = sideways * _ease((f - rest_start) / (rest_end - rest_start))
            offsets[f] = offsets.get(f, Vector()) + Vector((distance, 0, 0))
    if paths:
        for f, x, y, z in arrival + empty + departure:
            offsets[f] = Vector((x, y, z))
    for f, offset in sorted(offsets.items()):
        kit.key(target, "delta_location", f, offset)
    # The table mug moves linearly over its half frame. Easing here lets
    # the handle pass through a finger before the next whole frame.
    for curve in kit.fcurves(target):
        if curve.data_path == "delta_location":
            for point in curve.keyframe_points:
                if point.co.x in (pickup - 1, release + .5):
                    point.interpolation = "LINEAR"
            curve.update()
    for f, x, y, z in profile.get("free_hand", []):
        kit.key(targets[-1], "delta_location", f, (x, y, z))
    if paths and "pole" in paths:
        # Keep the palm clear of the handle as the empty elbow drops.
        for f in range(empty[0][0], empty[-1][0] + 1):
            scene.frame_set(f)
            wrist_turns[f] = wrist.matrix.to_quaternion()
        for f, x, y, z in paths["pole"]:
            kit.key(pole, "delta_location", f, (x, y, z))
    if wrist_turns:
        _wrist_keys(scene, wrist, wrist_turns)
    for move in moves:
        _carry_turn(scene, wrist, pole, move)
    if sip:
        # Keep the original tilt. Sample the whole turn before moving the
        # target, then compensate for the change in forearm direction.
        turns = {}
        shifts = {}
        world = {f: Vector((0, y, z)) for f, y, z in sip["path"]}
        for f in range(first + 1, last):
            scene.frame_set(f)
            turns[f] = wrist.matrix.to_quaternion()
            if f in world:
                shifts[f] = target.parent.matrix_world.to_3x3().inverted() @ world[f]
        # A new target key can change the slope into the next carry move.
        for curve in kit.fcurves(target):
            if curve.data_path == "delta_location":
                for point in curve.keyframe_points:
                    if point.co.x in (first, last):
                        point.handle_left_type = point.handle_right_type = "FREE"
        for f, shift in shifts.items():
            kit.key(target, "delta_location", f, shift)
        _wrist_keys(scene, wrist, turns)
    scene.frame_set(frame, subframe=sub)
