"""Save an assembled character and the views from a still portrait session in Blender."""

from pathlib import Path

import bpy


def save_portrait(path, views):
    """Finish a disposable still scene and save a copy with one camera per frame.

    Pass (name, location, XYZ Euler angles in radians) triples for a single fixed lens.
    Use a fresh scene with a stationary character, ordinary file textures and a simple
    camera. This changes the open scene, including the marker track and packed images.
    It does not freeze animation, collect caches or prepare a production scene for travel.
    """
    target = Path(path).absolute()
    if target.suffix != ".blend":
        raise ValueError("Choose a .blend file for the portrait")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    scene = bpy.context.scene
    if scene.timeline_markers:
        raise ValueError("A portrait study needs an empty marker track")
    # Appending a body can leave a library with a positive user count even
    # after all the data has become local. Check the actual linked data.
    if any(lib.users_id for lib in bpy.data.libraries):
        raise ValueError("A portrait study cannot depend on linked data")
    camera = scene.camera
    if (
        camera is None
        or camera.type != "CAMERA"
        or camera.parent
        or camera.constraints
        or camera.animation_data
        or camera.data.animation_data
        or camera.rotation_mode != "XYZ"
    ):
        raise ValueError("Use an unparented XYZ camera without constraints or animation")
    shots = [(name, tuple(location), tuple(rotation)) for name, location, rotation in views]
    if not shots:
        raise ValueError("Provide at least one portrait view")
    first = scene.frame_current
    last = first + len(shots) - 1
    if first < 0 or last > scene.bl_rna.properties["frame_end"].hard_max:
        raise ValueError("Choose a start frame that leaves room for all views")
    textures = [image for image in bpy.data.images if image.users and image.source == "FILE"]
    for image in textures:
        # Pack All skips the old bytes of a previously packed image even
        # after its pixels have changed. Store the edited buffer explicitly.
        if image.is_dirty:
            image.pack()
    bpy.ops.file.pack_all()
    for image in textures:
        if image.is_dirty or not image.packed_file:
            raise ValueError(f"Image edits were left outside the portrait file: {image.name}")
    scene.frame_start = first
    scene.frame_end = last
    for i, (name, location, rotation) in enumerate(shots):
        view = camera if i == 0 else camera.copy()
        if i:
            scene.collection.objects.link(view)
        view.name = f"{i + 1:02d} {name}"
        view.location = location
        view.rotation_euler = rotation
        scene.timeline_markers.new(view.name, frame=first + i).camera = view
    scene.camera = camera
    scene.frame_set(first)
    scene.render.filepath = "//renders/portrait-"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.overlay.show_overlays = False
                if space.region_3d:
                    space.region_3d.view_perspective = "CAMERA"
                space.shading.type = "MATERIAL"
                space.shading.use_scene_lights = True
                space.shading.use_scene_world = True
    result = bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, copy=True)
    if "FINISHED" not in result:
        raise RuntimeError(f"Could not save {target}")
    return target
