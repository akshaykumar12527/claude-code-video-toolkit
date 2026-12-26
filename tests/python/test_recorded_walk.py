"""Joining recorded strides into a long walk: no jumps, no bend, no sliding feet."""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib" / "blender"))
import recorded_walk as rw  # noqa: E402

BVH = """HIERARCHY
ROOT Hips
{
 OFFSET 0 0 0
 CHANNELS 6 Xposition Yposition Zposition Yrotation Xrotation Zrotation
 JOINT Knee
 {
  OFFSET 0 -40 0
  CHANNELS 3 Yrotation Xrotation Zrotation
  End Site
  {
   OFFSET 0 0 10
  }
 }
}
MOTION
Frames: 2
Frame Time: 0.02
0 100 0 0 0 0 0 0 0
0 100 50 90 0 0 0 0 0
"""


def walk(seconds=12, fps=60, radius=2.0, pace=1.0):
    """A pelvis going round a circle, and an ankle swinging once a second ahead and behind it."""
    t = np.arange(round(seconds * fps)) / fps
    a = pace * t / radius
    hip = np.stack([radius * np.cos(a), radius * np.sin(a), 0.9 + 0.02 * np.sin(4 * np.pi * t)], 1)
    go = np.stack([-np.sin(a), np.cos(a), 0 * a], 1)
    ankle = hip + go * (0.3 * np.cos(2 * np.pi * t))[:, None] - [0, 0, 0.8]
    turns = rw._axis("Z", np.degrees(a) + 180)[:, None]   # facing the way they go
    return np.stack([hip, ankle], 1), np.repeat(turns, 2, 1)


