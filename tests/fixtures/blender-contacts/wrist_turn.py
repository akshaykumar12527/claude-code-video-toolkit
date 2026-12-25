"""Measure the cuff at each reported wrist limit with the rest of the pose held still."""

import json
import math
from pathlib import Path
import sys
import unittest

import bpy
from mathutils import Matrix, Quaternion
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib/blender"))
import cast
import kit
from character import ClayPerson


def check_limits(path, limits):
    case = unittest.TestCase()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.setup_render(24, (640, 640), engine="eevee", samples=8, exposure=0)
    look = cast.resolve({**json.loads(path.read_text()), "id": "study"}, path.parent)
    person = ClayPerson("study", look)
    rig, body = person.rig, person.body
    bones = {g.index for g in body.vertex_groups if g.name in rig.data.bones}
    over = sum(sum(g.weight for g in v.groups if g.group in bones) > 1.0001 for v in body.data.vertices)
    case.assertEqual(over, 0)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        for constraint in bone.constraints:
            constraint.mute = True
        bone.rotation_mode = "QUATERNION"
        bone.matrix_basis = Matrix.Identity(4)

    # Repeat the skin check independently of the search. Use edges longer than 2 mm
    # and leave out the rigid head and its join to the collar.
    mesh = body.data
    neck = body.vertex_groups["neck"].index
    head = np.array([any(g.group == neck and g.weight > 0.01 for g in v.groups) for v in mesh.vertices])
    rest = np.array([v.co[:] for v in mesh.vertices], dtype=np.float32)
    a, b = np.array([e.vertices[:] for e in mesh.edges]).T
    length = np.linalg.norm(rest[a] - rest[b], axis=1)
    keep = (length > 0.002) & ~head[a] & ~head[b]
    a, b, length = a[keep], b[keep], length[keep]

    def stretch(bone, angle):
        bone.rotation_quaternion = Quaternion((0, 1, 0), math.radians(angle))
        bpy.context.view_layer.update()
        posed = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        xyz = np.empty(3 * len(posed.vertices), dtype=np.float32)
        posed.vertices.foreach_get("co", xyz)
        xyz = xyz.reshape(-1, 3)
        return float(np.percentile(np.linalg.norm(xyz[a] - xyz[b], axis=1) / length, 99.9))

    case.assertEqual(set(limits), {"L", "R"})
    for side, (lo, hi) in limits.items():
        bone = rig.pose.bones["hand." + side]
        for sign, angle in ((-1, lo), (1, hi)):
            case.assertTrue(40 < sign * angle <= 170, (side, angle))
            # The report rounds to tenths. The binary search narrows 170 degrees
            # to less than one degree. At the search cap there is no outer sample.
            inside = stretch(bone, angle - sign * 0.1)
            case.assertLessEqual(inside, 3.0, (side, angle, inside))
            if abs(angle) < 170:
                outside = stretch(bone, sign * min(abs(angle) + 1, 170))
                case.assertGreater(outside, 3.0, (side, angle, outside))
        bone.rotation_quaternion = Quaternion()


if __name__ == "__main__":
    filename, report = sys.argv[sys.argv.index("--") + 1 :]
    check_limits(Path(filename), json.loads(report))
    print("WRIST_TURN_OK")
