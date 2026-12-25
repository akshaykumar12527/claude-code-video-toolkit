"""A pair of triangles meets only on the middle frame."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


FIXTURE = """
import bpy
import sys
sys.path.insert(0, "examples/unreal-studio")
from check_overlap import overlaps

scene = bpy.context.scene
mesh = bpy.data.meshes.new("pair")
mesh.from_pydata(
    [(-1,-1,0), (1,-1,0), (0,1,0), (3,0,-1), (3,0,1), (4,0,0)],
    [], [(0,1,2), (3,4,5)],
)
obj = bpy.data.objects.new("pair", mesh)
scene.collection.objects.link(obj)
obj.vertex_groups.new(name="left").add([0,1,2], 1, "REPLACE")
obj.vertex_groups.new(name="right").add([3,4,5], 1, "REPLACE")
obj.shape_key_add(name="Basis")
key = obj.shape_key_add(name="Slide")
for i in range(3,6):
    key.data[i].co.x -= 3
for frame, value in [(1,0), (2,1), (3,0)]:
    key.value = value
    key.keyframe_insert(data_path="value", frame=frame)
assert overlaps(scene, "left", "right", 1, 3) == [2]
assert overlaps(scene, "left", "right", 1, 1) == []
assert overlaps(scene, "left", "right", 2, 2) == [2]
for args in [("left","right",3,2), ("left","left",1,2), ("left","absent",1,3)]:
    try:
        overlaps(scene, *args)
    except ValueError:
        continue
    raise AssertionError(args)
def must_reject(message):
    try:
        overlaps(scene, "left", "right", 1, 1)
    except ValueError as exc:
        assert message in str(exc), exc
    else:
        raise AssertionError(message)

obj.hide_viewport = True
must_reject("viewport")
obj.hide_viewport = False
rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
scene.collection.objects.link(rig)
modifier = obj.modifiers.new("Rig", "ARMATURE")
modifier.object = rig
modifier.show_viewport = False
must_reject("Inactive armature")
print("overlap fixture passed")
"""


class TestOverlap(unittest.TestCase):
    @unittest.skipUnless(shutil.which("blender"), "Needs Blender")
    def test_middle_frame(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "fixture.py"
            script.write_text(FIXTURE)
            result = subprocess.run(
                ["blender", "-b", "--factory-startup", "--disable-autoexec",
                 "--python-exit-code", "1", "-P", str(script)],
                env=dict(os.environ, BLENDER_USER_CONFIG=folder),
                cwd=Path(__file__).resolve().parents[2],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("overlap fixture passed", result.stdout)
