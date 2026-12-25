import unittest

from lib.blender.cadence import pose_starts


class CadenceTest(unittest.TestCase):
    def test_motion_and_reversal(self):
        rows = [(0, 0), (1, 0), (2, 0), (2, 3), (2, 1), (0, 1)]
        self.assertEqual(pose_starts(iter(rows), (1, 2)), [0, 2, 3, 5])

    def test_new_source_at_cut(self):
        samples = [(i,) for i in range(10)]
        self.assertEqual(pose_starts(samples, (3,), [6, 2, 2]), [0, 2, 6])
        self.assertEqual(pose_starts([(0,)] * 5, (1,), [3, 4]), [0, 3, 4])

    def test_channel_bounds(self):
        samples = [(i % 23, i * .125, (i // 5) % 4) for i in range(120)]
        limits = (3, .375, 1)
        starts = pose_starts(samples, limits, (21, 100))
        self.assertTrue({0, 21, 100}.issubset(starts))
        for a, b in zip(starts, starts[1:] + [len(samples)]):
            for row in samples[a:b]:
                for x, y, limit in zip(samples[a], row, limits):
                    self.assertLessEqual(abs(x - y), limit)

    def test_mutable_sample_buffer(self):
        def samples():
            row = [0]
            for i in range(5):
                row[0] = i
                yield row

        self.assertEqual(pose_starts(samples(), (1,)), [0, 2, 4])

    def test_bad_input(self):
        for limits in ([], [0], [-1], [float("inf")], [float("nan")]):
            self.assertRaises(ValueError, pose_starts, [(0,)], limits)
        for anchor in (True, 1.5, -1, 2):
            self.assertRaises(ValueError, pose_starts, [(0,), (1,)], (1,), [anchor])
        for rows in ([], [(1, 2)], [(0,), ()], [(float("nan"),)], [(float("inf"),)]):
            self.assertRaises(ValueError, pose_starts, rows, (1,))
