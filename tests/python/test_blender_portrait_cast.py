"""Append the same animated rig twice and verify both performances after reopening."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class PortraitCast(unittest.TestCase):
    def run_blender(self, script):
        prelude = """
import bpy
import sys
import unittest
from math import pi
from mathutils import Vector
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from lib.blender.portrait_cast import append_portrait, placement
case = unittest.TestCase()
root = Path(sys.argv[-1])
source = root / "player.blend"
"""
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [
                    shutil.which("blender"),
                    "-b",
                    "--factory-startup",
                    "--disable-autoexec",
                    "--python-exit-code",
                    "1",
                    "--python-expr",
                    prelude + script,
                    "--",
                    str(Path(tmp).resolve()),
                ],
                cwd=Path(__file__).resolve().parents[2],
                capture_output=True,
                text=True,
                timeout=90,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_play_two_copies_at_different_times(self):
        self.run_blender("""
src = bpy.context.scene
body = bpy.data.objects["Cube"]
pivot = bpy.data.objects.new("Pivot", None)
src.collection.objects.link(pivot)
body.parent = pivot
body.location = (1, 0, 0)
body.shape_key_add(name="Basis")
tip = body.shape_key_add(name="Tip")
tip.data[0].co.z += 1
for f,value in [(1,0),(6,.8),(11,.3),(16,1)]:
    pivot.location.x = value
    pivot.keyframe_insert(data_path="location", frame=f)
    tip.value = value
    tip.keyframe_insert(data_path="value", frame=f)
# Several points have free handles. A fractional shift of just the key times
# can still pass a test that only samples at the keys.
for a in bpy.data.actions:
    for curve in a.layers[0].strips[0].channelbags[0].fcurves:
        for pt in curve.keyframe_points:
            pt.handle_left_type = pt.handle_right_type = 'FREE'
            pt.handle_left = (pt.co.x-1, pt.co.y-.15)
            pt.handle_right = (pt.co.x+1, pt.co.y+.25)
        curve.update()
truth = []
for i in range(1,17):
    src.frame_set(i)
    truth.append((pivot.location.x, tip.value))
bpy.ops.wm.save_as_mainfile(filepath=str(source))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
other = bpy.data.objects.new("Pivot", None)
sc.collection.objects.link(other)
other.location.x = 2.
other.keyframe_insert(data_path="location", frame=1)
a = append_portrait(source, "First")
b = append_portrait(source, "Second", delay=2.5)
for portrait in (a,b):
    case.assertEqual(set(portrait.objects), {"Cube","Pivot"})
    case.assertEqual(portrait.objects["Cube"].parent, portrait.objects["Pivot"])
    case.assertNotIn(portrait.objects["Cube"].name, sc.objects)
case.assertNotEqual(a.objects["Pivot"], b.objects["Pivot"])
case.assertNotEqual(a.objects["Pivot"].animation_data.action, b.objects["Pivot"].animation_data.action)
case.assertNotEqual(a.objects["Cube"].data.shape_keys, b.objects["Cube"].data.shape_keys)
case.assertEqual(len(sc.objects),3)
case.assertIsNone(sc.camera)
a.handle.matrix_world = placement((1,0,0), (3,1,2), scale=2.,yaw=pi/2)
b.handle.matrix_world = placement((1,0,0), (-3,1,2))
bpy.context.view_layer.update()
for src_point,dest in [((1,0,0),(3,1,2)),((2,0,0),(3,3,2))]:
    case.assertLess((a.handle.matrix_world@Vector(src_point)-Vector(dest)).length,1.e-5)
names = [(p.handle.name, p.objects["Pivot"].name, p.objects["Cube"].name) for p in (a,b)]
saved = root/"together.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(saved))
source.rename(root/"not-there.blend")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=str(saved), load_ui=False, use_scripts=False)
sc=bpy.context.scene
case.assertFalse(any(lib.users_id for lib in bpy.data.libraries))
case.assertEqual(len(sc.objects),3)
original = sc.objects["Pivot"].animation_data.action
case.assertEqual(original.layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points[0].co.x,1.)
for (handle,pivot,body),delay in zip(names,[0.,2.5]):
    objs=sc.objects[handle].instance_collection.objects
    for i,(x, amount) in enumerate(truth,1):
        f=i+delay
        sc.frame_set(int(f),subframe=f-int(f))
        case.assertAlmostEqual(objs[pivot].location.x,x,places=5)
        case.assertAlmostEqual(objs[body].data.shape_keys.key_blocks["Tip"].value,amount,places=5)
""")

    def test_retime_curves_in_a_reopened_shot(self):
        self.run_blender("""
