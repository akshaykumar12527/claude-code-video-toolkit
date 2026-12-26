import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
from step_motion import stride, reach


class Step(unittest.TestCase):
    def test_planted(self):
        old = stride(0)[1]
        for i in range(150):
            x, feet = stride(i)
            self.assertTrue(0 <= x <= 42)
            self.assertAlmostEqual(min(z for _, z in feet.values()), 0)
            for k, (a, z) in feet.items():
                self.assertGreaterEqual(z, 0)
                if z < 1e-6 and old[k][1] < 1e-6:
                    self.assertAlmostEqual(a, old[k][0])
            old = feet
        self.assertEqual(stride(149)[1], {"L": [-10 + 42, 0], "R": [10 + 42, 0]})

    def test_delay(self):
        for d in (0, 12):
            self.assertEqual(
                [i for i in range(150) if reach(i, d) == 1],
                list(range(92 + d, 112 + d)),
            )

    def test_import_and_contact_errors(self):
        from check_step import check

        sensor = dict(position=[0, 105, 49], scale=[0.2, 0.1, 0.2])
        source, imported = [], []
        for i in range(300):
            x, feet = stride(i % 150)
            frame = dict(Anchor=[0, x, 0], Pad=[0, 100, 49], Wrist=[0, 93, 49])
            for side, (a, z) in feet.items():
                frame["Foot" + side] = [0, a, z]
            imported.append(frame)
            source.append({key: [a, b, c] for key, (b, a, c) in frame.items()})
            source[-1]["Furthest"] = source[-1]["Pad"]
        source.append(source[-1])
        self.assertEqual(check(source, imported, sensor)["contact_samples"], 40)
        for key in ("Anchor", "FootR", "Pad"):
            imported[100][key][1] += 0.14
            with self.assertRaises(ValueError):
                check(source, imported, sensor)
            imported[100][key][1] -= 0.14
        imported[100]["Pad"][1] = float("nan")
        with self.assertRaises(ValueError):
            check(source, imported, sensor)
