"""Make a single mesh tabletop speaker, with material slots and a forward dial."""

from pathlib import Path
import sys
import bpy

dest = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
parts = []


def part(radius, height, location, color, side=False):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64,
        radius=radius,
        depth=height,
        location=location,
        rotation=(1.570796327 if side else 0, 0, 0),
    )
    obj = bpy.context.object
    mat = bpy.data.materials.new(
        "BrassBand" if color == gold else "InkBody" if color == ink else "Grille"
    )
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
        *color,
        1,
    )
    mat.diffuse_color = (*color, 1)
    obj.data.materials.append(mat)
    bevel = obj.modifiers.new("Edge", "BEVEL")
    bevel.width = 0.008
    bevel.segments = 3
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    parts.append(obj)


ink = (0.035, 0.065, 0.09)
gold = (0.95, 0.36, 0.06)
part(0.31, 0.60, (0, 0, 0.32), ink)
part(0.30, 0.025, (0, 0, 0.63), gold)
part(0.28, 0.04, (0, 0, 0.66), ink)
part(0.27, 0.04, (0, 0, 0.02), gold)
part(0.09, 0.045, (0, -0.31, 0.39), gold, True)
part(0.064, 0.05, (0, -0.315, 0.39), ink, True)
for i in range(4):
    part(0.312, 0.009, (0, 0, 0.105 + i * 0.028), (0.18, 0.26, 0.29))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.join()
obj = bpy.context.object
obj.name = "Product"
bpy.ops.object.shade_smooth_by_angle(angle=0.65)
bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
bpy.ops.export_scene.fbx(
    filepath=str(dest),
    use_selection=True,
    object_types={"MESH"},
    add_leaf_bones=False,
    bake_anim=False,
    mesh_smooth_type="FACE",
)

# Optional colour and orientation reference. Keep this outside the interchange file.
if "--reference" in sys.argv:
    from mathutils import Vector

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 6
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Grey")
    scene.world.color = (0.2, 0.2, 0.2)
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.ops.object.camera_add(location=(-1.5, -2.1, 1.05))
    scene.camera = bpy.context.object
    scene.camera.data.lens = 55

    def aim(obj):
        obj.rotation_euler = (
            (Vector((0, 0, 0.32)) - obj.location).to_track_quat("-Z", "Y").to_euler()
        )

    aim(scene.camera)
    for position, power in [((-1, -1, 2), 100), ((1, 1, 1), 60)]:
        bpy.ops.object.light_add(type="AREA", location=position)
        bpy.context.object.data.energy = power
        bpy.context.object.data.size = 1.5
        aim(bpy.context.object)
    scene.render.filepath = str(dest.with_suffix(".png"))
    bpy.ops.render.render(write_still=True)
