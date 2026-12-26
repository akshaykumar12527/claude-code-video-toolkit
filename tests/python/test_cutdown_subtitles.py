"""Subtitles burned into a cut-down: --subtitles, on the source's timeline, as plates."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import cutdown
from cutdown_subtitles import Cue, layout, load_font, map_cues, missing, pages, read_cues, wrap, write_plates

SRT = """1
00:00:01,000 --> 00:00:02,500
First cue,
on two lines.

2
00:00:04,000 --> 00:00:05,500
<i>Second</i> cue &amp; more.
"""


def pixel(video: Path, seconds: float, x: int, y: int) -> tuple[int, int, int]:
    """The colour at one point of the frame at a time."""
    out = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{seconds}', '-i', str(video), '-frames:v', '1',
                          '-vf', f'crop=2:2:{x}:{y},scale=1:1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'],
                         check=True, capture_output=True).stdout
    return out[0], out[1], out[2]


def is_magenta(colour: tuple[int, int, int]) -> bool:
    return colour[0] > 100 and colour[2] > 100 and colour[1] < 80


def spans(cues):
    return [(round(cue.start, 3), round(cue.end, 3), cue.text) for cue in cues]


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_an_srt_gives_its_cues_with_lines_joined_and_markup_gone(self):
        path = self.root / 'talk.srt'
        path.write_text(SRT, encoding='utf-8')
        self.assertEqual(spans(read_cues(path)), [(1.0, 2.5, 'First cue, on two lines.'),
                                                  (4.0, 5.5, 'Second cue & more.')])

    def test_a_vtt_reads_the_same_with_or_without_hours(self):
        path = self.root / 'talk.vtt'
        path.write_text('WEBVTT\n\nNOTE made by hand\n\n00:01.000 --> 00:02.500 line:80%\nFirst cue.\n\n'
                        'intro\n01:00:04.000 --> 01:00:05.500\nSecond cue.\n', encoding='utf-8')
        self.assertEqual(spans(read_cues(path)), [(1.0, 2.5, 'First cue.'), (3604.0, 3605.5, 'Second cue.')])

    def test_a_file_without_cues_is_refused(self):
        path = self.root / 'empty.srt'
        path.write_text('nothing here\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            read_cues(path)


class UntidyFileTests(unittest.TestCase):
    """Files other tools write: blank lines that are not empty, none at all, other encodings."""

    def read(self, text, encoding='utf-8'):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'subs.srt'
            path.write_bytes(text.encode(encoding))
            return spans(read_cues(path))

    def test_a_blank_line_that_holds_a_space_or_a_tab_still_ends_a_cue(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\nOne\n \n2\n00:00:03,000 --> 00:00:04,000\nTwo\n\t\n3\n00:00:05,000 --> 00:00:06,000\nThree\n"
        self.assertEqual(self.read(text), [(1.0, 2.0, 'One'), (3.0, 4.0, 'Two'), (5.0, 6.0, 'Three')])

    def test_cues_with_no_blank_line_between_them_are_still_apart(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\nOne\n2\n00:00:03,000 --> 00:00:04,000\nTwo, in 2\n"
        self.assertEqual(self.read(text), [(1.0, 2.0, 'One'), (3.0, 4.0, 'Two, in 2')])

    def test_a_number_that_is_the_whole_of_a_cue_is_kept(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\n42\n\n2\n00:00:03,000 --> 00:00:04,000\nTwo\n"
        self.assertEqual(self.read(text)[0], (1.0, 2.0, '42'))

    def test_prose_between_angle_brackets_is_not_taken_for_a_tag(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\nif a < b and c > d then <b>yes</b>\n"
        self.assertEqual(self.read(text), [(1.0, 2.0, 'if a < b and c > d then yes')])

    def test_a_time_inside_a_cue_is_markup_and_a_time_range_inside_its_text_is_text(self):
        text = "WEBVTT\n\n00:01.000 --> 00:02.000 align:start position:0%\nhello<00:00:01.200><c> world</c>\n\n00:03.000 --> 00:04.000\nsee 00:01.000 --> 00:02.000 above\n"
        self.assertEqual(self.read(text), [(1.0, 2.0, 'hello world'), (3.0, 4.0, 'see 00:01.000 --> 00:02.000 above')])

    def test_a_last_line_that_is_a_number_stays_when_cues_have_no_numbers(self):
        text = "00:00:01,000 --> 00:00:02,000\nThe year was\n1999\n00:00:03,000 --> 00:00:04,000\nTwo\n"
        self.assertEqual(self.read(text)[0], (1.0, 2.0, 'The year was 1999'))

    def test_utf16_is_read_and_another_encoding_is_refused_with_what_to_do(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\nGrüße\n"
        self.assertEqual(self.read(text, 'utf-16'), [(1.0, 2.0, 'Grüße')])
        with self.assertRaisesRegex(ValueError, 'not UTF-8: save it as UTF-8'):
            self.read(text, 'latin-1')


class LongCueTests(unittest.TestCase):
    """A sentence or a paragraph in one cue is shown in parts; it does not set every cue small."""

    LONG = ' '.join(['ordinary words of prose'] * 30)   # 120 words, about 700 characters

    def test_a_long_cue_keeps_the_size_and_is_cut_into_pages_that_hold_every_word(self):
        cues = [Cue(0, 1, 'Short one.'), Cue(1, 9, self.LONG)]
        _, size, _, laid = layout(cues, None, 48, 1080, 65)
        self.assertEqual(size, 48)
        self.assertEqual(laid['Short one.'], [['Short one.']])
        long_pages = laid[self.LONG]
        self.assertGreater(len(long_pages), 1)
        self.assertTrue(all(len(lines) <= 4 for lines in long_pages))
        self.assertEqual(' '.join(line for lines in long_pages for line in lines), self.LONG)

    def test_pages_take_as_many_words_as_wrap(self):
        got = pages('a b c d e f g h i j'.split(), len, 3)   # 'a b' is a line of 3; four lines a page
        self.assertEqual(got, [['a b', 'c d', 'e f', 'g h'], ['i j']])

    def test_the_pages_of_a_cue_share_its_time_and_the_list_keeps_the_length(self):
        with tempfile.TemporaryDirectory() as folder:
            drawn = write_plates(Path(folder), [Cue(1, 9, self.LONG)], 10.0, 1080, font_path=None, size=48,
                                 margin=65, colour=(255, 255, 255), plate=(0, 0, 0), opacity=.8)
            listing = (Path(folder) / 'subtitles.ffconcat').read_text(encoding='utf-8')
        durations = [float(line.split()[1]) for line in listing.splitlines() if line.startswith('duration')]
        self.assertEqual(drawn['size'], 48)
        self.assertGreater(drawn['paged'], 0)
        self.assertAlmostEqual(sum(durations), 10.0, places=2)
        self.assertEqual(durations[0], 1.0)
        self.assertGreater(len(durations), 3)

    def test_a_piece_of_a_paged_cue_shows_the_pages_of_its_own_share(self):
        cue = Cue(0, 8, self.LONG)
        pieces, _ = map_cues([cue], [(0, 2), (6, 8)])
        self.assertEqual([piece.part for piece in pieces], [(0.0, 0.25), (0.75, 1.0)])
        with tempfile.TemporaryDirectory() as folder:
            write_plates(Path(folder), pieces, 4.0, 1080, font_path=None, size=48, margin=65,
                         colour=(255, 255, 255), plate=(0, 0, 0), opacity=.8)
            listing = (Path(folder) / 'subtitles.ffconcat').read_text(encoding='utf-8')
        files = [line.split()[1] for line in listing.splitlines() if line.startswith('file') and 'blank' not in line]
        self.assertEqual(files, sorted(files))          # never back to the first page after the cut
        self.assertEqual(files[0], 'sub-0000.png')
        self.assertNotEqual(files[-1], 'sub-0000.png')

    def test_characters_the_font_has_no_glyph_for_are_named(self):
        font, found = load_font(None, 48)
        if not found:
            self.skipTest('no system font here')
        self.assertEqual(missing(font, [Cue(0, 1, 'Grüße, “quoted”: 50% £5')]), '')
        self.assertIn('字', missing(font, [Cue(0, 1, '字幕 test')]))


class MapTests(unittest.TestCase):
    """The file's times are the source's; the cut-down has its own."""

    cues = [Cue(1.0, 3.0, 'one'), Cue(4.0, 6.0, 'two'), Cue(20.0, 22.0, 'three'), Cue(40.0, 41.0, 'four')]

    def test_a_cue_moves_with_the_range_it_is_in(self):
        mapped, outside = map_cues(self.cues, [(20.0, 30.0), (0.0, 5.0)])
        self.assertEqual(spans(mapped), [(0.0, 2.0, 'three'), (11.0, 13.0, 'one'), (14.0, 15.0, 'two')])
        self.assertEqual(outside, 1)

    def test_a_cue_a_cut_runs_through_is_shown_for_the_part_that_is_kept(self):
        mapped, _ = map_cues(self.cues, [(2.0, 5.0)])
        self.assertEqual(spans(mapped), [(0.0, 1.0, 'one'), (2.0, 3.0, 'two')])

    def test_a_part_too_short_to_read_is_dropped(self):
        mapped, outside = map_cues(self.cues, [(2.9, 4.2)])
        self.assertEqual(mapped, [])
        self.assertEqual(outside, 4)

    def test_a_short_cue_that_is_kept_whole_stays(self):
        mapped, _ = map_cues([Cue(1.0, 1.2, 'yes')], [(0.0, 5.0)])
        self.assertEqual(spans(mapped), [(1.0, 1.2, 'yes')])


class WrapTests(unittest.TestCase):
    """Wrapped again for the frame of the cut-down, by width and not by characters."""

    def test_the_fewest_lines_that_fit_with_the_longest_as_short_as_it_can_be(self):
        words = 'aaaa bb cc dddd'.split()
        self.assertEqual(wrap(words, len, 20), ['aaaa bb cc dddd'])
        self.assertEqual(wrap(words, len, 10), ['aaaa bb', 'cc dddd'])
        self.assertEqual(wrap(words, len, 5), ['aaaa', 'bb cc', 'dddd'])

    def test_a_text_that_needs_too_many_lines_or_has_a_word_too_wide_does_not_fit(self):
        self.assertIsNone(wrap('a b c d e f'.split(), len, 1))
        self.assertIsNone(wrap(['wide', 'wordthatistoolong'], len, 8))


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.video, self.logo, self.srt = root / 'black.mp4', root / 'mark.png', root / 'black.srt'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(self.video)], check=True, capture_output=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=magenta:s=50x50:d=1',
                        '-frames:v', '1', '-pix_fmt', 'rgba', str(self.logo)], check=True, capture_output=True)
        self.srt.write_text(SRT, encoding='utf-8')

    def tearDown(self):
        self.folder.cleanup()

    def plan(self, argv) -> dict:
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(cutdown.main([*argv, '--dry-run', '--json']), 0)
        return json.loads(stream.getvalue())

    def test_the_plan_counts_the_cues_inside_the_cut(self):
        plan = self.plan(['-i', str(self.video), '--subtitles', str(self.srt), '--segment', '0-3'])
        self.assertEqual(plan['outputs'][0]['subtitles']['cues'], 1)
        self.assertEqual(plan['outputs'][0]['subtitles']['outside'], 1)
        self.assertEqual(plan['warnings'], [])

    def test_the_plates_are_one_input_and_stand_clear_of_the_bottom_of_a_vertical_post(self):
        vertical = self.plan(['-i', str(self.video), '--subtitles', str(self.srt)])['outputs'][0]
        command = vertical['command']
        self.assertEqual(command[command.index('subtitles.ffconcat') - 5:command.index('subtitles.ffconcat')],
                         ['-f', 'concat', '-safe', '0', '-i'])
        self.assertIn('[1:v]overlay=x=0:y=H-h-384:', command[command.index('-filter_complex') + 1])
        square = self.plan(['-i', str(self.video), '-f', '1:1', '--subtitles', str(self.srt),
                            '--subtitle-bottom', '40'])['outputs'][0]['command']
        self.assertIn('overlay=x=0:y=H-h-40:', square[square.index('-filter_complex') + 1])

    def test_the_logo_goes_over_the_subtitles(self):
        command = self.plan(['-i', str(self.video), '--subtitles', str(self.srt),
                             '--logo', str(self.logo)])['outputs'][0]['command']
        graph = command[command.index('-filter_complex') + 1]
        self.assertIn('[vcut][1:v]overlay', graph)
        self.assertIn('[subbed][logo0]overlay', graph)
        self.assertIn('[2:v]format=rgba', graph)

    def test_a_cut_with_no_cue_in_it_is_warned_about_and_gets_no_input(self):
        plan = self.plan(['-i', str(self.video), '--subtitles', str(self.srt), '--segment', '2.6-3.9'])
        self.assertNotIn('subtitles.ffconcat', plan['outputs'][0]['command'])
        self.assertEqual(len(plan['warnings']), 1)
        self.assertIn('no cue of the file falls inside the cut', plan['warnings'][0])

    def test_a_missing_file_and_a_font_without_subtitles_are_refused(self):
        self.assertEqual(cutdown.main(['-i', str(self.video), '--subtitles', 'nowhere.srt', '--dry-run']), 1)
        with self.assertRaises(SystemExit):
            cutdown.parse_args(['-i', str(self.video), '--subtitle-font', 'some.ttf'])
        with self.assertRaises(SystemExit):
            cutdown.parse_args(['-i', str(self.video), '--subtitles', str(self.srt), '--subtitle-size', '4'])


class BrandTests(unittest.TestCase):
    """--brand gives the plate the brand's dark ground and the text what reads on it."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.video, self.srt = root / 'black.mp4', root / 'black.srt'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(self.video)], check=True, capture_output=True)
        self.srt.write_text(SRT, encoding='utf-8')
        self.brands = root / 'brands'
        patcher = patch.object(cutdown, 'brand_colors', self.colors)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.palette = {'bgDark': '#323E66', 'textDark': '#222326'}

    def tearDown(self):
        self.folder.cleanup()

    def colors(self, brand):
        if brand != 'house':
            raise ValueError(f'brand not found: {brand}')
        return Path('brands/house/brand.json'), self.palette

    def subtitles(self, *argv) -> dict:
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(cutdown.main(['-i', str(self.video), '--subtitles', str(self.srt), *argv,
                                           '--dry-run', '--json']), 0)
        plan = json.loads(stream.getvalue())
        return {**plan['outputs'][0]['subtitles'], 'warnings': plan['warnings']}

    def test_without_a_brand_the_plate_is_near_black_and_the_text_white(self):
        plan = self.subtitles()
        self.assertEqual((plan['color'], plan['plate']), ('#FFFFFF', '#101014'))

    def test_a_brand_gives_its_dark_ground_as_the_plate_and_white_text(self):
        plan = self.subtitles('--brand', 'house')
        self.assertEqual((plan['color'], plan['plate']), ('#FFFFFF', '#323E66'))
        self.assertEqual(plan['warnings'], [])

    def test_a_brand_whose_ground_is_light_gets_its_dark_text(self):
        self.palette = {'bgDark': '#F2EDE4', 'textDark': '#222326'}
        plan = self.subtitles('--brand', 'house')
        self.assertEqual((plan['color'], plan['plate']), ('#222326', '#F2EDE4'))

    def test_a_colour_given_by_hand_stays_and_the_brand_fills_in_the_other(self):
        plan = self.subtitles('--brand', 'house', '--subtitle-color', '#FFD400')
        self.assertEqual((plan['color'], plan['plate']), ('#FFD400', '#323E66'))
        plan = self.subtitles('--brand', 'house', '--subtitle-plate', '#FFFFFF')
        self.assertEqual((plan['color'], plan['plate']), ('#222326', '#FFFFFF'))

    def test_the_same_brand_still_sets_the_pad_colour(self):
        self.assertEqual(cutdown.parse_args(['-i', str(self.video), '--mode', 'pad', '--brand', 'house']).pad_color,
                         '0x323E66')

    def test_text_that_is_hard_to_read_on_its_plate_is_warned_about(self):
        plan = self.subtitles('--subtitle-color', '#3A3A3A')
        self.assertEqual(len(plan['warnings']), 1)
        self.assertIn('hard to read on the plate', plan['warnings'][0])

    def test_contrast_runs_from_one_to_twenty_one(self):
        self.assertAlmostEqual(cutdown.contrast('0x000000', '0xFFFFFF'), 21.0, places=1)
        self.assertAlmostEqual(cutdown.contrast('0x777777', '0x777777'), 1.0, places=3)


