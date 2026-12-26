"""Neck and shoulder weights under a turn, including a separate mask in Blender."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from collar_turn import repair


def strip():
    # A strip on a jacket beside an unconnected row on the inside of a sleeve.
    i = np.arange(35)
    x = i * 0.004
    co = np.column_stack([x, np.full(len(x), 0.169), np.zeros(len(x))])
    co = np.vstack([co, co + [0, 0.0001, 0]])
    edges = np.column_stack([i[:-1], i[1:]])
    edges = np.vstack([edges, edges + len(i)])
    neck = np.r_[i < 17, np.zeros(len(i))]
    w = np.column_stack([neck, (1 - neck) * 0.3, (1 - neck) * 0.7])
    return co, edges, w


class CollarTurn(unittest.TestCase):
    def test_turn_preserves_weight_and_touches_only_one_surface(self):
        co, edges, w = strip()
        before = w.copy()
        changed, mask = repair(co, edges, w, 0, width=0.035)
        self.assertTrue(mask[16] and mask[17])
        self.assertFalse(mask[35:].any())
        np.testing.assert_array_equal(w, before)
        np.testing.assert_array_equal(changed[~mask], w[~mask])
        np.testing.assert_allclose(changed.sum(axis=1), 1)
        self.assertTrue((changed >= 0).all())
        np.testing.assert_allclose(changed[:, 1] * 7, changed[:, 2] * 3, atol=1e-7)

        def stretch(weights):
            angle = np.radians(32)
            c, s = np.cos(angle), np.sin(angle)
            turn = co @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
            moved = co + (turn - co) * weights[:, :1]
            return np.linalg.norm(moved[edges[:, 0]] - moved[edges[:, 1]], axis=1).max() / 0.004

        self.assertGreater(stretch(w), 20)
        self.assertLess(stretch(changed), 3)

    def test_protect_rigid_points_and_keep_a_smooth_fit(self):
        co, edges, w = strip()
        fixed = np.arange(len(w)) < 14
        after, mask = repair(co, edges, w, 0, 0.035, fixed)
        self.assertFalse(np.any(mask & fixed))
        np.testing.assert_array_equal(after[fixed], w[fixed])
        after, mask = repair(co, edges, w, 1, 0.005)
        self.assertFalse(mask.any())
        np.testing.assert_array_equal(w, after)

    def test_declines_invalid_or_unpinned_input(self):
        co, e, w = strip()
        for bad in (
            (co, e, w, 0, 0.3),
            (co, e, w * 1.1, 0),
            (co, e, w, 5),
            (co, e - 1, w, 0),
            (co, e, w, 0, 0.02, [False]),
            (co, e, w, 0, np.nan),
        ):
            with self.assertRaises(ValueError):
                repair(*bad)

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_apply_in_blender(self):
        program = """
import sys
sys.path.insert(0,'lib/blender')
import bpy
import numpy as np
from types import SimpleNamespace
from collar_turn import adjust

me=bpy.data.meshes.new("Sleeve")
me.from_pydata([(i*.004,0.,0.) for i in range(35)],[(i,i+1) for i in range(34)],[])
body=bpy.data.objects.new("Shoulder",me)
bpy.context.scene.collection.objects.link(body)
for name,ids in (("neck",range(17)),("spine",range(17,35)),("mask",[16])):
    body.vertex_groups.new(name=name).add(list(ids),1.,'REPLACE')
bones={name: SimpleNamespace(use_deform=True) for name in ('neck','spine')}
p=SimpleNamespace(body=body,rig=SimpleNamespace(data=SimpleNamespace(bones=bones)))
pin=np.arange(35)<14
assert adjust(p,pin,.035)>2
assert body.vertex_groups["mask"].weight(16)==1
assert 0<body.vertex_groups["neck"].weight(16)<1
assert body.vertex_groups["neck"].weight(13)==1
for v in me.vertices:
    assert abs(sum(m.weight for m in v.groups if m.group!=2)-1)<1e-6
"""
        result = subprocess.run(
            [
                shutil.which("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                program,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
