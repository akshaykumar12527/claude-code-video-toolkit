"""Private Stage example. Import the original Beacon skeletal mesh and baked action."""

import unreal as ue

COLORS = {
    "Porcelain": (0.84, 0.74, 0.54),
    "Graphite": (0.009, 0.021, 0.04),
    "Lagoon": (0.008, 0.27, 0.27),
    "Marigold": (0.99, 0.26, 0.025),
    "Ice": (0.32, 0.95, 1),
    "Brass": (0.48, 0.21, 0.055),
    "Midnight": (0.003, 0.008, 0.021),
}

# New slot names keep earlier casts and their cached materials unchanged.
# Linear base colour, metallic fraction and roughness.
FINISHES = {
    "SatinBrass": ((0.75, 0.39, 0.105), 0.78, 0.28),
    "WornCopper": ((0.44, 0.125, 0.053), 0.68, 0.42),
    "CreamEnamel": ((0.78, 0.60, 0.36), 0.04, 0.24),
    "SeaEnamel": ((0.009, 0.22, 0.205), 0.09, 0.22),
    "AmberEnamel": ((0.88, 0.157, 0.014), 0.08, 0.23),
    "DarkGlass": ((0.004, 0.012, 0.023), 0.13, 0.19),
    "RubberSeal": ((0.008, 0.014, 0.021), 0.0, 0.73),
    "LensBlue": ((0.025, 0.23, 0.33), 0.3, 0.17),
    "LensGold": ((0.52, 0.18, 0.034), 0.3, 0.17),
}

# The example rig can carry practical lights and distant scenery.
EMISSION = {
    "AmberSegment": (0.32, 0.083, 0.008),
    "BlueSegment": (0.076, 0.26, 0.3),
    "PilotLight": (1.25, 0.44, 0.08),
    "PinLight": (2.1, 2.45, 2.55),
    "Twilight": (0.001, 0.004, 0.016),
    "RainSilver": (0.073, 0.17, 0.23),
    "NightSky": (0.002, 0.009, 0.042),
    "Haze": (0.019, 0.048, 0.12),
    "DeepWater": (0.002, 0.011, 0.031),
    "MoonTrail": (0.044, 0.19, 0.31),
    "Window": (0.61, 0.22, 0.045),
    "RunningLight": (0.86, 0.014, 0.003),
    "HarbourGlass": (4.0, 1.65, 0.32),
}


def cast(root, actors, finish):
    if ue.EditorAssetLibrary.list_assets("/Game/Beacon") or any(
        a.get_actor_label() == "Beacon" for a in actors.get_all_level_actors()
    ):
        raise ValueError("Use a fresh stage for the Beacon import")
    task = ue.AssetImportTask()
    for key, value in dict(
        filename=str(root / "Beacon.fbx"),
        automated=True,
        save=True,
        destination_path="/Game/Beacon",
        replace_existing=False,
    ).items():
        task.set_editor_property(key, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = list(task.get_editor_property("imported_object_paths"))
    assets = [ue.load_asset(p) for p in paths]
    meshes = [a for a in assets if isinstance(a, ue.SkeletalMesh)]
    clips = [a for a in assets if isinstance(a, ue.AnimSequence)]
    if len(meshes) != 1 or len(clips) != 1:
        raise RuntimeError(f"Expected a mesh and clip. Found {paths}")
    mesh = meshes[0]
    clip = clips[0]
    actor = actors.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(0, 0, 0))
    actor.set_actor_label("Beacon")
    actor.set_actor_rotation(ue.Rotator(yaw=90.0), False)
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(mesh)
    slots = list(map(str, comp.get_material_slot_names()))
    for index, key in enumerate(slots):
        if key in FINISHES:
            rgb, metallic, roughness = FINISHES[key]
            mat = finish("Beacon" + key, rgb, surface=(metallic, roughness))
            comp.set_material(index, mat)
            continue
        emissive = key in EMISSION
        rgb = (EMISSION if emissive else COLORS)[key]
        comp.set_material(index, finish("Beacon" + key, rgb, emissive=emissive))
    return dict(
        assets=paths,
        slots=slots,
        clip=clip.get_path_name(),
        seconds=clip.get_play_length(),
        joints=[str(comp.get_bone_name(i)) for i in range(comp.get_num_bones())],
        bounds=list(actor.get_actor_bounds(False)[1].to_tuple()),
    )


def action(actors, asset):
    actor = next(
        a for a in actors.get_all_level_actors() if a.get_actor_label() == "Beacon"
    )
    clips = [
        a
        for a in map(ue.load_asset, asset.list_assets("/Game/Beacon"))
        if isinstance(a, ue.AnimSequence)
    ]
    if len(clips) != 1:
        raise RuntimeError("Expected one Beacon action")
    return actor, clips[0]


def sample(actors, asset, focus=False):
    actor, clip = action(actors, asset)
    keys = ("Anchor", "FootL", "FootR", "Wrist", "Pad")
    if focus:
        if abs(clip.get_play_length() - 10) > 0.0001:
            raise ValueError("Expected the ten second focus action")
        keys += ("EyeL", "EyeR", "SightL", "SightR", "PalmX", "PalmY", "PalmZ")
    options = ue.AnimPoseEvaluationOptions()
    options.set_editor_property("evaluation_type", ue.AnimDataEvalType.COMPRESSED)
    ext = ue.AnimPoseExtensions
    samples = []
    transform = actor.get_actor_transform()
    for i in range(2400 if focus else 300):
        if focus:
            # Exclude the reset between readings and the closing key.
            if i % 1200 > 149 * 8:
                continue
            pose = ext.get_anim_pose_at_time(clip, i / 240, options)
        else:
            pose = ext.get_anim_pose_at_frame(clip, i, options)
        if i == 0 and not set(keys).issubset(map(str, ext.get_bone_names(pose))):
            raise ValueError("Use the step action")
        sample = {}
        for key in keys:
            bone = ext.get_bone_pose(pose, key, ue.AnimPoseSpaces.WORLD)
            sample[key] = list(
                ue.MathLibrary.transform_location(
                    transform, bone.translation
                ).to_tuple()
            )
        if focus:
            sample["tick"] = i
        samples.append(sample)
    if focus:
        return dict(samples=samples, subdivisions=8)
    return dict(samples=samples)


def bind(seq, actors, asset, reading, clip_start=None):
    from stage import ARC_FPS, ARC_FRAMES, clip_ticks

    actor, clip = action(actors, asset)
    binding = seq.add_possessable(actor)
    track = binding.add_track(ue.MovieSceneSkeletalAnimationTrack)
    section = track.add_section()
    section.set_range(0, ARC_FRAMES)
    settings = section.get_editor_property("params")
    settings.set_editor_property("animation", clip)
    rate = seq.get_tick_resolution()
    first = (
        {"prompt": 0, "pause": 5 * ARC_FPS}[reading]
        if clip_start is None
        else clip_start
    )
    offset = clip_ticks(first, clip.get_play_length(), rate.numerator, rate.denominator)
    settings.set_editor_property(
        "start_frame_offset",
        ue.FrameNumber(offset),
    )
    section.set_editor_property("params", settings)