class RenderTests(unittest.TestCase):
    """What actually lands in the frame."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name)
        cls.video, cls.srt, cls.out = root / 'black.mp4', root / 'black.srt', root / 'subbed.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=6',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=6', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(cls.video)], check=True, capture_output=True)
        cls.srt.write_text(SRT, encoding='utf-8')
        stream = io.StringIO()
        # plate and text in one colour, so that any point of a plate can be asked for it
        with redirect_stdout(stream):
            assert cutdown.main(['-i', str(cls.video), '-f', '1:1', '-o', str(cls.out), '--preset', 'ultrafast',
                                 '--segment', '0-3', '--segment', '3.5-6', '--subtitles', str(cls.srt),
                                 '--subtitle-plate', '#FF00FF', '--subtitle-color', '#FF00FF',
                                 '--subtitle-bottom', '100', '--json']) == 0
        cls.result = json.loads(stream.getvalue())

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_a_cue_is_on_screen_for_its_time_and_not_before_or_after(self):
        # the first cue runs 1.0-2.5; the lowest plate sits just above 100px from the bottom
        self.assertFalse(is_magenta(pixel(self.out, 0.5, 540, 950)))
        self.assertTrue(is_magenta(pixel(self.out, 1.6, 540, 950)))
        self.assertFalse(is_magenta(pixel(self.out, 2.8, 540, 950)))

    def test_a_cue_after_a_cut_is_on_screen_at_its_time_in_the_cut_down(self):
        # 4.0-5.5 in the source; half a second was cut out before it
        self.assertFalse(is_magenta(pixel(self.out, 3.3, 540, 950)))
        self.assertTrue(is_magenta(pixel(self.out, 4.2, 540, 950)))
        self.assertFalse(is_magenta(pixel(self.out, 5.3, 540, 950)))

    def test_nothing_is_drawn_below_the_distance_from_the_bottom(self):
        self.assertFalse(is_magenta(pixel(self.out, 1.6, 540, 1000)))

    def test_the_result_says_how_the_subtitles_were_set(self):
        subtitles = self.result['outputs'][0]['subtitles']
        self.assertEqual((subtitles['cues'], subtitles['outside'], subtitles['size']), (2, 0, 48))
        self.assertEqual(self.result['outputs'][0]['duration'], 5.5)

    def test_picture_and_sound_keep_the_length_of_the_cut(self):
        for stream in ('v:0', 'a:0'):
            length = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', stream, '-show_entries',
                                           'stream=duration', '-of', 'csv=p=0', str(self.out)],
                                          check=True, capture_output=True, text=True).stdout.strip())
            self.assertAlmostEqual(length, 5.5, delta=0.15)


    def test_the_picture_has_the_frames_of_the_cut_and_no_more(self):
        frames = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames',
                                 '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', str(self.out)],
                                check=True, capture_output=True, text=True).stdout.strip()
        self.assertEqual(int(frames), 55)   # 5.5 s kept at 10 frames a second


if __name__ == '__main__':
    unittest.main()
