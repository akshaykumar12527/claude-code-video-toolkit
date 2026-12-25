"""Build an original mechanical performer and two matched reactions in Blender."""

import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
options = sys.argv[sys.argv.index("--") + 2 :]
stepping = "--step" in options
focus = "--focus" in options
if focus and not stepping:
    raise ValueError("Use --focus with --step")
listen = "--listen" in options
smile_only = "--smile-only" in options
if smile_only and not listen:
    raise ValueError("Use --smile-only with --step --focus --listen")
if listen and (not focus or "--cues" in options):
    raise ValueError("Use --listen with --step --focus and no speech cues")
speech = None
if "--cues" in options and not stepping:
    raise ValueError("Use --cues with --step")
if stepping:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import step_motion

    if focus:
        import focus_motion

    if listen:
        import listening

    if "--cues" in options:
        import step_speech

        index = options.index("--cues")
        if len(options) < index + 3:
            raise ValueError("Provide --cues FILE START_FRAME")
        data = json.loads(Path(options[index + 1]).read_text())
        speech = step_speech.track(data["cues"], int(options[index + 2]))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.01
scene.render.fps = 30
scene.frame_start, scene.frame_end = 1, 301

palette = {
    "Porcelain": (0.84, 0.74, 0.54),
    "Graphite": (0.009, 0.021, 0.04),
    "Lagoon": (0.008, 0.27, 0.27),
    "Marigold": (0.99, 0.26, 0.025),
    "Ice": (0.32, 0.95, 1),
}
materials = {}
for label, rgb in palette.items():
    material = bpy.data.materials.new(label)
    material.use_nodes = True
    material.node_tree.nodes.get("Principled BSDF").inputs[
        "Base Color"
    ].default_value = (*rgb, 1)
    material.diffuse_color = (*rgb, 1)
    materials[label] = material

bones = {
    "Anchor": ((0, 0, 0), None),
    "Chest": ((0, 0, 26), "Anchor"),
    "Head": ((0, 0, 58), "Chest"),
    "Eyes": ((0, -14, 74), "Head"),
    "Smile": ((0, -14, 67), "Head"),
    "Shoulder": ((22, 0, 49), "Chest"),
    "Elbow": ((22, 0, 33), "Shoulder"),
    "Wrist": ((22, 0, 17), "Elbow"),
}
if stepping:
    bones["LeftArm"] = ((-22, 0, 49), "Chest")
    bones["Pad"] = ((24, -2, 9.5), "Wrist")
    for label, x in (("L", -10), ("R", 10)):
        bones["Foot" + label] = ((x, 0, 0), "Anchor")
        bones["Leg" + label] = ((x, 0, 8), "Anchor")
if focus:
    bones["Head"] = ((0, 0, 74), "Chest")
    del bones["Eyes"]
    for side, x in (("L", -8), ("R", 8)):
        bones["Eye" + side] = ((x, -15, 74), "Head")
        bones["Sight" + side] = ((x, -25, 74), "Eye" + side)
    for axis, point in zip("XYZ", ((32, 0, 17), (22, 10, 17), (22, 0, 27))):
        bones["Palm" + axis] = (point, "Wrist")
if listen:
    del bones["Smile"]
    for j in range(7):
        bones["Bit" + str(j)] = (((j - 3) * 1.85, -15, 66), "Head")
parts = []


def part(bone, color, loc, size, bevel=1.5, sphere=False):
    if sphere:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.5)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.location = loc
    obj.scale = size
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.data.materials.append(materials[color])
    if not sphere and bevel:
        edge = obj.modifiers.new("Radius", "BEVEL")
        edge.width = bevel
        edge.segments = 4
        bpy.ops.object.modifier_apply(modifier=edge.name)
    bpy.ops.object.shade_smooth_by_angle(angle=0.78)
    group = obj.vertex_groups.new(name=bone)
    group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    parts.append(obj)


