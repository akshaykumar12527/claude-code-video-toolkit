"""A synthetic head with a painted crown, a raised collar and a hanging tail."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from hair_fit import Head, reshape


def head(scale=0.1, angle=0.0):
    axes = np.array([[np.cos(angle), np.sin(angle), 0], [-np.sin(angle), np.cos(angle), 0], [0, 0, 1.0]])
    origin = np.array([0.03, -0.05, 1.58])

    def at(v):
        return np.array(v) @ axes * scale + origin

    return Head(
        dict(
            eyes=at([[-0.5, 0, 0], [0.5, 0, 0]]),
            brows=at([[-0.5, 0, 0.4], [0.5, 0, 0.4]]),
            mouth=at([0, -0.2, -0.81]),
            brow_size=np.array([0.64, 0.21]) * scale,
            mouth_width=0.71 * scale,
            half_width=1.02 * scale,
            chin=at([0, 0, -1.34])[2],
        )
    )


def model(width=1.0, tail=True, pale=False):
    m, n = 96, 54
    a, b = np.meshgrid(np.arange(m) * 2 * np.pi / m, np.linspace(-np.pi / 2, np.pi / 2, n + 2)[1:-1])
    points = np.column_stack(
        [
            (width * np.cos(b) * np.sin(a)).ravel(),
            (1.16 - 1.28 * np.cos(b) * np.cos(a)).ravel(),
            (0.14 + 1.50 * np.sin(b)).ravel(),
        ]
    )
    p = np.vstack([points, [0, 1.16, -1.36], [0, 1.16, 1.64]])
    i = np.arange(m * n).reshape(n, m)
    j = np.roll(i, -1, 1)
    tiles = np.stack((i[:-1], j[:-1], i[1:], i[1:], j[:-1], j[1:]), -1).reshape(-1, 3)
    tri = np.vstack(
        [
            tiles,
            np.column_stack([j[0], i[0], np.full(m, n * m)]),
            np.column_stack([i[-1], j[-1], np.full(m, n * m + 1)]),
        ]
    )
    x, y, z = p.T
    hair = z > 0.91 - 0.48 * y
    ear = (y > 0.93) & (y < 1.6) & (z < 0.24) & (z > -0.5) & ~hair
    x[ear] *= 1.19
    c = np.empty_like(p)
    c[:] = [0.68, 0.37, 0.22]
    c[hair] = [0.89, 0.84, 0.83] if pale else [0.12, 0.095, 0.075]
    c[(y > 2.10) & ~hair] = [0.09, 0.47, 0.73]
    w = np.ones(len(p))
    w[z < -0.93] = 0.45
    if tail:
        lift = np.exp(-((x / 0.33) ** 2 + ((z - 0.32) / 0.25) ** 2)) * (y > 2.04) * hair
        y += 1.17 * lift
        z -= 2.38 * lift
        w[lift > 0.60] = 0.26
    return p, c, w, tri


class ScalpTests(unittest.TestCase):
    def test_round_trip_and_size(self):
        p, c, w, tri = model()
        for scale, angle in ((0.058, -0.26), (0.12, 0.18)):
            frame = head(scale, angle)
            rest = frame.rest(p)
            np.testing.assert_allclose(frame.local(rest), p, atol=1e-12)
            self.assertAlmostEqual(frame.width, 1.02)
            self.assertAlmostEqual(frame.chin, -1.34)

    def test_tail_and_nape(self):
        for width, pale in ((0.92, False), (1.0, True), (1.17, False)):
            with self.subTest(width=width):
                p, c, w, tri = model(width, pale=pale)
                inputs = [a.copy() for a in (p, c, w, tri)]
                fit = reshape(head(), p, c, w, tri)
                for a, b in zip(inputs, (p, c, w, tri)):
                    np.testing.assert_array_equal(a, b)
                self.assertEqual(p.shape, fit.vertices.shape)
                self.assertTrue(np.all(fit.patch[p[:, 1] > 3]))
                self.assertLess(fit.vertices[:, 1].max(), 2.85)
                self.assertTrue(np.all(fit.opacity[fit.patch] == 1))
                self.assertTrue(np.isfinite(fit.vertices).all())
                a, b, corners = fit.vertices[tri[fit.patch[tri].all(1)]].transpose(1, 0, 2)
                outward = np.sum(
                    np.cross(b - a, corners - a) * ((a + b + corners) / 3 - fit.skull.centre), 1
                )
                self.assertGreater(outward.min(), 0)
                np.testing.assert_allclose(fit.tint[fit.vertices[:, 2].argmax()], fit.skin)
                fixed = p[:, 2] < -0.88
                np.testing.assert_array_equal(
                    fit.vertices[fixed & (p[:, 1] < 1.4)], p[fixed & (p[:, 1] < 1.4)]
                )

    def test_lid_guard_has_a_depth_limit(self):
        p, c, w, tri = model(tail=False)
        c[(p[:, 1] > 2.0) & (p[:, 2] < -0.015)] = [0.09, 0.47, 0.73]
        fit = reshape(head(), p, c, w, tri)
        x, y, z = p.T
        eyes = (np.abs(np.abs(x) - 0.5) < 0.1) & (np.abs(z) < 0.14)
        rear = eyes & (y > 1.0) & ~fit.patch
        self.assertTrue(rear.any())
        self.assertGreater(fit.opacity[rear].min(), 0.9)
        self.assertEqual(fit.opacity[eyes & (y < 0.5)].max(), 0)
        self.assertTrue(np.any(fit.tint[rear, 2] > 0.5))

    def test_refuse_ambiguous_or_damaged_input(self):
        p, c, w, t = model()
        for bad in (
            (p, np.full_like(c, 0.42), w, t),
            (p, c, w, t[:-1]),
            (p, c, w, t.astype(float)),
            (p, c, w, t - 1),
            (p, c, w * 3, t),
            (p, c, w[:1], t),
            (p, c, np.zeros_like(w), t),
            (np.vstack([p, p[0]]), np.vstack([c, c[0]]), np.append(w, 0), t),
        ):
            with self.assertRaises(ValueError):
                reshape(head(), *bad)


if __name__ == "__main__":
    unittest.main()
