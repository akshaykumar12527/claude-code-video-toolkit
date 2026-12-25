"""templates/howto/scripts/stills.py names every segment of the timeline once, so each still is taken from its own
segment's start."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('stills', ROOT / 'templates/howto/scripts/stills.py')
stills = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stills)


class StillsNamingTests(unittest.TestCase):
    def test_the_closing_ident_is_its_own_segment(self):
        segments = [
            {'kind': 'ident', 'start': 0, 'frames': 84},
            {'kind': 'open', 'start': 84, 'frames': 75},
            {'kind': 'card', 'start': 159, 'frames': 70, 'chapter': 0},
            {'kind': 'scene', 'start': 229, 'frames': 1007, 'id': 'wrong', 'chapter': 0},
            {'kind': 'close', 'start': 1236, 'frames': 155},
            {'kind': 'ident', 'start': 1391, 'frames': 132},
        ]
        named = stills.named(segments)
        self.assertEqual(list(named), ['ident', 'open', 'card1', 'wrong', 'close', 'ident-close'])
        self.assertEqual(named['ident-close']['start'], 1391)   # before: the close's offset from the open's start
        self.assertEqual(named['ident']['start'], 0)


if __name__ == '__main__':
    unittest.main()
