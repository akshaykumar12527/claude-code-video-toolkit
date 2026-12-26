"""A corner logo on a cut-down: --logo, --logo-corner, --logo-window."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import cutdown
from cutdown import logo_windows, parse_window


def pixel(video: Path, seconds: float, x: int, y: int) -> tuple[int, int, int]:
    """The colour at one point of the frame at a time."""
    out = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{seconds}', '-i', str(video), '-frames:v', '1',
                          '-vf', f'crop=2:2:{x}:{y},scale=1:1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'],
                         check=True, capture_output=True).stdout
    return out[0], out[1], out[2]


def is_magenta(colour: tuple[int, int, int]) -> bool:
    return colour[0] > 100 and colour[2] > 100 and colour[1] < 80


class ParseTests(unittest.TestCase):
    def test_a_window_reads_the_same_times_as_a_segment(self):
        self.assertEqual(parse_window('0-30'), (0.0, 30.0))
        self.assertEqual(parse_window('1:05-1:50'), (65.0, 110.0))

    def test_an_empty_end_runs_to_the_end_of_the_cut_down(self):
        self.assertEqual(parse_window('12-'), (12.0, None))

    def test_a_window_that_ends_before_it_starts_is_refused(self):
        for value in ('5-2', '30', '4-4'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_window(value)

    def test_no_window_means_the_whole_cut_down(self):
        self.assertEqual(logo_windows([], 42.0), [(0.0, 42.0)])

    def test_windows_are_ordered_and_clipped_to_the_length(self):
        self.assertEqual(logo_windows([(8.0, None), (1.0, 4.0)], 10.0), [(1.0, 4.0), (8.0, 10.0)])

    def test_windows_that_overlap_or_touch_become_one(self):
        self.assertEqual(logo_windows([(8.0, None), (1.0, 50.0)], 10.0), [(1.0, 10.0)])
        self.assertEqual(logo_windows([(8.0, None), (1.0, 10.0)], 20.0), [(1.0, 20.0)])
        self.assertEqual(logo_windows([(2.0, 3.0), (1.0, 9.0), (9.0, 12.0), (15.0, 16.0)], 20.0),
                         [(1.0, 12.0), (15.0, 16.0)])

    def test_windows_that_all_start_past_the_end_leave_nothing(self):
        self.assertEqual(logo_windows([(20.0, 30.0), (12.0, None)], 10.0), [])

    def test_a_window_past_the_end_is_dropped(self):
        self.assertEqual(logo_windows([(1.0, 4.0), (20.0, 30.0)], 10.0), [(1.0, 4.0)])


class CommandTests(unittest.TestCase):
    """The logo is the last thing laid down, and only inside its windows."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.video = Path(self.folder.name) / 'black.mp4'
        self.logo = Path(self.folder.name) / 'mark.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(self.video)], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=magenta:s=50x50:d=1',
                        '-frames:v', '1', '-pix_fmt', 'rgba', str(self.logo)], check=True, capture_output=True)

    def tearDown(self):
        self.folder.cleanup()

    def plan(self, argv) -> dict:
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(cutdown.main([*argv, '--dry-run', '--json']), 0)
        return json.loads(stream.getvalue())

    def test_the_plan_names_the_windows_in_cut_down_time(self):
        plan = self.plan(['-i', str(self.video), '-f', '1:1', '--logo', str(self.logo),
                          '--logo-window', '1-3', '--segment', '0-2', '--segment', '4-6'])
        self.assertEqual(plan['outputs'][0]['logo']['windows'], [[1.0, 3.0]])
        self.assertEqual(plan['outputs'][0]['duration'], 4.0)

    def test_the_logo_is_a_looping_input_so_the_fades_have_a_timeline(self):
        command = self.plan(['-i', str(self.video), '-f', '1:1', '--logo', str(self.logo),
                             '--logo-window', '1-3'])['outputs'][0]['command']
        self.assertIn('-loop', command)
        graph = command[command.index('-filter_complex') + 1]
        self.assertIn("enable='between(t,1.000,3.000)'", graph)
        self.assertIn('fade=t=in:st=1.000', graph)
        self.assertIn('fade=t=out:st=2.500', graph)

    def test_a_logo_that_runs_to_the_end_does_not_fade_out(self):
        command = self.plan(['-i', str(self.video), '-f', '1:1', '--logo', str(self.logo)])['outputs'][0]['command']
        graph = command[command.index('-filter_complex') + 1]
        self.assertIn('fade=t=in:st=0.000', graph)
        self.assertNotIn('fade=t=out', graph)

    def test_overlapping_windows_lay_the_logo_down_once(self):
        plan = self.plan(['-i', str(self.video), '-f', '1:1', '--logo', str(self.logo),
                          '--logo-window', '1-4', '--logo-window', '3-'])
        self.assertEqual(plan['outputs'][0]['logo']['windows'], [[1.0, 6.0]])
        command = plan['outputs'][0]['command']
        graph = command[command.index('-filter_complex') + 1]
        self.assertEqual(graph.count("enable='between(t,"), 1)
        self.assertIn("enable='between(t,1.000,6.000)'", graph)
        self.assertEqual(graph.count('fade=t=in'), 1)
        self.assertEqual(plan['warnings'], [])

    def test_a_logo_that_is_never_shown_is_warned_about(self):
        plan = self.plan(['-i', str(self.video), '-f', '1:1', '--logo', str(self.logo),
                          '--logo-window', '20-30'])
        self.assertEqual(plan['outputs'][0]['logo']['windows'], [])
        self.assertEqual(len(plan['warnings']), 1)
        self.assertIn('never shown', plan['warnings'][0])
        self.assertIn('6.0s', plan['warnings'][0])

    def test_a_window_without_a_logo_and_a_logo_that_is_not_there_are_refused(self):
        with self.assertRaises(SystemExit):
            cutdown.parse_args(['-i', str(self.video), '--logo-window', '0-5'])
        with self.assertRaises(SystemExit):
            cutdown.parse_args(['-i', str(self.video), '--logo', str(self.logo), '--logo-height', '4'])
        self.assertEqual(cutdown.main(['-i', str(self.video), '--logo', 'nowhere.png', '--dry-run']), 1)


