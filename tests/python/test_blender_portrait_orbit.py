"""Check compression, bounds and evaluated geometry of the offline orbit."""

import base64
import gzip
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
import portrait_orbit


def unpack(meta, data):
    raw = gzip.decompress(base64.b64decode(data))
    k = meta["indices"]
    n = meta["vertices"]
    assert len(raw) == k * 4 + n * 9
    tri = np.cumsum(np.frombuffer(raw, "<i4", k), dtype=np.int64).reshape(-1, 3)
    p = np.frombuffer(raw, "<i2", n * 3, k * 4).reshape(-1, 3)
    normal = np.frombuffer(raw, "i1", n * 3, k * 4 + n * 6).reshape(-1, 3)
    return tri, p.astype(float), normal.astype(float) / 127


def unpack_clip(meta, data):
    raw = gzip.decompress(base64.b64decode(data))
    k, n = meta["indices"], meta["vertices"]
    frames = len(meta["patches"])
    count = sum(meta["patches"])
    start = k * 4 + count * 8
    assert len(raw) == start + n * frames * 9
    base = np.cumsum(np.frombuffer(raw, "<i4", k), dtype=np.int64)
    changes = np.frombuffer(raw, "<u4", 2 * count, 4 * k).reshape(-1, 2)
    cursor = 0
    indices = []
    for size in meta["patches"]:
        change = changes[cursor : cursor + size]
        ids = base.copy()
        ids[change[:, 0]] = change[:, 1]
        indices.append(ids.reshape(-1, 3))
        cursor += size
    points = np.frombuffer(raw, "<i2", frames * n * 3, start).reshape(frames, n, 3)
    normals = np.frombuffer(raw, "i1", frames * n * 3, start + n * frames * 6).reshape(frames, n, 3)
    return (
        np.array(indices),
        np.cumsum(points, axis=0, dtype="<i2").astype(float),
        np.cumsum(normals, axis=0, dtype="i1").astype(float) / 127,
    )


def triangle(d=0):
    return (
        np.array([[0, 0, d], [1, 0, d], [0, 2, d]], float),
        np.tile([0.0, 0.0, 1.0], (3, 1)),
        np.array([[2, 1, 0]]),
    )


