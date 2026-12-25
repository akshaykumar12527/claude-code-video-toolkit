"""Beacon notices a light, follows it and checks back after touching it."""

from math import radians
import bpy
from mathutils import Quaternion, Vector
from step_motion import smooth

# Blender centimetres. The upper camera-side corner stays clear of the hand.
CAMERA = (-264, 100, 64)
TARGET = Vector((103.55054, -6, 56))


def direct(rig, t, delay):
    def rotate(name, rotation, blink=0):
        joint = rig.pose.bones[name]
        basis = joint.bone.matrix_local.to_quaternion()
        joint.rotation_quaternion = basis.inverted() @ rotation @ basis
        joint.scale = (1, 1 - 0.88 * blink, 1)
        joint.keyframe_insert("rotation_quaternion")
        joint.keyframe_insert("scale")

    # The eyes find the light before the head settles. The slower reading
    # steals a second glance at the audience before committing.
    glance = smooth((t - 69) / 5) - smooth((t - 77) / 6) if delay else 0
    turn = smooth((t - 6) / 19) - smooth((t - 116 - delay) / 18)
    yaw = radians(68 * turn - 43 * glance)
    pitch = radians((10 + 7 * smooth((t - 25) / 48)) * turn - 8 * glance)
    head = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), pitch)
    rotate("Head", head)
    # Keep the local eye swivel within its housing during the head turn.
    lead = smooth((t - 3) / 16) - smooth((t - 113 - delay) / 17)
    blink = smooth((t - 63) / 3) - smooth((t - 66) / 4)
    bpy.context.view_layer.update()
    front = Vector((0, -1, 0))
    for side in "LR":
        name = "Eye" + side
        origin = rig.pose.bones[name].head
        lens = Vector((CAMERA[1], CAMERA[0], CAMERA[2]))
        direction = (
            (lens - origin)
            .normalized()
            .slerp((TARGET - origin).normalized(), lead * (1 - glance))
        )
        rotate(name, front.rotation_difference(head.inverted() @ direction), blink)
