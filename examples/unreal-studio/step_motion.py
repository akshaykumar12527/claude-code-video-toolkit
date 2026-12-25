"""Centimetres, 30 fps. Four lateral steps to a wall-mounted touch sensor."""

from math import sin, pi


def smooth(v):
    v = max(0, min(1, v))
    return v * v * (3 - 2 * v)


def stride(frame):
    # Right foot leads, left closes. Both are down between steps.
    feet = {"R": [10.0, 0.0], "L": [-10.0, 0.0]}
    for side, start in (("R", 12), ("L", 28), ("R", 44), ("L", 60)):
        t = max(0, min(1, (frame - start) / 13))
        feet[side][0] += 21 * smooth(t)
        if 0 < t < 1:
            feet[side][1] += 5 * sin(pi * t) ** 2
    x = sum(x for x, z in feet.values()) / 2
    return x, feet


def reach(frame, delay):
    t = frame - delay
    return smooth((t - 73) / 19) - smooth((t - 111) / 18)


def animate(rig, t, delay, pose, mouth=None):
    from math import atan2, degrees, hypot
    from mathutils import Vector

    def offset(name, x, z):
        joint = rig.pose.bones[name]
        joint.location = joint.bone.matrix_local.to_quaternion().inverted() @ Vector(
            (x, 0, z)
        )
        joint.keyframe_insert("location")

    root, feet = stride(t)
    bob = sum(z for x, z in feet.values()) * 0.24
    offset("Anchor", root, bob)
    for side, (x, z) in feet.items():
        dx = x - root - (10 if side == "R" else -10)
        offset("Foot" + side, dx, z - bob)
        offset("Leg" + side, dx, z - bob)
        height = 18 + bob - z
        pose(
            "Leg" + side,
            (0, 1, 0),
            degrees(atan2(-dx, height)),
            (1, hypot(dx, height) / 18, 1),
        )
    lift = reach(t, delay)
    look = smooth((t - 2) / 11) - smooth((t - 113 - delay) / 17)
    blink = smooth((t - 63) / 3) - smooth((t - 66) / 4)
    pose("Head", (0, 0, 1), 30 * look)
    balance = smooth((t - 4) / 9) - smooth((t - 71) / 9)
    pose("LeftArm", (0, 1, 0), 24 * balance)
    pose("Shoulder", (0, 1, 0), -87 * lift - 24 * balance)
    pose("Elbow", (0, 1, 0), -24 * sin(pi * lift))
    pose("Wrist", (0, 1, 0), 0)
    pose("Eyes", (0, 0, 1), 0, (1, 1 - 0.88 * blink, 1))
    pose("Smile", (0, 0, 1), 0, mouth or (1 - 0.5 * lift, 1 + 1.6 * lift, 1))