def exercise():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    def add(name):
        p, _, tri = triangle()
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([*p.tolist(), [3000.0, 3000.0, 3000.0]], [], tri.tolist())
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        return obj

    a, b = add("PrivateA"), add("PrivateB")
    a.scale = (1.0, 2.0, 0.5)
    b.location.z = 3.0
    a.shape_key_add(name="Basis")
    raised = a.shape_key_add(name="Lift")
    raised.data[1].co.z = 2.0
    raised.value = 0.0
    raised.keyframe_insert("value", frame=1)
    raised.value = 1.0
    raised.keyframe_insert("value", frame=3)
    scene.frame_set(2, subframe=0.25)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "review.html"
        for base, detail in [([], [b]), ([a], [a]), ([a], [a.copy()])]:
            with np.testing.assert_raises(ValueError):
                portrait_orbit.save_orbit(path, base, detail=detail)
            assert not path.exists()
        # A disabled object can have its original mesh in the viewport graph.
        # Reject both ways to hide it, even when it is the second selection.
        a.hide_set(True)
        with np.testing.assert_raises_regex(ValueError, "viewport"):
            portrait_orbit.save_orbit(path, [b], detail=[a])
        assert a.hide_get() and not path.exists()
        a.hide_set(False)
        a.hide_viewport = True
        with np.testing.assert_raises_regex(ValueError, "viewport"):
            portrait_orbit.save_orbit(path, [a], detail=[b])
        assert a.hide_viewport and not path.exists()
        a.hide_viewport = False
        a.hide_render = True
        error = portrait_orbit.save_orbit(path, [a], detail=[b])
        assert scene.frame_current == 2 and scene.frame_subframe == 0.25
        page = path.read_text(encoding="utf-8")
        assert "PrivateA" not in page and "PrivateB" not in page
        assert "{{MESH}}" not in page and "{{SETTINGS}}" not in page
        payload = re.search(r'id="data">([^<]+)</script>', page)[1]
        meta = json.loads(
            re.search(r"const \{vertices,indices,split,views,first,fps,patches=\[0\]\}=(.+);", page)[1]
        )
        assert meta["vertices"] == 6 and meta["split"] == 3 and meta["indices"] == 6
        _, p, n = unpack(meta, payload)
        # One loose point must not change the bounds. Read the evaluated shape
        # key and the nonuniform scale independently of the exporter.
        expected = raised.value
        assert 0.5 < expected < 1
        np.testing.assert_allclose((p[1] - p[0]) * 2 / 32767, [1, 0, expected], atol=0.0001)
        np.testing.assert_allclose((p[3] - p[0]) * 2 / 32767, [0, 0, 3], atol=0.0001)
        assert abs(np.dot(n[0], [1, 0, expected])) < 0.01 and abs(n[0, 2]) > 0.5
        assert error < 0.00006
        with np.testing.assert_raises(FileExistsError):
            portrait_orbit.save_orbit(path, [b])
        assert path.read_text(encoding="utf-8") == page
        motion = Path(temp) / "turn.html"
        scene.render.fps = 30
        scene.render.fps_base = 1.001
        for first, last in [(3, 1), (None, 2), (2, None), (True, 2), (1, 3.5)]:
            with np.testing.assert_raises(ValueError):
                portrait_orbit.save_orbit(motion, [a], first=first, last=last)
            assert not motion.exists()
        portrait_orbit.save_orbit(motion, [a], detail=[b], first=1, last=3)
        assert scene.frame_current == 2 and scene.frame_subframe == 0.25
        clip = motion.read_text(encoding="utf-8")
        assert "PrivateA" not in clip and "PrivateB" not in clip
        payload = re.search(r'id="data">([^<]+)</script>', clip)[1]
        meta = json.loads(
            re.search(r"const \{vertices,indices,split,views,first,fps,patches=\[0\]\}=(.+);", clip)[1]
        )
        assert meta["first"] == 1 and abs(meta["fps"] - 30 / 1.001) < 0.00001
        ids, poses, _ = unpack_clip(meta, payload)
        assert ids.shape == (3, 2, 3) and poses.shape == (3, 6, 3)
        np.testing.assert_allclose(
            (poses[:, 1, 2] - poses[:, 0, 2]) * 2 / 32767, [0, 0.5, 1.0], atol=0.0001
        )
        np.testing.assert_array_equal(poses[0, 3:], poses[2, 3:])
        # An error halfway through must leave the frame and subframe intact.
        a.hide_viewport = False
        a.keyframe_insert("hide_viewport", frame=1)
        a.hide_viewport = True
        a.keyframe_insert("hide_viewport", frame=2)
        bad = Path(temp) / "bad.html"
        with np.testing.assert_raises(ValueError):
            portrait_orbit.save_orbit(bad, [a], first=1, last=3)
        assert not bad.exists() and scene.frame_current == 2 and scene.frame_subframe == 0.25
        # An artist can link a character whose object names match a local cast member.
        file = str(Path(temp) / "cast.blend")
        bpy.data.libraries.write(file, {b})
        with bpy.data.libraries.load(file, link=True) as (_, imported):
            imported.objects = [b.name]
        other = imported.objects[0]
        scene.collection.objects.link(other)
        assert b.name == other.name and b != other
        portrait_orbit.save_orbit(Path(temp) / "cast.html", [b], detail=[other])
    print("Checked evaluated geometry")


