"""Plan held poses from sampled motion without changing authored cue times."""

from math import isfinite


def pose_starts(samples, limits, anchors=(0,)):
    """Choose zero-based source frames for a nonempty sequence of scalar rows.

    Each positive tolerance is in that channel's units. Start a fresh pose
    before showing a frame that differs from its held source by more than
    any tolerance. Include every cut and required cue in anchors. No wrapping
    or interpolation is assumed for angles.
    """
    limits = tuple(limits)
    if not limits or not all(isfinite(x) and x > 0 for x in limits):
        raise ValueError("Provide positive finite channel limits")
    required = set()
    for i in anchors:
        if type(i) is not int or i < 0:
            raise ValueError("Expected zero-based frame numbers")
        required.add(i)
    starts = []
    held = None
    size = 0
    for i, sample in enumerate(samples):
        row = tuple(sample)
        if len(row) != len(limits) or not all(map(isfinite, row)):
            raise ValueError(f"Invalid channel values at frame {i}")
        if held is None or i in required or any(
                abs(x - y) > limit for x, y, limit in zip(row, held, limits)):
            starts.append(i)
            held = row
        size += 1
    if not size or any(i >= size for i in required):
        raise ValueError("Expected a complete timeline with all anchors in range")
    return starts
