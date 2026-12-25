"""One trusted blend per background Blender. Only the main thread touches bpy."""

import base64
import json
import math
import os
from pathlib import Path
import platform
import sys
import subprocess
import tempfile
import time
from contextlib import contextmanager, ExitStack

import bpy

PROFILES = {
    "inspect": (640, 2),
    "draft": (960, 4),
    "preview": (1280, 12),
    "review": (1920, 32),
    "review-raw": (1920, 32),
    "production": (None, None),
}


def send(data):
    print("\nSTUDIO " + json.dumps(data), flush=True)


def memory():
    if sys.platform == "win32":
        return None
    import resource

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(rss / (1048576 if sys.platform == "darwin" else 1024), 2)


def device(gpu, backend="OPTIX"):
    if not gpu:
        return "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend
    prefs.refresh_devices()
    for item in prefs.devices:
        item.use = item.type == backend
    names = [item.name for item in prefs.devices if item.use]
    if not names:
        raise RuntimeError(f"No {backend} device. Check driver and container GPU access")
    return f"{backend} configured: " + ", ".join(names)


@contextmanager
def temporary(obj, key, value):
    old = getattr(obj, key)
    if hasattr(old, "copy"):
        old = old.copy()
    setattr(obj, key, value)
    try:
        yield
    finally:
        setattr(obj, key, old)


def changes(scene, edits):
    for key, value in edits.items():
        name, _, field = key.rpartition(".")
        obj = scene.objects.get(name)
        if not obj:
            raise ValueError(f"Unknown object {name}")
        if field in ("turn", "pitch", "roll", "x", "y", "z"):
            rotation = field in ("turn", "pitch", "roll")
            prop = "delta_rotation_euler" if rotation else "delta_location"
            axis = ("pitch", "roll", "turn").index(field) if rotation else "xyz".index(field)
            vec = getattr(obj, prop).copy()
            vec[axis] += math.radians(value) if rotation else value
            yield obj, prop, vec
        elif field == "lens" and obj.type == "CAMERA":
            yield obj.data, field, value
        elif field == "energy" and obj.type == "LIGHT":
            yield obj.data, field, value
        elif field == "shape" and obj.type == "MESH":
            raise ValueError("Use object.shape:KeyName")
        elif field.startswith("shape:") and obj.type == "MESH":
            yield obj.data.shape_keys.key_blocks[field[6:]], "value", value
        elif field == "roughness" and obj.active_material:
            node = next(n for n in obj.active_material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            yield node.inputs["Roughness"], "default_value", value
        else:
            raise ValueError(f"Unsupported property {key}")


def dependencies():
    """Files the open scene reads. Appended data remembers the file it came from, which it no longer needs."""
    linked = {item.filepath for item in bpy.data.libraries}
    origins = {ref.filepath for item in bpy.data.all_ids
               if (ref := getattr(item, "library_weak_reference", None))} if hasattr(bpy.data, "all_ids") else set()
    return sorted(set(bpy.utils.blend_paths(packed=False)) - (origins - linked))


def gpu_evidence():
    # A configured device is not proof of kernel execution. Record compute context separately.
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-compute-apps=pid,process_name,used_memory",
                "--format=csv,noheader,nounits",
            ],
            timeout=3,
            capture_output=True,
            text=True,
        )
        return [row for row in result.stdout.splitlines() if "blender" in row.lower()]
    except (OSError, subprocess.TimeoutExpired):
        return []


def final_settings(scene):
    r, c, v = scene.render, scene.cycles, scene.view_settings
    return dict(scale=r.resolution_percentage, samples=c.samples, seed=c.seed,
                adaptive=c.use_adaptive_sampling, threshold=c.adaptive_threshold,
                animated_seed=c.use_animated_seed, denoiser=c.denoiser if c.use_denoising else "NONE",
                view=v.view_transform, look=v.look, exposure=v.exposure, gamma=v.gamma,
                motion_blur=r.use_motion_blur, format=r.image_settings.file_format,
                depth=int(r.image_settings.color_depth))


