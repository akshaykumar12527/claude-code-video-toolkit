"""A silent response to the same offscreen news, in two timings."""

from step_motion import smooth

CAMERA = (-158, 16, 77)
DELAY = 18
ONSET = 89


def beats(t, late, *, smile_only=False):
    """Picture frames, zero based. Keep the listening business identical."""
    delay = DELAY if late else 0
    beat = t - ONSET - (0 if smile_only else delay)

    def rise(start, length):
        return smooth((beat - start) / length)

    return dict(
        attend=smooth((t - 9) / 5) - smooth((t - 49) / 7),
        turn=smooth((t - 12) / 13) - smooth((t - 53) / 14),
        eyes=rise(0, 5),
        lift=rise(3, 10),
        release=rise(14, 14),
        smile=smooth((t - ONSET - delay - 13) / 14),
        blink=smooth((t - 46) / 3) - smooth((t - 49) / 4) + rise(16, 4) - rise(20, 7),
        widen=rise(0, 5) - rise(13, 6),
    )


def stage(scene):
    scene["Camera"].update(position=CAMERA, target=[0, 2, 73], lens=46)
    scene["Key"].update(position=[-104, 68, 122], intensity=10, color=[1, 0.65, 0.36])
    scene["Fill"].update(position=[-110, -82, 86], intensity=3, color=[0.35, 0.6, 1])
    scene["Rim"].update(position=[86, -44, 113], intensity=18)
    return scene


def direct(rig, t, late, pose, *, smile_only=False):
    from math import radians
    import bpy
    from mathutils import Quaternion, Vector

    def rotate(name, rotation, scale=1):
        bone = rig.pose.bones[name]
        basis = bone.bone.matrix_local.to_quaternion()
        bone.rotation_quaternion = basis.inverted() @ rotation @ basis
        bone.scale = (1, scale, 1)
        bone.keyframe_insert("rotation_quaternion")
        bone.keyframe_insert("scale")

    def height(name, z):
        bone = rig.pose.bones[name]
        bone.location = (0, z, 0)
        bone.keyframe_insert("location")

    b = beats(t, late, smile_only=smile_only)
    # A small breath catches as the news arrives, then the shoulders drop.
    height("Chest", 0.8 * b["turn"] + b["widen"] - 1.8 * b["release"])
    pose("Shoulder", (0, 1, 0), -5 + 4 * b["release"])
    pose("LeftArm", (0, 1, 0), 5 - 4 * b["release"])
    yaw = -9 + 35 * b["turn"] + 15 * b["lift"]
    pitch = 13 - 15 * b["turn"] - 19 * b["lift"] + 9 * b["release"]
    tilt = -4 * b["turn"] + 8 * b["release"]
    head = (
        Quaternion((0, 0, 1), radians(yaw))
        @ Quaternion((1, 0, 0), radians(pitch))
        @ Quaternion((0, 1, 0), radians(tilt))
    )
    rotate("Head", head)
    # Bend the amber display into a smile without giving the listener speech.
    for j in range(7):
        x = (j - 3) / 3
        height("Bit" + str(j), (-0.85 + 3.1 * b["smile"]) * x * x - 0.5 * b["smile"])
    bpy.context.view_layer.update()
    lens = Vector((CAMERA[1], CAMERA[0], CAMERA[2]))
    for side in "LR":
        name = "Eye" + side
        origin = rig.pose.bones[name].head
        down = (Vector((-36, -88, 15)) - origin).normalized()
        speaker = (Vector((111, -168, 89)) - origin).normalized()
        direction = down.slerp(speaker, b["attend"]).slerp(
            (lens - origin).normalized(), b["eyes"]
        )
        aim = Vector((0, -1, 0)).rotation_difference(head.inverted() @ direction)
        aperture = (0.9 + 0.24 * b["widen"] - 0.13 * b["release"]) * (
            1 - 0.88 * b["blink"]
        )
        rotate(name, aim, aperture)