class RecordedWalkTests(unittest.TestCase):
    def test_a_file_is_read_into_the_toolkits_own_axes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.bvh"
            path.write_text(BVH)
            names, places, turns, fps = rw.read_bvh(path)
        self.assertEqual(names, ["Hips", "Knee", "KneeEnd"])
        self.assertAlmostEqual(fps, 50)
        np.testing.assert_allclose(places[0], [[0, 0, 1], [0, 0, 0.6], [0, -0.1, 0.6]], atol=1e-9)
        np.testing.assert_allclose(places[1], [[0, -0.5, 1], [0, -0.5, 0.6], [0.1, -0.5, 0.6]], atol=1e-9)
        np.testing.assert_allclose(turns[0], np.tile(np.eye(3), (3, 1, 1)), atol=1e-9)
        np.testing.assert_allclose(turns[1, 0] @ [0, -1, 0], [1, 0, 0], atol=1e-9)    # turned left, from -Y to +X

    def test_strides_round_a_circle_come_out_as_one_straight_walk(self):
        places, turns = walk()
        parts = rw.strides(places, turns, 0, 1, 60, 6)
        path, turn = rw.join(parts)
        self.assertLess(np.abs(path[:, 0]).max(), 0.06)
        self.assertLess(path[-1, 1], -5.5)
        self.assertLess(np.linalg.norm(np.diff(path, axis=0), axis=1).max(), 0.03)
        ahead = -turn[:, 0, :, 1]
        self.assertLess(ahead[:, 1].max(), -0.98)
        with self.assertRaises(ValueError):
            rw.strides(places, turns, 0, 1, 60, 60)

    def test_level_frames_at_the_top_of_a_reach_are_one_stride(self):
        n = 32 * 12
        hip = np.c_[np.zeros(n), -np.arange(n) / 32, np.ones(n)]      # sums that come out exact, so ties are ties
        swing = np.round(0.25 * np.cos(2 * np.pi * np.arange(n) / 32) * 16) / 16
        places = np.stack([hip, hip + np.c_[np.zeros(n), -swing, -np.full(n, 0.75)]], 1)
        parts = rw.strides(places, np.tile(np.eye(3), (n, 2, 1, 1)), 0, 1, 32, 6, speed=(0.8, 1.2))
        self.assertEqual([len(path) for path, _turn in parts], [33] * 6)
        places[:, 1] = places[:, 0] + [0, -0.25, -0.75]               # an ankle carried along, never stepping
        with self.assertRaises(ValueError):
            rw.strides(places, np.tile(np.eye(3), (n, 2, 1, 1)), 0, 1, 32, 1)
        places = np.stack([hip, hip + np.c_[np.zeros(n), -swing, -np.full(n, 0.75)]], 1)
        places[1::32, 1, 1] += 0.125                                  # one bad frame beside the top of each reach
        places[2::32, 1, 1] = places[2::32, 0, 1] - 0.25
        parts = rw.strides(places, np.tile(np.eye(3), (n, 2, 1, 1)), 0, 1, 32, 6)
        self.assertGreater(min(len(path) for path, _turn in parts), 30)
        places = np.repeat(np.c_[np.zeros(900), -np.arange(900) / 60, np.full(900, 0.9)][:, None], 2, 1)
        places[:, 1] += [0, -0.25, -0.75]                             # the same where sums are not exact
        with self.assertRaises(ValueError):
            rw.strides(places, np.tile(np.eye(3), (900, 2, 1, 1)), 0, 1, 60, 1)

    def test_a_join_between_unlike_parts_does_not_jump(self):
        n = 60
        flat = np.c_[np.zeros(n), -np.arange(n) * 0.01, np.full(n, 0.9)]
        other = flat + [0.05, 0, 0.03]
        a, b = np.tile(np.eye(3), (n, 1, 1, 1)), rw._axis("X", np.full(n, 25.0))[:, None]
        path, turn = rw.join([(flat, a), (other, b)])
        self.assertLess(np.linalg.norm(np.diff(path, axis=0), axis=1).max(), 0.015)
        bend = np.degrees(np.arccos(np.clip((np.einsum("nij,nij->n", turn[1:, 0], turn[:-1, 0]) - 1) / 2, -1, 1)))
        self.assertLess(bend.max(), 2.0)
        np.testing.assert_allclose(turn[-1, 0], b[-1, 0], atol=1e-6)

    def test_short_legs_take_shorter_and_quicker_steps(self):
        path = np.c_[np.zeros(121), -np.arange(121) / 60, np.full(121, 0.9)]
        turns = np.tile(np.eye(3), (121, 1, 1, 1))
        out, _ = rw.fit(path, turns, 60, 30, 0.64)
        self.assertAlmostEqual(-out[1, 1] * 30, 0.8, places=6)     # speed goes by the square root of the leg
        self.assertAlmostEqual(out[0, 2], 0.576)
        turning = rw._axis("X", np.linspace(0, 60, 121))[:, None]
        same, turn = rw.fit(path, turning, 60, 60, 1)                # nothing asked for, nothing changed
        np.testing.assert_allclose(same, path, atol=1e-9)
        np.testing.assert_allclose(turn, turning, atol=1e-6)
        half, turn = rw.fit(path, turning, 60, 30, 1)
        np.testing.assert_allclose(turn, turning[::2], atol=1e-6)
        np.testing.assert_allclose(half[-1], path[-1], atol=1e-9)    # to the last pose
        odd, turn = rw.fit(path[:120], turning[:120], 60, 30, 1)     # which falls between two frames here
        self.assertEqual(len(odd), 61)
        np.testing.assert_allclose(odd[-1], path[119], atol=1e-9)
        np.testing.assert_allclose(turn[-1], turning[119], atol=1e-6)
        with self.assertRaises(ValueError):
            rw.fit(path, turns, 60, 30, 0)

    def test_a_planted_foot_is_held_and_a_lifted_one_clears_the_floor(self):
        sole = np.array([[x, y, -0.09] for x in (-0.03, 0.03) for y in np.linspace(-0.2, 0.06, 9)])
        drift = np.r_[np.arange(20) * 0.004, 0.08 + np.arange(1, 13) * 0.05, 0.68 + np.arange(1, 21) * 0.004]
        ankle = np.c_[np.zeros(52), -drift, np.full(52, 0.085)]    # sliding while down, and never lifted
        out, down = rw.plant(ankle, np.tile(np.eye(3), (52, 1, 1)), sole, 30)
        self.assertTrue(down[:18].all() and down[-18:].all() and not down[24:28].any())
        self.assertLess(np.abs(np.diff(out[:18, 1])).max(), 1e-9)
        np.testing.assert_allclose(out[down, 2], 0.09)
        self.assertGreater(out[25, 2], 0.11)
        first = np.r_[np.arange(12) * 0.05, 0.6 + np.zeros(20), 0.6 + np.arange(1, 13) * 0.05]   # in the air at both ends
        out, down = rw.plant(np.c_[np.zeros(44), -first, np.full(44, 0.085)], np.tile(np.eye(3), (44, 1, 1)), sole, 30)
        self.assertFalse(down[:10].any() or down[-10:].any())
        self.assertGreater(min(out[:8, 2].min(), out[-8:, 2].min()), 0.11)
        with self.assertRaises(ValueError):
            rw.plant(ankle + [0, 0, 1], np.tile(np.eye(3), (52, 1, 1)), sole, 30)


if __name__ == "__main__":
    unittest.main()
