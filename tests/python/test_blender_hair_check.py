"""Measure attachment and surface crossings on a synthetic painted mesh in Blender."""

import json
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
    from hair_base import coords
    from hair_check import measure
    from hairstyles import fit
    from test_blender_hair_beard import synthetic

    person = synthetic()
    scene = bpy.context.scene
    scene.frame_set(9, subframe=0.375)
    g = fit(person, "braid", facial="beard", colour=(0.1, 0.6, 0.1))
    assert not np.array_equal(g.source_hair, g.hair)
    for frames in ([], [True], [np.nan], [1, 2000000], ["1"]):
        with np.testing.assert_raises(ValueError):
            measure(g, frames)
    good = measure(g, [-0.5, 1, 2.25])
    json.dumps(good, allow_nan=False)
    assert scene.frame_current == 9 and scene.frame_subframe == 0.375
    assert good["weights"] == {"over": 0, "under": 0}
    assert [o.name for o in g.loose] == good["body_checks"]
    assert [s["frame"] for s in good["samples"]] == [-0.5, 1, 2.25]
    for sample in good["samples"]:
        assert sample["crown_mm"] < 0.001
        assert max(sample["roots_mm"].values()) < 0.001
        assert len(sample["roots_mm"]) == len(g.anchors)
    piece = g.anchors[0][0]
    assert piece.name in good["collar_checks"]
    piece.location.x = 0.004
    shifted = measure(g, [1])["samples"][0]
    np.testing.assert_allclose(shifted["roots_mm"][piece.name], 4, atol=0.001)
    assert shifted["crown_mm"] < 0.001
    piece.location.x = 0
    person.head.location.y += 0.006
    shifted = measure(g, [1])["samples"][0]
    np.testing.assert_allclose(shifted["crown_mm"], 6, atol=0.001)
    person.head.location.y -= 0.006

    # Place a triangle through the centre of one body face, then animate
    # it out of the way. Only pieces marked as hanging test this region.
    skin = g.tri[~g.mask[g.tri].any(1)]
    points = coords(g.body.data.vertices)[skin]
    x, y = points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]
    cross = np.cross(x, y)
    area = np.linalg.norm(cross, axis=1)
    i = int(area.argmax())
    normal = 0.01 * cross[i] / area[i]
    centre = points[i].mean(0)
    probe = bpy.data.meshes.new("Test triangle")
    probe.from_pydata([centre + normal, centre - normal + x[i], centre - normal - x[i]], [], [(0, 1, 2)])
    probe.update()
    obj = bpy.data.objects.new("Crossing", probe)
    scene.collection.objects.link(obj)
    g.objects.append(obj)
    g.draped.append(obj)
    obj.keyframe_insert("location", frame=1)
    obj.location.z = 10
    obj.keyframe_insert("location", frame=2)
    a, b = measure(g, [1, 2])["samples"]
    assert a["intersections"][obj.name] >= 1
    assert obj.name not in b["intersections"]
    idx = np.flatnonzero(g.mask)
    g.body.vertex_groups["spine"].add([int(idx[0])], 0.25, "ADD")
    g.body.vertex_groups["neck"].add([int(idx[1])], 0.75, "REPLACE")
    assert measure(g, [1])["weights"] == {"over": 1, "under": 1}

    g.body.modifiers.new("Changed topology", "SUBSURF")
    with np.testing.assert_raises_regex(ValueError, "topology"):
        measure(g, [1])
    assert scene.frame_current == 9 and scene.frame_subframe == 0.375
    print("Hair checks passed")


class HairCheck(unittest.TestCase):
    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_motion_checks(self):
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
        self.assertIn("Hair checks passed", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
