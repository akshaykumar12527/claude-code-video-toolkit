"""Build swept hair on synthetic fitted heads in Blender. No textures or models on disk."""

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
    from hairstyles import fit, STYLES
    from hair_base import coords
    from test_blender_hair_beard import synthetic

    # Isolate the root colour from the direction and density of the locks.
    from hair_base import Bare
    from hair_guides import Scalp
    from hair_fit import blend, ease

    for style, shade, amount in (("short", 0.86, 1.0), ("buzz", 0.89, 0.94)):
        for delta, shift in ((-0.1, 0.0), (0.1, 0.5), (0.3, 1.0)):
            p = synthetic()
            base = Bare(p)
            colour = base.skin + delta
            guide = Scalp(base, seed=27, fine=False)
            a, b = base.skull.angles(base.v)
            depth = (b - guide.line(a)) * 1.18 * base.frame.scale * base.width
            weight = ease(depth / 0.011 + 0.23 - shift) * base.mask * amount
            assert np.any((weight > 0) & (weight < 1))
            expected = colour * (shade + 0.04 * np.sin(33 * a)[:, None])
            cut = fit(p, style, colour=colour)
            np.testing.assert_allclose(cut.tint, blend(base.tint, expected, weight), atol=1e-10)
            np.testing.assert_allclose(cut.paint, np.maximum(base.paint, weight), atol=1e-10)

    p = synthetic()
    before = coords(p.body.data.vertices)
    for args in (
        dict(style="missing"),
        dict(style="braid", loop=True),
        dict(style="long", loop=True, first=1, last=1),
        dict(style="long", loop="yes", first=1, last=6),
        dict(style="coils", seed=True),
        dict(style="short", first=2),
        dict(style="buzz", first=-3000000, last=-3000000),
        dict(style="none", first=15, last=12),
        dict(style="beard", facial="moustache"),
        dict(style="short", colour=(1, 1, -1)),
    ):
        with np.testing.assert_raises(ValueError):
            fit(p, **args)
    np.testing.assert_array_equal(coords(p.body.data.vertices), before)
    for style in STYLES:
        p = synthetic()
        scene = bpy.context.scene
        scene.frame_set(9, subframe=0.375)
        for i, yaw in enumerate([0.0, 0.04, 0.16, 0.28, 0.36, 0.33], 1):
            p.head.rotation_euler.z = yaw
            p.head.keyframe_insert("rotation_euler", frame=i)
        result = fit(
            p,
            style,
            first=1,
            last=6,
            fine=style in ("brows", "short"),
            soften=style == "curly",
            facial="beard" if style == "short" else None,
        )
        assert scene.frame_current == 9 and scene.frame_subframe == 0.375
        assert p.body.vertex_groups["guide"].weight(len(result.v) - 1) > 0.379
        assert p.body.data.color_attributes.get("Scalp colour") is not None
        assert result.anchors
        if style == "curly":
            assert result.softened > 0
            values = np.array([p.body.vertex_groups["neck"].weight(i) for i in range(len(result.v))])
            assert np.any(np.abs(values[~result.mask] - result.w[~result.mask]) > 0.001)
            np.testing.assert_allclose(values[result.mask], 1, atol=1e-6)
        else:
            assert result.softened == 0
        for obj, indices, weights in result.anchors:
            np.testing.assert_allclose(weights.sum(1), 1.0, atol=1e-6)
            assert all(
                p.body.vertex_groups["neck"].weight(i) > 0.99999 for i in np.unique(indices).tolist()
            )
        for obj in result.objects:
            assert obj.parent == p.head
            assert np.isfinite(coords(obj.data.vertices)).all()
            assert len(obj.data.polygons) > 0
        expected = {"buzz": "Short fibres", "short": "Side part", "curly": "Ringlets", "coils": "Coils"}
        names = {obj.name.split("_", 1)[-1] for obj in result.objects}
        if style in expected:
            assert expected[style] in names
            if style != "buzz":
                assert "Hairline" in names and expected[style] + " strands" in names
        if style == "short":
            assert "Moustache" in names
        if style in ("long", "ponytail", "braid"):
            assert len(result.swing) == 6 and max(map(abs, result.swing)) > 0.0
            assert len(result.loose) >= 2
            assert not result.draped
            for obj in result.loose:
                keys = obj.data.shape_keys.key_blocks
                assert "Follow through" in keys
                for frame, offset in enumerate(result.swing, 1):
                    scene.frame_set(frame)
                    actual = keys["Follow through"].value * 0.28 * result.width * result.frame.scale
                    np.testing.assert_allclose(actual, offset, atol=1e-6)
                    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
                    assert np.isfinite(coords(ev.data.vertices)).all()
            if style == "braid":
                assert any("Copper tie" in obj.name for obj in result.loose)
        else:
            assert not result.swing and not result.loose
        if style in ("bob", "fringe", "covered"):
            assert result.draped
        if style == "fringe":
            assert "Fringe" in names
        with np.testing.assert_raises(ValueError):
            fit(p, "short")
        print("OK", style, flush=True)

    # Give the hair a complete cycle, excluding the repeated first pose.
    # Include the neighbours on the body so the shutter can cross the cut.
    for style in ("ponytail", "braid", "long"):
        p = synthetic()
        scene = bpy.context.scene
        for f in range(0, 14):
            p.head.rotation_euler.z = 0.27 * np.sin((f - 1) * np.pi / 6)
            p.head.keyframe_insert("rotation_euler", frame=f)
        scene.frame_set(9, subframe=0.25)
        result = fit(p, style, first=1, last=12, loop=True)
        assert scene.frame_current == 9 and scene.frame_subframe == 0.25
        assert len(result.swing) == 12 and abs(result.swing[0]) > 1e-7
        for obj in result.loose:
            keys = obj.data.shape_keys.key_blocks
            values = []
            for t in (0, 0.5, 1, 12, 12.5, 13):
                scene.frame_set(int(t), subframe=t - int(t))
                values.append([k.value for k in keys if k.name != "Basis"])
            np.testing.assert_allclose(values[:3], values[3:], atol=1e-6)
            np.testing.assert_allclose(
                values[1], 0.5 * (np.array(values[0]) + np.array(values[2])), atol=1e-6
            )
            np.testing.assert_allclose(
                values[2][0] * 0.28 * result.width * result.frame.scale, result.swing[0], atol=1e-6
            )

    p = synthetic()
    scene = bpy.context.scene
    scene.frame_set(3, subframe=0.5)
    fit(p, "curly", colour=(0.2, 0.35, 0.1))
    assert scene.frame_current == 3 and scene.frame_subframe == 0.5
    p = synthetic()
    result = fit(p, "long", first=3, last=3, fine=True)
    assert result.loose and not result.swing
    assert all(obj.data.shape_keys is None for obj in result.loose)


class HairStyles(unittest.TestCase):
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
        self.assertIn("OK moustache", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