for side in (-1, 1):
    suffix = "R" if side == 1 else "L"
    foot = "Foot" + suffix if stepping else "Anchor"
    leg = "Leg" + suffix if stepping else "Anchor"
    part(foot, "Graphite", (10 * side, -2, 4), (16, 22, 8), 3)
    part(foot, "Lagoon", (10 * side, -2, 7), (15, 21, 6), 2)
    part(leg, "Porcelain", (10 * side, 0, 17), (10, 11, 19), 3)
    part("Head", "Marigold", (24 * side, 0, 74), (7, 15, 18), 3)
    if focus:
        eye = "Eye" + suffix
        part(eye, "Ice", (8 * side, -15, 74), (10, 10, 10), sphere=True)
        part(eye, "Graphite", (8 * side, -19.3, 74), (6.4, 2.8, 6.4), sphere=True)
        part(eye, "Porcelain", (8 * side - 0.9, -20.6, 75), (1.7, 1, 1.7), sphere=True)
    else:
        part("Eyes", "Ice", (9 * side, -15, 74), (4.5, 2, 9), 0.9)
part("Anchor", "Graphite", (0, 0, 26), (30, 17, 9), 3)
part("Chest", "Lagoon", (0, 0, 42), (36, 24, 29), 6)
part("Chest", "Porcelain", (0, -12, 43), (23, 3, 14), 1.4)
for i in range(3):
    part(
        "Chest",
        "Marigold" if i == 0 else "Graphite",
        (-6 + 6 * i, -13.7, 43),
        (3, 1, 7),
        0.45,
    )
part("Chest", "Graphite", (0, 0, 57), (11, 11, 9), 2)
part("Head", "Porcelain", (0, 0, 74), (47, 26, 32), 7)
part("Head", "Graphite", (0, -11, 74), (40, 7, 23), 3.4)
part("Head", "Graphite", (13, 0, 94), (2, 2, 12), 0.6)
part("Head", "Marigold", (13, 0, 101), (7, 7, 7), sphere=True)
if listen:
    for j in range(7):
        bit = "Bit" + str(j)
        part(bit, "Marigold", bones[bit][0], (1.8, 1.8, 1.8), 0.45)
else:
    part("Smile", "Marigold", (0, -15, 67), (8, 1.8, 1.7), 0.7)
for side in (-1, 1):
    arm, elbow, hand = ("Shoulder", "Elbow", "Wrist") if side == 1 else ("Chest",) * 3
    if stepping and side == -1:
        arm = elbow = hand = "LeftArm"
    x = side * 22
    part(arm, "Marigold", (x, 0, 49), (11, 12, 11), sphere=True)
    part(arm, "Porcelain", (x, 0, 41), (7, 8, 14), 2)
    part(elbow, "Graphite", (x, 0, 33), (9, 9, 9), sphere=True)
    part(elbow, "Lagoon", (x, 0, 25), (8, 9, 13), 2.5)
    part(hand, "Marigold", (x, 0, 15), (10, 10, 11), 3)
    part(hand, "Marigold", (x + side * 5, -1, 18), (4, 6, 6), 1.8)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.join()
mesh = bpy.context.object
mesh.name = "Beacon"
rig = bpy.data.objects.new("Armature", bpy.data.armatures.new("Mechanism"))
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for label, (head, parent) in bones.items():
    bone = rig.data.edit_bones.new(label)
    bone.head = head
    bone.tail = Vector(head) + Vector((0, 0, 5))
    if parent:
        bone.parent = rig.data.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")
mesh.modifiers.new("Joints", "ARMATURE").object = rig
mesh.parent = rig


def ease(a, b, t):
    v = max(0, min(1, (t - a) / (b - a)))
    return v * v * (3 - 2 * v)


def pose(name, axis, degrees, scale=(1, 1, 1)):
    if focus and name in ("Eyes", "Head"):
        return
    joint = rig.pose.bones[name]
    basis = joint.bone.matrix_local.to_quaternion()
    joint.rotation_quaternion = (
        basis.inverted() @ Quaternion(axis, math.radians(degrees)) @ basis
    )
    joint.scale = scale
    joint.keyframe_insert("rotation_quaternion")
    joint.keyframe_insert("scale")


