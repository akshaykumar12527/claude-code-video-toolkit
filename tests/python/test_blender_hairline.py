"""Check the same growing edge and hair guides on three synthetic heads inside Blender."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
from hairline import angles, compass, crop, wisps, Hairline
from hair_fit import reshape


def exercise():
    sys.path.insert(0, str(ROOT / "tests/python"))
    from test_blender_hair_fit import head, model

    for width, pale, scale, turn in (
        (0.92, False, 0.058, -0.26),
        (1.0, True, 0.096, 0.18),
        (1.17, False, 0.12, 0.0),
    ):
        frame = head(scale=scale, angle=turn)
        p, c, w, tri = model(width, pale=pale)
        fit = reshape(frame, p, c, w, tri)
        before = [v.copy() for v in (fit.vertices, fit.patch, fit.tint, fit.opacity)]
        rim = Hairline(frame, fit, tri)
        a = np.linspace(-np.pi, np.pi, 401)
        b = rim.line(a)
        np.testing.assert_allclose(rim.line(a + 2 * np.pi), b, atol=1.0e-10)
        roots = rim.points(a, b)
        assert np.isfinite(roots).all() and roots.shape == (len(a), 3)
        np.testing.assert_allclose(roots[0], roots[-1], atol=1.0e-9)
        np.testing.assert_allclose(
            np.linalg.norm(rim.points(a, b, 0.001) - roots, axis=1), 0.001, atol=1.0e-9
        )
        assert b[200] > b[0] + 0.30
        assert np.linalg.norm(rim.points(0.0, np.pi / 2) - rim.points(1.0, np.pi / 2)) < 0.00001
        # The boundary above the ears must stay above any raised collar.
        floor = np.max(
            np.where(rim.own < 0.5, np.linspace(rim.low, np.pi / 2, rim.m)[None, :], rim.low), axis=1
        )
        assert np.min(rim.line(rim.az) - floor) > 0.01
        tinted = rim.tint()
        assert np.all(tinted.tint >= 0.0) and np.all(tinted.tint <= 1.0)
        np.testing.assert_array_equal(tinted.tint[~fit.patch], fit.tint[~fit.patch])
        assert np.linalg.norm(tinted.tint - fit.tint) > 0.1
        np.testing.assert_array_equal(rim.tint(amount=0.0).tint, fit.tint)
        for arg in ("draped", "temples"):
            other = rim.tint(**{arg: True})
            assert np.linalg.norm(other.tint - fit.tint) <= np.linalg.norm(tinted.tint - fit.tint) + 1.0e-7
        first = crop(rim)
        second = crop(Hairline(frame, fit, tri))
        for a1, b1 in zip(first, second):
            np.testing.assert_array_equal(a1, b1)
        assert first.points.shape == (11600, 4, 3)
        # Repeat the same root sample. The nape fades over a wider angle.
        az, _, edge = Hairline(frame, fit, tri).roots(11600)
        radius = first.radii[:, 0] / rim.metres
        outside = edge < 0
        centre = edge > 0.28
        assert outside.any() and centre.any()
        assert radius[outside].max() < 0.0038 <= radius[centre].min()
        band = (edge > 0.105) & (edge < 0.14)
        forehead = band & (np.abs(az) < 0.49)
        nape = band & (np.abs(az) > 1.21)
        assert forehead.any() and nape.any()
        assert radius[forehead].min() >= 0.0038
        assert radius[nape].mean() < radius[forehead].mean() * 0.8
        for guides in (first, wisps(rim), wisps(rim, temples=True, fine=True)):
            assert guides.points.shape == guides.colours.shape
            assert guides.points.shape[:-1] == guides.radii.shape
            assert (guides.radii > 0).all() and (guides.radii[:, -1] < guides.radii[:, 0]).all()
            assert (
                np.isfinite(guides.points).all() and ((0 <= guides.colours) & (guides.colours <= 1)).all()
            )
        a2, b2, delta = rim.roots(420)
        np.testing.assert_allclose(b2 - rim.line(a2), delta, atol=1.0e-10)
        assert (delta > -0.018).all()
        for old, new in zip(before, (fit.vertices, fit.patch, fit.tint, fit.opacity)):
            np.testing.assert_array_equal(old, new)
        print("CHECKED", width, pale, scale, flush=True)
    for bad in (dict(colour=(0.0, 1.0, np.nan)), dict(seed=-1), dict(colour=(0.0,))):
        with np.testing.assert_raises(ValueError):
            Hairline(frame, fit, tri, **bad)
    with np.testing.assert_raises(ValueError):
        Hairline(frame, fit, tri + len(p))
    with np.testing.assert_raises(ValueError):
        Hairline(frame, fit, tri[:, :2])
    with np.testing.assert_raises(ValueError):
        Hairline(frame, fit._replace(patch=np.zeros_like(fit.patch)), tri)
    with np.testing.assert_raises(ValueError):
        rim.points(np.nan, 0)
    with np.testing.assert_raises(ValueError):
        rim.points(0, 2.0)
    with np.testing.assert_raises(ValueError):
        rim.roots(-3)
    with np.testing.assert_raises(ValueError):
        rim.edge_roots(0.5)
    with np.testing.assert_raises(ValueError):
        rim.tint(shade=1.1)


class GrowingEdge(unittest.TestCase):
    def test_round_trip(self):
        a, b = np.meshgrid(np.linspace(-3.1, 3.1, 111), np.linspace(-0.6, 1.35, 53))
        actual = angles(compass(a, b))
        np.testing.assert_allclose(actual[0], a, atol=1.0e-10)
        np.testing.assert_allclose(actual[1], b, atol=1.0e-10)

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_three_scalps(self):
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
        self.assertEqual(result.stdout.count("CHECKED"), 3)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
