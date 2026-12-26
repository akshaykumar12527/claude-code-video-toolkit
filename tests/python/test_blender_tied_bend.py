"""Protect tied hair from a shoulder that moves into it only at a half frame."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


def exercise():
    sys.path[:0] = [str(ROOT / "lib/blender"), str(ROOT / "tests/python")]
    from types import SimpleNamespace
    import bpy
    import numpy as np
    from hair_base import coords
    from tied_bend import protect
    from hairstyles import fit
    from test_blender_hair_beard import synthetic

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    def add(name, p=None):
        data = None
        if p is not None:
            data = bpy.data.meshes.new(name)
            data.from_pydata(p, [], [(0, 1, 2)])
            data.update()
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        return obj

    head = add("Head")
    body = add("Shoulder", [(-2, 1.30, -2.2), (2, 1.30, -2.2), (0, 1.30, -0.2)])
    for frame, offset in [(1, -1), (1.5, 0), (2, -1), (3, -1)]:
        body.location.y = offset
        body.keyframe_insert("location", frame=frame)
    points = [(-0.06, 1.10, -1.56), (0.06, 1.16, -1.55), (0, 1.14, -1.50)]
    pieces = [add(name, points) for name in ("Strand", "Band")]
    for obj in pieces:
        obj.parent = head
        obj.shape_key_add(name="Basis", from_mix=False)
        key = obj.shape_key_add(name="Follow through", from_mix=False)
        for v in key.data:
            v.co.x += 0.28
        for frame in [1, 2, 3]:
            key.value = 0.0
            key.keyframe_insert("value", frame=frame)
    g = SimpleNamespace(
        body=body,
        person=SimpleNamespace(head=head),
        loose=pieces,
        swing=[0.0] * 3,
        frame=SimpleNamespace(scale=1.0, axes=np.eye(3), local=lambda v: v),
        size=1.0,
        shift=np.zeros(3),
        width=1.0,
        skull=SimpleNamespace(centre=np.zeros(3)),
        tri=np.array([[0, 1, 2]]),
        mask=np.zeros(3, bool),
    )
    scene.frame_set(9, subframe=0.625)
    for start in [True, 1.5, 2]:
        with np.testing.assert_raises(ValueError):
            protect(g, start)
    saved = g.swing
    g.swing = [0.0, 0.1, 0.0]
    with np.testing.assert_raises_regex(ValueError, "swing"):
        protect(g, 1)
    g.swing = saved
    body.hide_viewport = True
    with np.testing.assert_raises_regex(ValueError, "viewport"):
        protect(g, 1)
    body.hide_viewport = False
    assert scene.frame_current == 9 and scene.frame_subframe == 0.625
    g.tri = np.array([[2, 1, 0]])
    with np.testing.assert_raises_regex(ValueError, "topology"):
        protect(g, 1)
    g.tri = np.array([[0, 1, 2]])
    result = protect(g, 1)
    np.testing.assert_allclose(result["samples"], [0, 0.235, 0, 0, 0], atol=1.0e-6)
    assert scene.frame_current == 9 and scene.frame_subframe == 0.625
    assert abs(result["peak_m"] - 0.235) < 1.0e-6
    for i, depth in enumerate(result["curve"]):
        scene.frame_set(1 + i // 2, subframe=(i % 2) * 0.5)
        for obj in pieces:
            ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            actual = coords(ev.data.vertices) - points
            np.testing.assert_allclose(actual, np.tile([0.0, depth, 0.0], (3, 1)), atol=1.0e-6)
    with np.testing.assert_raises(ValueError):
        protect(g, 1)

    for style in ["short", "long", "braid", "ponytail"]:
        p = synthetic()
        result = fit(p, style, first=5, last=8)
        if style in ("short", "long"):
            with np.testing.assert_raises(ValueError):
                protect(result, 5)
        else:
            report = protect(result, 5)
            assert len(report["curve"]) == 7
            assert report["peak_m"] == 0.0
            assert all(len(o.data.shape_keys.key_blocks) == 2 for o in result.loose)
    print("Checked the tied length")


class BendTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_key_the_clearance(self):
        result = subprocess.run(
            [
                shutil.which("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "-t",
                "4",
                "-P",
                str(Path(__file__).resolve()),
                "--",
                "exercise",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Checked the tied length", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
