"""Exercise both bands against their moving loose meshes inside Blender."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


def exercise():
    sys.path[:0] = [str(ROOT / "lib/blender"), str(ROOT / "tests/python")]
    import bpy
    import numpy as np
    from mathutils.bvhtree import BVHTree
    from hairstyles import fit
    from hair_base import coords
    from test_blender_hair_beard import synthetic

    def triangles(ob):
        mesh = ob.data
        mesh.calc_loop_triangles()
        faces = np.empty(3 * len(mesh.loop_triangles), np.int32)
        mesh.loop_triangles.foreach_get("vertices", faces)
        return coords(mesh.vertices), faces.reshape(-1, 3)

    def test(band, lock):
        v, f = triangles(band)
        # Exclude the two solid caps. The hair has to pass through them.
        wall = f[np.ptp(f // 32, axis=1) > 0]
        assert len(wall) == 2 * 9 * 32
        tree = BVHTree.FromPolygons(v.tolist(), wall.tolist(), all_triangles=True)
        p, t = triangles(lock)
        near = (p >= v.min(0))[t].any(1).all(1) & (p <= v.max(0))[t].any(1).all(1)
        assert np.any(near)
        indices, rel = np.unique(t[near].ravel(), return_inverse=True)
        hair = BVHTree.FromPolygons(p[indices].tolist(), rel.reshape(-1, 3).tolist(), all_triangles=True)
        assert not tree.overlap(hair), (band.name, lock.name)

    for style in ["braid", "ponytail"]:
        for fine in [False, True]:
            p = synthetic()
            scene = bpy.context.scene
            for i, yaw in enumerate([0.0, 0.04, 0.42, -0.33, 0.1], 1):
                p.head.rotation_euler.z = yaw
                p.head.keyframe_insert("rotation_euler", frame=i)
            hair = fit(p, style, fine=fine, first=1, last=5)
            assert 0.0 < hair.tie_ratio < 1.0
            bands = [o for o in hair.objects if "Copper tie" in o.name]
            lengths = [o for o in hair.loose if o not in bands]
            assert len(bands) == (2 if style == "braid" else 1) and len(lengths) == 2
            assert max(map(abs, hair.swing)) > 0.0
            for tick in range(2, 11):
                scene.frame_set(tick // 2, subframe=0.5 * (tick % 2))
                graph = bpy.context.evaluated_depsgraph_get()
                for band in bands:
                    for lock in lengths:
                        test(band.evaluated_get(graph), lock.evaluated_get(graph))
    print("Both ties checked")


class TiedMeshTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_tie_wall(self):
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
        self.assertIn("Both ties checked", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