def verify_final(scene, job, gpu):
    if not gpu and not job.get("local_reference"):
        raise ValueError("Final GPU request cannot fall back to CPU")
    actual = final_settings(scene)
    r = scene.render
    actual.update(engine=r.engine, fps=r.fps, resolution=[r.resolution_x, r.resolution_y],
                  alpha=r.film_transparent)
    if (actual != job["settings"] or scene.name != job["scene"] or r.fps_base != 1
            or r.image_settings.color_mode != ("RGBA" if r.film_transparent else "RGB")
            or scene.camera.name != job["expected_camera"] or scene.frame_current != job["frame"]
            or job["build"] != bpy.app.build_hash.decode() or job["seed"] != actual["seed"]
            or job.get("edits")):
        raise ValueError("Final scene, build, camera or render settings changed")


def render(scene, job, gpu, output):
    cpu = time.process_time()
    t = time.monotonic()
    scene.frame_set(job["frame"])
    evaluation = time.monotonic() - t
    final = job["mode"] == "final"
    if final:
        verify_final(scene, job, gpu)
    width, samples = PROFILES["production" if final else job["mode"]]
    r, c = scene.render, scene.cycles
    source_width = r.resolution_x
    with ExitStack() as stack:

        def set_value(obj, key, value):
            stack.enter_context(temporary(obj, key, value))

        for obj, key, value in changes(scene, job["edits"]):
            set_value(obj, key, value)
        bpy.context.view_layer.update()
        edit = time.monotonic() - t - evaluation
        set_value(r, "engine", "CYCLES")
        set_value(c, "device", "GPU" if gpu else "CPU")
        set_value(c, "seed", job["seed"])
        set_value(r, "use_persistent_data", job.get("persistent", True))
        if width:
            set_value(r, "resolution_x", width)
            set_value(r, "resolution_y", round(width * r.resolution_y / source_width))
            set_value(r, "resolution_percentage", 100)
            set_value(c, "samples", samples)
            set_value(c, "use_adaptive_sampling", True)
            set_value(c, "use_denoising", job["mode"] != "review-raw")
            set_value(r, "use_motion_blur", False)
        set_value(r.image_settings, "file_format", "PNG")
        set_value(r, "filepath", str(output))
        start = time.monotonic()
        bpy.ops.render.render(write_still=True)
        return dict(
            evaluation_s=evaluation,
            edit_s=edit,
            render_s=time.monotonic() - start,
            cpu_s=time.process_time() - cpu,
            resolution=[r.resolution_x, r.resolution_y, r.resolution_percentage],
            engine=r.engine,
            denoise=c.use_denoising,
            adaptive=c.use_adaptive_sampling,
            motion_blur=r.use_motion_blur,
            camera=scene.camera.name,
            samples=c.samples,
            peak_mib=memory(),
            gpu_contexts=gpu_evidence() if gpu else [],
            pid=os.getpid(),
            image=base64.b64encode(output.read_bytes()).decode(),
        )