class RenderTests(unittest.TestCase):
    """What actually lands in the frame."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name)
        cls.video, cls.logo = root / 'black.mp4', root / 'mark.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(cls.video)], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=magenta:s=50x50:d=1',
                        '-frames:v', '1', '-pix_fmt', 'rgba', str(cls.logo)], check=True, capture_output=True)
        cls.out = root / 'marked.mp4'
        assert cutdown.main(['-i', str(cls.video), '-f', '1:1', '-o', str(cls.out), '--preset', 'ultrafast',
                             '--logo', str(cls.logo), '--logo-window', '2-5',
                             '--logo-height', '100', '--logo-inset', '50', '--logo-fade', '0.2']) == 0

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_the_logo_is_in_the_corner_it_was_given(self):
        # top right of a 1080x1080 frame: 50px in from both edges, 100px tall
        self.assertTrue(is_magenta(pixel(self.out, 3.0, 960, 80)))
        self.assertFalse(is_magenta(pixel(self.out, 3.0, 100, 500)))

    def test_the_logo_is_absent_outside_its_window(self):
        self.assertFalse(is_magenta(pixel(self.out, 0.5, 960, 80)))
        self.assertTrue(is_magenta(pixel(self.out, 4.0, 960, 80)))

    def test_another_corner_moves_it(self):
        out = Path(self.folder.name) / 'bottom-left.mp4'
        self.assertEqual(cutdown.main(['-i', str(self.video), '-f', '1:1', '-o', str(out), '--preset', 'ultrafast',
                                       '--logo', str(self.logo), '--logo-corner', 'bottom-left',
                                       '--logo-height', '100', '--logo-inset', '50']), 0)
        self.assertTrue(is_magenta(pixel(out, 3.0, 80, 960)))
        self.assertFalse(is_magenta(pixel(out, 3.0, 960, 80)))

    def test_the_logo_does_not_cut_the_sound_short(self):
        streams = json.loads(subprocess.run(
            ['ffprobe', '-v', 'error', '-show_streams', '-print_format', 'json', str(self.out)],
            check=True, capture_output=True, encoding='utf-8').stdout)['streams']
        lengths = {s['codec_type']: float(s['duration']) for s in streams}
        self.assertAlmostEqual(lengths['video'], 6.0, delta=0.1)
        self.assertGreaterEqual(lengths['audio'], lengths['video'] - 0.05)


if __name__ == '__main__':
    unittest.main()