class OrbitTests(unittest.TestCase):
    def test_round_trip_with_two_scales_and_reversed_indices(self):
        base, detail = triangle(), triangle(1.0)
        detail[0][:, :2] *= 0.001
        meta, data, error = portrait_orbit._pack([base, detail], 1)
        self.assertEqual(len(meta["views"]), 3)
        self.assertEqual(meta["split"], 3)
        tri, p, n = unpack(meta, data)
        self.assertLessEqual(error, np.sqrt(3) * 0.5 / 32767)
        np.testing.assert_array_equal(tri, [[2, 1, 0], [5, 4, 3]])
        np.testing.assert_array_equal(n, [[0, 0, 1]] * 6)
        np.testing.assert_allclose(
            p / 32767 + [0.5, 1, 0.5], np.vstack([base[0], detail[0]]), atol=0.5 / 32767
        )
        for group, view in zip((p, p[:3], p[3:]), meta["views"]):
            self.assertAlmostEqual(np.linalg.norm(group - view[:3], axis=1).max(), view[3])
        self.assertLess(meta["views"][-1][3], meta["views"][0][3] * 0.002)

    def test_one_layer_and_translation(self):
        p, n, t = triangle()
        meta, data, _ = portrait_orbit._pack([(p, n, t)], 1)
        self.assertEqual(meta["indices"], meta["split"])
        self.assertEqual(len(meta["views"]), 1)
        self.assertEqual(data, portrait_orbit._pack([(p + [1e7, -1e6, 42], n, t)], 1)[1])

    def test_catch_invalid_data_before_casting(self):
        p, n, t = triangle()
        for parts, count in [
            ([], 0),
            ([(p, n, t)], 0),
            ([(p, n, t + 1)], 1),
            ([(p, n[:2], t)], 1),
            ([(p, n + np.nan, t)], 1),
            ([(p + np.inf, n, t)], 1),
            ([(p * 0, n, t)], 1),
            ([(p, n, t), (p * 1e-10, n, t)], 1),
        ]:
            with self.assertRaises(ValueError):
                portrait_orbit._pack(parts, count)

    def test_motion_on_one_grid_and_changing_diagonal(self):
        points = np.array([[0, 0, 0], [0.5, 0, 0], [0.5, 1, 0], [0, 1, 0]], float)
        normal = np.tile([0.0, 0.0, 1.0], (4, 1))
        faces = np.array([[0, 1, 2], [0, 2, 3]])
        other = np.array([[0, 1, 3], [1, 2, 3]])
        start = (points, normal, faces)
        end = (points + [0, 0, 5], -normal, other)
        fixed = triangle(2.0)
        meta, data, error = portrait_orbit._sequence([[start, fixed], [end, fixed], [start, fixed]], 1)
        tri, p, n = unpack_clip(meta, data)
        self.assertEqual(meta["patches"], [0, 2, 0])
        np.testing.assert_array_equal(tri[:, :2], [faces, other, faces])
        np.testing.assert_array_equal(tri[:, 2], [[6, 5, 4]] * 3)
        # Both signed differences exceed their integer ranges and have to wrap.
        np.testing.assert_array_equal(p[:, 0, 2], [-32767, 32767, -32767])
        np.testing.assert_array_equal(n[:, 0, 2], [1, -1, 1])
        np.testing.assert_array_equal(p[0], p[2])
        self.assertLess(error, 0.0001)
        for group, view in zip([p, p[:, :4], p[:, 4:]], meta["views"]):
            self.assertAlmostEqual(np.linalg.norm(group - view[:3], axis=2).max(), view[3])

    def test_reject_oversized_clip_at_first_pose(self):
        def frames():
            yield [triangle()]
            self.fail("Evaluated another frame after exceeding the size limit")

        with self.assertRaisesRegex(ValueError, "fewer vertices"):
            portrait_orbit._sequence(frames(), 1, expected=2**31 // 27)

    def test_changed_counts_or_loss_of_detail(self):
        p, n, t = triangle()
        extra = (np.vstack([p, p + 1]), np.vstack([n, n]), np.vstack([t, t + 3]))
        for frames in [
            [],
            [[triangle()], [extra]],
            [[triangle()], [triangle(), triangle()]],
            [[triangle()], [triangle(1.0e12)]],
        ]:
            with self.assertRaises(ValueError):
                portrait_orbit._sequence(frames, 1)

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_freeze_evaluated_pose(self):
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
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Checked evaluated geometry", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