def package_info(scene, baked):
    """Report only relocatable dependencies. Blender resolves each linked library base."""
    if any(text.use_module or text.name.lower().endswith(".py") for text in bpy.data.texts):
        raise ValueError("Embedded scripts are unsupported")
    if any(item.is_missing for item in bpy.data.libraries):
        raise ValueError("Missing linked library")
    if any(img.source in {"SEQUENCE", "TILED"} for img in bpy.data.images):
        raise ValueError("Pack or convert image sequences and tiles first")
    if any(item.is_sequence for item in [*bpy.data.cache_files, *bpy.data.volumes]):
        raise ValueError("Convert file sequences to a single baked cache")
    trees = list(bpy.data.node_groups)
    for owners in (bpy.data.materials, bpy.data.worlds, bpy.data.lights):
        trees.extend(owner.node_tree for owner in owners if owner.node_tree is not None)
    if any(node.type in {"SIMULATION_INPUT", "SIMULATION_OUTPUT", "BAKE", "SCRIPT"}
           for group in trees for node in group.nodes):
        raise ValueError("Convert simulation or script nodes to external geometry")
    caches = []
    if scene.rigidbody_world:
        caches.append((scene, scene.rigidbody_world.point_cache))
    # Instanced collections can render objects absent from scene.objects.
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type in {"FLUID", "DYNAMIC_PAINT", "OCEAN"}:
                raise ValueError("Convert sequential modifiers to external geometry")
            if mod.type in {"CLOTH", "SOFT_BODY"}:
                caches.append((obj, mod.point_cache))
        caches.extend((obj, system.point_cache) for system in obj.particle_systems)
    blend = Path(bpy.data.filepath)
    dependencies = set()
    for owner, cache in caches:
        if (not baked or not cache.is_baked or not cache.use_disk_cache or cache.use_external
                or owner.library or cache.frame_step != 1 or cache.index < 0
                or cache.frame_start != 1 or cache.frame_end < scene.frame_end):
            raise ValueError("Sequential simulation needs a full local disk bake")
        prefix = cache.name or owner.name.encode().hex().upper()
        if "/" in prefix or "\\" in prefix:
            raise ValueError("Invalid point cache name")
        for frame in range(1, scene.frame_end + 1):
            name = f"blendcache_{blend.stem}/{prefix}_{frame:06d}_{cache.index:02d}.bphys"
            if name in dependencies:
                raise ValueError("Ambiguous disk cache")
            dependencies.add(name)
    paths = bpy.utils.blend_paths(packed=False)
    if any(ref and not ref.startswith("//") for ref in paths):
        raise ValueError("Use Blender relative paths for all unpacked assets")
    for path in bpy.utils.blend_paths(absolute=True, packed=False):
        if not path:
            continue
        rel = Path(path).relative_to(blend.parent)
        if ".." in rel.parts:
            raise ValueError("Dependency outside scene directory")
        dependencies.add(rel.as_posix())
    r = scene.render
    if not scene.camera or scene.frame_start != 1 or scene.frame_step != 1:
        raise ValueError("Expected an active camera and a unit-step timeline starting at frame 1")
    return dict(dependencies=sorted(dependencies),
                scene=scene.name, camera=scene.camera.name, settings=final_settings(scene),
                fps=r.fps, resolution=[r.resolution_x, r.resolution_y], engine=r.engine,
                alpha=r.film_transparent, frames=scene.frame_end)


if __name__ == "__main__":
    scene = bpy.context.scene
    backend = sys.argv[-1].upper()
    gpu = backend in ("CUDA", "OPTIX")
    if not gpu:
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 4
    send(
        dict(
            pid=os.getpid(),
            blender=bpy.app.version_string,
            build=bpy.app.build_hash.decode(),
            machine=platform.machine(),
            thread_limit=scene.render.threads if scene.render.threads_mode == "FIXED" else None,
            device=device(gpu, backend),
            peak_mib=memory(),
            frames=[scene.frame_start, scene.frame_end],
            dependencies=dependencies(),
            sequences=sorted(
                i.name for i in [*bpy.data.images, *bpy.data.movieclips] if i.source in {"SEQUENCE", "TILED"}
            ),
            controls=[
                o.name for o in scene.objects if o.type in ("CAMERA", "LIGHT") or o.name.endswith("_neck")
            ],
        )
    )
    for line in sys.stdin:
        try:
            job = json.loads(line)
            if job["mode"] == "package":
                send(package_info(scene, job["baked"]))
                continue
            if job["mode"] == "preflight":
                scene.frame_set(job["frame"])
                value = scene.view_settings.exposure
                if job["resolve_exposure"]:
                    job["settings"]["exposure"] = value
                verify_final(scene, job, gpu)
                send({"exposure": value})
                continue
            with tempfile.TemporaryDirectory() as folder:
                send(render(scene, job, gpu, Path(folder) / "frame.png"))
        except Exception as exc:
            send({"error": str(exc) or type(exc).__name__})
