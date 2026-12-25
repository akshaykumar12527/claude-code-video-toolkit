"""Generate real relative libraries and disk bakes entirely offline."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import blender_render
from blender_batch import package, preflight, request
from blender_job import RenderJob
from blender_storage import manifest, verify_tree
from test_blender_batch import config


class ManifestTests(unittest.TestCase):
    def test_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = root / "scene.blend"
            scene.touch()
            names = [
                "fonts/test.ttf",
                "geo/item.abc",
                "geo/data.vdb",
                "lib/maps/color.exr",
            ]
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
            files = manifest(scene, {"dependencies": names})
            verify_tree(root, files)
            (root / names[0]).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify_tree(root, files)
            for name in ["unsafe.py", "../x.png", "/x.png", "missing.jpg", "x.bphys"]:
                with self.assertRaises(ValueError):
                    manifest(scene, {"dependencies": [name]})

    def test_invalid_animation(self):
        from test_blender_job import fixture

        doc = RenderJob.resolve(**fixture(), frames=[1]).to_dict()
        for overrides in [
            {"01": 1},
            {"5401": 1},
            {"1": True},
            {"1": 33},
            {"1": float("nan")},
        ]:
            doc["picture"]["exposure_by_frame"] = overrides
            with self.assertRaises(ValueError):
                RenderJob(json.dumps(doc))


@unittest.skipUnless(blender_render.installed_blender(), "Blender required")
class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src = self.root / "source"

    def build(self, script):
        subprocess.run(
            [
                blender_render.find_blender(),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                script,
                "--",
                str(self.src),
            ],
            capture_output=True,
            check=True,
            timeout=60,
        )

    def test_linked_texture_and_animated_exposure(self):
        self.build(LIBRARY)
        out = self.root / "out"
        job = package(self.src / "scene.blend", out, dict(config(), frames=[1, 45, 49]))
        self.src.rename(self.root / "offline")
        doc = job.to_dict()
        self.assertEqual(
            set(doc["inputs"]["files"]), {"scene.blend", "lib/tex.png", "lib/oak.blend"}
        )
        self.assertEqual(preflight(job, out, out), job)
        for frame, exposure in [(1, -12.9), (45, -0.91), (49, -0.9)]:
            self.assertAlmostEqual(
                request(job, frame)["settings"]["exposure"], exposure, places=5
            )
        doc["picture"].pop("exposure_by_frame")
        old = RenderJob(json.dumps(doc))
        self.assertNotEqual(job.picture_hash, old.picture_hash)
        with self.assertRaisesRegex(ValueError, "frame 1"):
            preflight(old, out, out)
        doc["picture"]["samples"] += 1
        with self.assertRaisesRegex(ValueError, "frame 1"):
            preflight(RenderJob(json.dumps(doc)), out, out, resolve=True)

    def test_embedded_shader_script(self):
        self.build(
            LIBRARY
            + """