samples = []
for i in range(301):
    frame = min(i, 299)
    scene.frame_set(i + 1)
    t = frame % 150
    if listen:
        listening.direct(rig, t, frame >= 150, pose, smile_only=smile_only)
    elif stepping:
        step_motion.animate(
            rig,
            t,
            12 if frame >= 150 else 0,
            pose,
            step_speech.scale(speech, t) if speech else None,
        )
        if focus:
            focus_motion.direct(rig, t, 12 if frame >= 150 else 0)
    else:
        # Match the cue and initial glance. Delay only the response.
        beat = t - (20 if frame >= 150 else 0)
        look = ease(16, 32, t) - ease(100, 125, t)
        lift = ease(31, 53, beat) - ease(90, 116, beat)
        wave = math.sin((beat - 53) * math.pi / 12) * (
            ease(50, 56, beat) - ease(87, 92, beat)
        )
        blink = ease(20, 23, t) - ease(23, 27, t)
        pose("Anchor", (0, 0, 1), 0)
        pose("Chest", (0, 0, 1), 7 * look)
        pose("Head", (0, 0, 1), 19 * look)
        pose("Shoulder", (0, 1, 0), -66 * lift)
        pose("Elbow", (0, 1, 0), -104 * lift + 19 * wave)
        pose("Wrist", (0, 1, 0), 10 * wave)
        pose("Eyes", (0, 0, 1), 0, (1, 1 - 0.88 * blink, 1))
        pose("Smile", (0, 0, 1), 0, (1 - 0.65 * lift, 1 + 1.6 * lift, 1))
    bpy.context.view_layer.update()
    sample = {k: list(b.head) for k, b in rig.pose.bones.items()}
    if smile_only:
        sample["mouth_z"] = [rig.pose.bones[f"Bit{j}"].location.y for j in range(7)]
        sample["fixed_basis"] = {
            bone.name: [list(row) for row in bone.matrix_basis]
            for bone in rig.pose.bones if not bone.name.startswith("Bit")
        }
    if stepping:
        if speech:
            sample["DisplayScale"] = list(rig.pose.bones["Smile"].scale)
        wrist = rig.pose.bones["Wrist"]
        transform = wrist.matrix @ wrist.bone.matrix_local.inverted()
        if not i:
            index = mesh.vertex_groups["Wrist"].index
            hand = [
                v.co.copy()
                for v in mesh.data.vertices
                if any(g.group == index for g in v.groups)
            ]
        if focus:
            # Resolve equal depth on the flat palm in favour of the pad.
            points = [transform @ v for v in hand]
            depth = max(v.x for v in points)
            pad = rig.pose.bones["Pad"].head
            point = min(
                (v for v in points if depth - v.x < 0.00001),
                key=lambda v: (v - pad).length,
            )
        else:
            point = max((transform @ v for v in hand), key=lambda p: p.x)
        sample["Furthest"] = list(point)
    samples.append(sample)
scene.frame_set(1)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.fbx(
    filepath=str(out / "Beacon.fbx"),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    add_leaf_bones=False,
    use_armature_deform_only=True,
    bake_anim=True,
    bake_anim_use_all_actions=False,
    bake_anim_use_nla_strips=False,
    bake_anim_simplify_factor=0,
    mesh_smooth_type="FACE",
)
source = dict(colors=palette, samples=samples)
if focus:
    stage = json.loads(Path(__file__).with_name("step.json").read_text())
    stage["Camera"].update(position=focus_motion.CAMERA, target=[0, 54, 51], lens=30)
    if listen:
        stage = listening.stage(stage)
    (out / "set.json").write_text(json.dumps(stage, indent=2))
    source["wrist_vertices"] = [list(v - Vector(bones["Wrist"][0])) for v in hand]
(out / "source.json").write_text(json.dumps(source))
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Beacon.blend"))
