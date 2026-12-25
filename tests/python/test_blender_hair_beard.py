"""Fit brows and facial hair to a synthetic painted head and move the skin beneath."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]


def synthetic():
    import bpy
    import json
    from types import SimpleNamespace
    import numpy as np
    from test_blender_hair_fit import head, model
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    p, colours, weight, tri = model(tail=False)
    frame = head()
    me = bpy.data.meshes.new("Painted")
    me.from_pydata(frame.rest(p).tolist(), [], tri.tolist())
    me.update()
    body = bpy.data.objects.new("Model", me)
    scene.collection.objects.link(body)
    body["face"] = json.dumps(
        dict(
            eyes=frame.rest([[-0.5, 0, 0], [0.5, 0, 0]]).tolist(),
            brows=frame.rest(frame.brows).tolist(),
            mouth=frame.rest(frame.mouth).tolist(),
            brow_size=(frame.brow_size * frame.scale).tolist(),
            mouth_width=frame.mouth_width * frame.scale,
            half_width=frame.width * frame.scale,
            chin=frame.origin[2] + frame.chin * frame.scale,
        )
    )
    for label, values in (("neck", weight), ("spine", 1 - weight)):
        group = body.vertex_groups.new(name=label)
        for value in np.unique(values):
            group.add(np.flatnonzero(values == value).tolist(), float(value), "REPLACE")
    body.vertex_groups.new(name="guide").add([len(p) - 1], 0.38, "REPLACE")
    for key in ("Basis", "brow_up.L", "brow_up.R", "brow_tilt.L", "brow_tilt.R", "jaw", "smile", "frown"):
        body.shape_key_add(name=key, from_mix=False)
    texture, index = np.unique(colours, axis=0, return_inverse=True)
    img = bpy.data.images.new("Paint", len(texture), 1, float_buffer=True)
    rgba = np.column_stack([texture, np.ones(len(texture))])
    img.pixels.foreach_set(rgba.astype("f").ravel())
    img.update()
    mat = bpy.data.materials.new("Face")
    mat.use_nodes = True
    nd = mat.node_tree
    tex = nd.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nd.links.new(tex.outputs["Color"], nd.nodes.get("Principled BSDF").inputs["Base Color"])
    me.materials.append(mat)
    layer = me.uv_layers.new()
    u = (index.ravel()[tri.ravel()] + 0.5) / len(texture)
    layer.data.foreach_set("uv", np.column_stack([u, np.full_like(u, 0.5)]).astype("f").ravel())
    target = bpy.data.objects.new("Head", None)
    scene.collection.objects.link(target)
    target.location = Vector(frame.origin)
    bones = {name: SimpleNamespace(use_deform=True) for name in ("neck", "spine")}
    return SimpleNamespace(
        id="test",
        body=body,
        head=target,
        rig=SimpleNamespace(data=SimpleNamespace(bones=bones)),
        seat=Vector((0.0, 0.0, 0.0)),
        head_at=Vector(frame.origin),
    )


def exercise():
    sys.path[:0] = [str(ROOT / "lib/blender"), str(ROOT / "tests/python")]
    import bpy
    import numpy as np
    from hair_base import Bare, coords, put
    from hair_mesh import Skin
    from hair_beard import fit_bare_head

    p = synthetic()
    before = coords(p.body.data.vertices)
    for args in (dict(facial="eyes"), dict(seed=-1), dict(colour=(0, 0, np.nan))):
        with np.testing.assert_raises(ValueError):
            fit_bare_head(p, **args)
    duplicate = p.body.copy()
    with np.testing.assert_raises_regex(ValueError, "single-user"):
        fit_bare_head(p)
    bpy.data.objects.remove(duplicate, do_unlink=True)
    p.body.vertex_groups["neck"].add([0], 0.9, "REPLACE")
    with np.testing.assert_raises_regex(ValueError, "weights"):
        fit_bare_head(p)
    np.testing.assert_array_equal(coords(p.body.data.vertices), before)

    # Move a single corner onto the torso after the fit. Check all three
    # corners, even when the previous neck weights and both totals were fine.
    p = synthetic()
    g = Bare(p)
    g.reshape()
    original = Skin(g)
    _, hit = original.hits(0.5, 0.4)
    corner = int(hit[0, 1])
    assert p.body.vertex_groups["neck"].weight(corner) == 1
    for name in ("neck", "spine"):
        p.body.vertex_groups[name].add([corner], 0.5, "REPLACE")
    skin = Skin(g)
    affected = (g.tri == corner).any(1)
    assert original.rigid[affected].all()
    assert not skin.rigid[affected].any()
    with np.testing.assert_raises_regex(ValueError, "rigid"):
        skin.hits(0.5, 0.4)

    for facial in (None, "beard", "moustache", "stubble"):
        p = synthetic()
        # A nonuniform motion field distinguishes triangle sampling from
        # attaching every root to the nearest vertex or the whole chin.
        keys = p.body.data.shape_keys.key_blocks
        rest = coords(p.body.data.vertices)
        smile = rest.copy()
        smile[:, 2] += 0.004 * np.clip((1.56 - rest[:, 2]) * 24, 0, 1) * (rest[:, 0] * 4 + 0.4)
        put(keys["smile"].data, smile)
        p.head.scale = (0.72, 0.72, 0.72)
        result = fit_bare_head(p, facial, fine=facial in ("moustache", "stubble"), bold=not facial)
        assert p.body.vertex_groups["guide"].weight(len(result.v) - 1) > 0.379
        assert p.body.data.color_attributes.get("Scalp colour") is not None
        assert len(result.anchors) == (1 if facial is None else 2 if facial == "moustache" else 3)
        keys["brow_up.L"].value = 0.006
        keys["smile"].value = 0.73
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        moved = coords(p.body.evaluated_get(graph).data.vertices) - coords(p.body.data.vertices)
        for obj, indices, weights in result.anchors:
            assert obj.parent == p.head
            assert len(obj.data.polygons) > 0
            assert np.isfinite(coords(obj.data.vertices)).all()
            np.testing.assert_allclose(weights.sum(1), 1.0, atol=1e-6)
            assert all(
                p.body.vertex_groups["neck"].weight(i) > 0.99999 for i in np.unique(indices).tolist()
            )
            sample = (moved[indices] * weights[:, :, None]).sum(1)
            offset = coords(obj.evaluated_get(graph).data.vertices) - coords(obj.data.vertices)
            every = len(offset) // len(sample)
            expected = np.repeat(sample, every, axis=0)
            assert np.max(np.abs(expected)) > 1.0e-5
            np.testing.assert_allclose(offset * result.size, expected, atol=7.0e-7)
        with np.testing.assert_raises_regex(ValueError, "fresh copy"):
            fit_bare_head(p)
        print("OK", facial, flush=True)


class PaintedFacialHair(unittest.TestCase):
    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_build_on_a_fitted_mesh(self):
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
        self.assertIn("OK stubble", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
