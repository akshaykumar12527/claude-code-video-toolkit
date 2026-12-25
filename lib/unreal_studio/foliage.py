"""Place scanned trees and ground plants in an editor stage, with wind that reaches the render.

The first half is plain Python and runs on the laptop. The second half needs the editor.
"""

import io
import os
from pathlib import Path
import tarfile
import tempfile


def unreal_row(position, rotation, scale):
    """Turn a right-handed, Z up placement in metres into centimetres and Unreal axes.

    rotation is a 3 by 3 matrix as rows. Unreal mirrors Y, and so does its FBX import, so the
    mirror goes on both sides of the rotation. Returns position, forward, right, up and scale.
    """
    axes = [
        rotation[r][k] * (-1 if (r == 1) != (k == 1) else 1)
        for k in range(3) for r in range(3)
    ]
    x, y, z = position
    return [x * 100, -y * 100, z * 100, *axes, *scale]


def asset_files(folder):
    """List visible files, and stop on a folder that cannot be read or on any link or junction."""
    def fail(error):
        raise error

    root = Path(folder).resolve()
    found = []
    for here, folders, files in os.walk(root, onerror=fail):
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in folders + [name for name in files if not name.startswith(".")]:
            path = Path(here) / name
            # A symbolic link or a Windows junction resolves to somewhere else.
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Copy linked assets into the folder first")
            if path.is_file():
                found.append((path.relative_to(root).as_posix(), path))
    return sorted(found)


def pack(folder, archive):
    """Tar a folder of assets without links, hidden files or the ._ files macOS tar adds.

    The editor tries to import those ._ files as pictures and meshes, and the batch fails.
    """
    folder, archive = Path(folder), Path(archive)
    if not folder.is_dir():
        raise ValueError("The asset folder does not exist")
    if archive.resolve().is_relative_to(folder.resolve()):
        raise ValueError("Write the archive outside the asset folder")
    files = asset_files(folder)
    handle, draft = tempfile.mkstemp(dir=archive.parent, prefix=archive.name, suffix=".part")
    try:
        with open(handle, "wb") as target, tarfile.open(fileobj=target, mode="w") as tar:
            for name, path in files:
                data = path.read_bytes()
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
        # A failed run leaves the last good archive alone.
        os.replace(draft, archive)
    except BaseException:
        os.unlink(draft)
        raise
    return [name for name, _ in files]


def transform(ue, row):
    axes = [ue.Vector(*row[i:i + 3]) for i in (3, 6, 9)]
    return ue.Transform(
        location=ue.Vector(*row[:3]),
        rotation=ue.MathLibrary.make_rotation_from_axes(*axes),
        scale=ue.Vector(*row[12:15]),
    )


def instances(ue, actors, cls, label):
    """Spawn an actor that carries one instanced component, and return the component."""
    actor = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 0))
    actor.set_actor_label(label)
    actor.root_component.set_mobility(ue.ComponentMobility.MOVABLE)
    system = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    parent = system.k2_gather_subobject_data_for_instance(actor)[0]
    _, reason = system.add_new_subobject(
        ue.AddNewSubobjectParams(parent_handle=parent, new_class=cls, blueprint_context=None)
    )
    component = actor.get_component_by_class(cls)
    if component is None:
        raise RuntimeError(f"No instanced component: {reason}")
    return component


def trees(ue, actors, asset, mesh_path, rows, label):
    """Place Nanite foliage trees that Dynamic Wind can move. Plain mesh actors stay still."""
    mesh = ue.load_asset(mesh_path)
    if mesh is None:
        raise RuntimeError("Missing tree mesh")
    component = instances(ue, actors, ue.InstancedSkinnedMeshComponent, label)
    component.set_skinned_asset_and_update(mesh)
    wind = "/Game/" + label + "_Wind"
    if not asset.does_asset_exist(wind):
        ue.AssetToolsHelpers.get_asset_tools().create_asset(
            label + "_Wind", "/Game", ue.DynamicWindData, ue.DynamicWindDataFactory()
        )
    component.set_editor_property("transform_provider", ue.load_asset(wind))
    for row in rows:
        component.add_instance(transform(ue, row), 0, True)
    return component


def set_wind(ue, world, direction, speed, amplitude=1.0):
    """Set the wind in one world. Movie Render Queue plays a copy, so call this on that copy too.

    get_editor_subsystem(UnrealEditorSubsystem).get_game_world() returns the copy while it plays.
    """
    values = ue.DynamicWindParameters()
    values.set_editor_property("wind_direction", ue.Vector(*direction))
    values.set_editor_property("wind_speed", float(speed))
    values.set_editor_property("wind_amplitude", float(amplitude))
    prefix = world.get_path_name() + ":"
    found = [
        s for s in ue.ObjectIterator(ue.DynamicWindSubsystem)
        if s.get_path_name().startswith(prefix)
    ]
    if len(found) != 1:
        raise RuntimeError("Expected one wind subsystem in this world")
    found[0].update_wind_parameters(values)
