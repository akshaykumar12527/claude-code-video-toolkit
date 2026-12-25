"""Portable, closed scene vocabulary. Coordinates in centimetres, +Z up."""

import math
import re
import struct

# The example has one fixed time base shared by editor, controller and QC.
ARC_FPS = 30
ARC_FRAMES = 150
RENDER_SIZES = {"draft": (960, 540), "hd": (1920, 1080), "exr": (1920, 1080)}


def clip_ticks(first, seconds, numerator, denominator):
    """Convert a 30 fps source in-point to exact Sequencer ticks."""
    if (
        type(first) is not int
        or first < 0
        or not math.isfinite(seconds)
    ):
        raise ValueError("Choose 150 complete source frames inside the action")
    end = first + ARC_FRAMES
    if end > seconds * ARC_FPS + 1e-4:
        # A float32 play length can round down by more than the old tolerance.
        # Only recognise the exact rounded endpoint within 0.001 frame.
        if (
            end > seconds * ARC_FPS + 0.001
            or seconds != struct.unpack("f", struct.pack("f", end / ARC_FPS))[0]
        ):
            raise ValueError("Choose 150 complete source frames inside the action")
    if not all(type(v) is int and v > 0 for v in (numerator, denominator)):
        raise ValueError("Expected positive tick resolution")
    offset, remainder = divmod(first * numerator, ARC_FPS * denominator)
    if remainder or offset > 2147483647:
        raise ValueError("Source frame cannot be represented in sequence ticks")
    return offset


def render_range(profile, bounds=None):
    if profile not in RENDER_SIZES:
        raise ValueError("Unknown render profile")
    if bounds is None:
        return 0, ARC_FRAMES
    if (
        profile not in ("hd", "exr")
        or len(bounds) != 2
        or not all(type(v) is int for v in bounds)
        or not 0 <= bounds[0] < bounds[1] <= ARC_FRAMES
    ):
        raise ValueError("Choose an HD or EXR range inside the shot, end exclusive")
    return tuple(bounds)


def dialogue_window(first, stop, total, lead=0):
    """Fit one half-open source interval into a complete Arc, all in frames."""
    if not all(type(v) is int and v >= 0 for v in (first, stop, total, lead)):
        raise ValueError("Expected nonnegative integer frame counts")
    if total < ARC_FRAMES or not first < stop <= total or stop - first > ARC_FRAMES:
        raise ValueError("Choose one shot inside a complete animation window")
    earliest = max(0, stop - ARC_FRAMES)
    latest = min(first, total - ARC_FRAMES)
    offset = min(latest, max(earliest, first - lead))
    return offset, (first - offset, stop - offset)


def plan_ranges(cuts, setup_starts, stop, before=0, after=0):
    """Map story cuts to one half-open sequence range per setup at 30 fps."""
    if not all(type(v) is int and v >= 0 for v in (stop, before, after)):
        raise ValueError("Use nonnegative integer frame counts")
    if not cuts or cuts[0][0] != 0:
        raise ValueError("Start the edit at frame zero")
    ranges = {}
    for i, (start, label) in enumerate(cuts):
        end = cuts[i + 1][0] if i + 1 < len(cuts) else stop
        if type(start) is not int or type(end) is not int or start >= end:
            raise ValueError("Expected increasing integer cuts before the end")
        offset = setup_starts.get(label) if isinstance(label, str) else None
        if type(offset) is not int or offset < 0:
            raise ValueError("Each setup needs a nonnegative story start")
        first, last = start - offset, end - offset
        if first < 0 or last > ARC_FRAMES:
            raise ValueError("Cut extends outside the setup")
        # A returning camera keeps the intervening frames in the same queue job.
        low = ranges[label][0] if label in ranges else max(0, first - before)
        ranges[label] = (low, min(ARC_FRAMES, last + after))
    return ranges


def check_edit(profile, cuts, sources):
    """Check declared full-length takes and zero-based cuts before starting UE."""
    if profile not in RENDER_SIZES or not cuts:
        raise ValueError("Choose a supported profile and at least one cut")
    width, height = RENDER_SIZES[profile]
    expected = dict(width=width, height=height, fps=ARC_FPS, first=0, stop=ARC_FRAMES)
    previous = -1
    for start, label in cuts:
        if type(start) is not int or not previous < start < ARC_FRAMES:
            raise ValueError("Expected strictly increasing cuts inside the shot")
        if previous == -1 and start != 0:
            raise ValueError("Start the edit at frame zero")
        source = sources.get(label) if isinstance(label, str) else None
        if source != expected or any(type(v) is not int for v in source.values()):
            raise ValueError("Take dimensions, frame rate or range mismatch")
        previous = start


CHART = {
    "ChipBlack": (0.0,) * 3,
    "ChipToe": (0.02,) * 3,
    "ChipGrey": (0.18,) * 3,
    "ChipHalf": (0.5,) * 3,
    "ChipWhite": (1.0,) * 3,
    "ChipRed": (1.0, 0.0, 0.0),
    "ChipGreen": (0.0, 1.0, 0.0),
    "ChipBlue": (0.0, 0.0, 1.0),
    "ChipTwo": (2.0,) * 3,
    "ChipFour": (4.0,) * 3,
}