material = bpy.data.materials.new("scripted")
material.use_nodes = True
material.use_fake_user = True
node = material.node_tree.nodes.new("ShaderNodeScript")
node.script = bpy.data.texts.new("internal")
bpy.ops.wm.save_as_mainfile(filepath=str(root / "scene.blend"))
"""
        )
        with self.assertRaisesRegex(ValueError, "script"):
            package(self.src / "scene.blend", self.root / "unsafe", config())

    def test_unbaked_collection_instance(self):
        self.build(INSTANCE)
        with self.assertRaisesRegex(ValueError, "disk bake"):
            package(self.src / "scene.blend", self.root / "unsafe", config())

    def test_disk_bake(self):
        self.build(BAKE)
        scene = self.src / "fabric.blend"
        with self.assertRaisesRegex(ValueError, "disk bake"):
            package(scene, self.root / "unsafe", config())
        cfg = dict(config(), independence="baked")
        out = self.root / "baked"
        job = package(scene, out, cfg)
        self.assertEqual(len(job.to_dict()["inputs"]["files"]), 4)
        next(self.src.glob("*/*000002*.bphys")).unlink()
        with self.assertRaises(ValueError):
            package(scene, self.root / "incomplete", cfg)
        self.assertEqual(preflight(job, out, out), job)
        from contextlib import closing

        from blender_dispatch import assemble, reference_run
        from blender_state import Journal

        with closing(Journal(out / "reference.sqlite")) as db:
            report = reference_run(job, out, db)
            self.assertEqual(report["valid"], 3)
            self.assertTrue(assemble(db, job, out).is_file())


LIBRARY = """
import bpy,sys
from pathlib import Path
root=Path(sys.argv[-1]).resolve()
lib=root/"lib"
lib.mkdir(parents=True,exist_ok=True)
img=bpy.data.images.new("texture",width=4,height=4)
img.filepath_raw=str(lib/"tex.png")
img.file_format='PNG'
img.save()
mat=bpy.data.materials.new('wood')
mat.use_nodes=True
mat.node_tree.nodes.new('ShaderNodeTexImage').image=img
bpy.context.object.data.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath=str(lib/'oak.blend'),relative_remap=True)
img.filepath="//tex.png"
bpy.ops.wm.save_as_mainfile(filepath=str(lib/'oak.blend'))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.camera_add()
bpy.context.scene.camera=bpy.context.object
with bpy.data.libraries.load(str(lib/'oak.blend'),link=True) as (src,dst):
 dst.objects=['Cube']
bpy.context.collection.objects.link(dst.objects[0])
s=bpy.context.scene
s.render.engine="CYCLES"
s.cycles.denoiser="OPENIMAGEDENOISE"
s.render.image_settings.color_mode="RGB"
s.render.resolution_percentage=100
s.frame_end=49
for n,v in [(1,-12.9),(45,-.91),(49,-.9)]:
 s.view_settings.exposure=v
 s.view_settings.keyframe_insert(data_path="exposure",frame=n)
s.frame_set(49)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'scene.blend'))
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'scene.blend'))
"""


BAKE = """
import bpy,sys
from pathlib import Path
root=Path(sys.argv[-1]).resolve()
root.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.camera_add()
s=bpy.context.scene
s.camera=bpy.context.object
s.render.engine="CYCLES"
s.cycles.denoiser="OPENIMAGEDENOISE"
s.render.image_settings.color_mode="RGB"
s.render.resolution_x=64
s.render.resolution_y=32
s.render.resolution_percentage=100
s.cycles.samples=2
s.frame_end=3
bpy.ops.mesh.primitive_plane_add()
o=bpy.context.object
cloth=o.modifiers.new("cloth","CLOTH")
c=cloth.point_cache
c.frame_start=1
c.frame_end=3
bpy.ops.wm.save_as_mainfile(filepath=str(root/'fabric.blend'))
c.use_disk_cache=True
bpy.ops.ptcache.bake_all(bake=True)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'fabric.blend'))
"""


INSTANCE = """
import bpy, sys
from pathlib import Path
root = Path(sys.argv[-1]).resolve()
root.mkdir()
bpy.ops.wm.read_factory_settings(use_empty=True)
group = bpy.data.collections.new("Hidden")
item = bpy.data.objects.new("Cloth", bpy.data.meshes.new("Mesh"))
group.objects.link(item)
item.modifiers.new("simulation", "CLOTH")
bpy.data.libraries.write(str(root / "hidden.blend"), {group})
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(root / "hidden.blend"), link=True) as (_, dst):
    dst.collections = ["Hidden"]
instance = bpy.data.objects.new("Instance", None)
instance.instance_type = "COLLECTION"
instance.instance_collection = dst.collections[0]
scene = bpy.context.scene
scene.collection.objects.link(instance)
bpy.ops.object.camera_add()
scene.camera = bpy.context.object
assert "Cloth" not in scene.objects
bpy.ops.wm.save_as_mainfile(filepath=str(root / "scene.blend"))
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(root / "scene.blend"))
"""