src = bpy.context.scene
body = bpy.data.objects["Cube"]
body.shape_key_add(name="Basis")
tip = body.shape_key_add(name="Tip")
tip.data[0].co.x += .4
for f,value in [(12,0),(15,.9),(24,.32),(37,1),(50,.74)]:
    body.location = (value, .5-value, value+.9)
    body.keyframe_insert(data_path="location", frame=f)
    tip.value = value
    tip.keyframe_insert(data_path="value", frame=f)
curves=body.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
for p in curves[0].keyframe_points:
    p.handle_left_type = p.handle_right_type = 'FREE'
    p.handle_left = (p.co.x-.65, p.co.y-.18)
    p.handle_right = (p.co.x+1.6, p.co.y+.31)
for p in curves[1].keyframe_points:
    p.interpolation = 'LINEAR'
for p in curves[2].keyframe_points:
    p.interpolation = 'CONSTANT'
for c in curves:
    c.update()
# The shape key retains automatic handles. Include fractional input
# times, cuts that start inside a curve and a hold past the last key.
rates=[(13.75,.4,2.25),(18.,1.25,0.),(31.,.8,1.)]
truth=[]
for start,step,delay in rates:
    points=[]
    for i in range(52):
        t=start+i*step-delay
        src.frame_set(int(t),subframe=t-int(t))
        points.append((*body.location,tip.value))
    truth.append(points)
bpy.ops.wm.save_as_mainfile(filepath=str(source))
bpy.ops.wm.read_factory_settings(use_empty=True)
names=[]
for i,(start,step,delay) in enumerate(rates):
    p=append_portrait(source,f"Player{i}",source_start=start,source_step=step,delay=delay)
    names.append((p.handle.name,p.objects["Cube"].name))
saved=root/"timeline.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(saved))
source.rename(root/"moved.blend")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=str(saved),load_ui=False,use_scripts=False)
sc=bpy.context.scene
for (handle,cube),expected in zip(names,truth):
    obj=sc.objects[handle].instance_collection.objects[cube]
    tip=obj.data.shape_keys.key_blocks["Tip"]
    for i,target in enumerate(expected,1):
        sc.frame_set(i)
        for actual,want in zip((*obj.location,tip.value),target):
            case.assertAlmostEqual(actual,want,delta=2e-5,msg=str((handle,i,actual,want)))
""")

    def test_invalid_clocks_and_curve_types(self):
        self.run_blender("""
body=bpy.data.objects["Cube"]
for k in (3,4):
    body.keyframe_insert(data_path="location",frame=k)
bpy.ops.wm.save_as_mainfile(filepath=str(source))
unsupported=root/"elastic.blend"
c=body.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0]
c.keyframe_points[0].interpolation='ELASTIC'
bpy.ops.wm.save_as_mainfile(filepath=str(unsupported))
bpy.ops.wm.read_factory_settings(use_empty=True)
for args in (dict(source_start=float("nan")),dict(source_step=float("inf")),dict(source_step=0),
             dict(source_step=-1),dict(source_step=1.e-50),dict(source_start=1.e14)):
    with case.assertRaises(ValueError):
        append_portrait(source,"No",**args)
with case.assertRaisesRegex(ValueError,"Bezier"):
    append_portrait(unsupported,"No",source_step=.5)
case.assertEqual(len(bpy.context.scene.objects),0)
""")

    def test_reject_unsupported_sources_and_transform(self):
        self.run_blender("""
for args in ({"scale":0}, {"scale":float('nan')}, {"yaw":float('inf')}):
    with case.assertRaises(ValueError):
        placement((0,0,0),(0,0,0),**args)
with case.assertRaises(ValueError):
    placement((0,0),(0,0,0))
body=bpy.data.objects["Cube"]
body.keyframe_insert(data_path="location",frame=1)
action=body.animation_data.action
action.layers[0].strips[0].channelbags[0].fcurves[0].modifiers.new('NOISE')
bpy.ops.wm.save_as_mainfile(filepath=str(source))
body.animation_data.nla_tracks.new().strips.new("First",1,action)
track=root/"nla.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(track))
bpy.ops.wm.read_factory_settings(use_empty=True)
with case.assertRaisesRegex(ValueError,'finite delay'):
    append_portrait(source,"No",delay=float("inf"))
with case.assertRaisesRegex(ValueError,'modifiers'):
    append_portrait(source,"No",delay=1)
with case.assertRaisesRegex(ValueError,'NLA'):
    append_portrait(track,"No",delay=1)
case.assertEqual(len(bpy.context.scene.objects),0)
""")