# Closed material presets for primitive sets. The second field enables emission.
SURFACES = {
    **{label: (rgb, True) for label, rgb in CHART.items()},
    "walnut": ((0.23, 0.083, 0.036), False),
    "birch": ((0.58, 0.30, 0.13), False),
    "ivory": ((0.78, 0.73, 0.58), False),
    "ink": ((0.008, 0.016, 0.036), False),
    "marine": ((0.012, 0.09, 0.13), False),
    "poppy": ((0.65, 0.064, 0.025), False),
    "ochre": ((0.95, 0.34, 0.036), False),
    "jade": ((0.015, 0.34, 0.19), False),
    "moon": ((0.012, 0.055, 0.18), True),
    "signal": ((0.12, 1.5, 0.85), True),
    "bulb": ((1.8, 0.61, 0.14), True),
}


def number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"Expected a number in [{lo}, {hi}]")
    return value


def name(value):
    if not isinstance(value, str) or not re.fullmatch(
        "[A-Za-z][A-Za-z0-9_]{0,47}", value
    ):
        raise ValueError("Use a short identifier beginning with a letter")
    return value


def validate(scene):
    if not isinstance(scene, dict) or not 1 <= len(scene) <= 64:
        raise ValueError("Expected 1 to 64 actors")
    for label, actor in scene.items():
        name(label)
        if not isinstance(actor, dict):
            raise ValueError("Expected actor object")
        kind = actor.get("type")
        fields = {
            "camera": {"target", "lens"},
            "light": {"intensity", "color"},
            "spray": {"size"},
            "cube": {"scale"},
            "cylinder": {"scale"},
            "sphere": {"scale"},
            "product": {"scale"},
        }
        keys = set(actor)
        if kind == "light" and "source_radius" in keys:
            number(actor["source_radius"], 0, 1000)
            keys.remove("source_radius")
        if kind == "camera" and "exposure_bias" in keys:
            number(actor["exposure_bias"], -8, 8)
            keys.remove("exposure_bias")
        if kind == "camera":
            if "lumen" in keys:
                if actor["lumen"] is not True:
                    raise ValueError("Omit lumen or request true")
                keys.remove("lumen")
            if "push_percent" in keys:
                number(actor["push_percent"], 0, 30)
                keys.remove("push_percent")
            for prop, lo, hi in (("head_y", -25, 25), ("focus_cm", 5, 5000)):
                if prop in keys:
                    curve = actor[prop]
                    if label != "Camera" or not isinstance(curve, list) or not 2 <= len(curve) <= 32:
                        raise ValueError("Use 2 to 32 keys on Camera")
                    previous = -1
                    for pair in curve:
                        if not isinstance(pair, list) or len(pair) != 2:
                            raise ValueError("Expected frame and value")
                        frame, value = pair
                        if type(frame) is not int or not previous < frame < ARC_FRAMES:
                            raise ValueError("Use increasing shot frames")
                        previous = frame
                        number(value, lo, hi)
                    keys.remove(prop)
        if "surface" in keys:
            if (
                kind not in ("cube", "cylinder", "sphere")
                or not isinstance(actor["surface"], str)
                or actor["surface"] not in SURFACES
            ):
                raise ValueError("Choose a known surface for a primitive")
            keys.remove("surface")
        if kind not in fields or keys != {"type", "position"} | fields[kind]:
            raise ValueError("Check actor type and required properties")
        for key in fields[kind] | {"position"}:
            value = actor[key]
            if key == "lens":
                number(value, 10, 200)
            elif key == "size":
                number(value, 0.01, 3)
            elif key == "intensity":
                number(value, 0, 1000000)
            else:
                if not isinstance(value, list) or len(value) != 3:
                    raise ValueError("Expected a three component vector")
                for v in value:
                    number(
                        v,
                        *{"scale": (0.001, 100), "color": (0, 1)}.get(
                            key, (-100000, 100000)
                        ),
                    )
        if kind == "camera" and actor["target"] == actor["position"]:
            raise ValueError("Camera cannot target its own position")
    return scene


def camera(angle, lens=50, height=95, radius=260):
    a = math.radians(angle)
    return dict(
        type="camera",
        position=[-radius * math.cos(a), radius * math.sin(a), height],
        target=[0, 0, 50],
        lens=lens,
    )


def retake_camera(start, changes):
    """Allow only sequence keys. Leave all actor and level properties alone."""
    if not isinstance(changes, dict) or not changes or changes.keys() - {
        "focus_cm", "head_y", "push_percent"
    }:
        raise ValueError("Supply only focus_cm, head_y or push_percent")
    selected = dict(start, **changes)
    validate({"Camera": selected})
    return selected


def selected_view(start, frame, degrees):
    """Orbit and optionally move toward the selected target."""
    number(degrees, -45, 45)
    number(frame, 0, ARC_FRAMES - 1)
    if not frame:
        return start
    t = frame / (ARC_FRAMES - 1)
    angle = math.radians(degrees) * t * t * (3 - 2 * t)
    x, y, z = start["position"]
    cx, cy, cz = start["target"]
    reach = 1 - start.get("push_percent", 0) * t * t * (3 - 2 * t) / 100
    c, s = math.cos(angle), math.sin(angle)
    position = [cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c, z]
    if reach != 1:
        position = [a + (b - a) * reach for a, b in zip(start["target"], position)]
    return dict(start, position=position)
