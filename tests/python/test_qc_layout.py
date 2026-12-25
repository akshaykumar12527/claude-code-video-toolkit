"""qc.py --layout turns the browser's text measurements into findings: text running into other text, and a line
that says what was measured when nothing is wrong."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import qc  # noqa: E402

FPS = 30


def word(text, frame, x, y, w=120, h=56, font=48):
    return {'text': text, 'frame': frame, 'product': False, 'fontPx': font, 'bold': True, 'bbox': [x, y, x + w, y + h],
            'offCanvas': 0, 'clipped': 0}


def audit(texts, frames):
    return {'composition': {'id': 'Episode', 'fps': FPS, 'width': 1920, 'height': 1080}, 'samples': frames,
            'texts': texts, 'failedRequests': [], 'pageErrors': []}


def run(data):
    report = qc.Report()
    qc.check_layout(data, report)
    return [f for f in report.findings if f['check'] == 'layout']


class LayoutTests(unittest.TestCase):
    frames = [0, 30, 60, 90]

    def test_a_line_on_the_last_row_is_one_finding_in_reading_order(self):
        texts = []
        for f in self.frames[1:]:
            texts += [word('Tempo,', f, 120, 380), word('key', f, 250, 380)]       # the last row
            texts += [word('Or', f, 120, 400), word('start', f, 250, 400)]         # the line under it, 20px too high
        found = [x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap']
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['text'], 'Or start')
        self.assertEqual(found[0]['other'], 'Tempo, key')
        self.assertIn('0:01.0-0:03.0', found[0]['message'])

    def test_one_sample_of_overlap_is_an_entrance(self):
        texts = [word('Tempo,', 30, 120, 380), word('Or', 30, 120, 400), word('Tempo,', 60, 120, 380), word('Or', 60, 120, 480)]
        self.assertFalse([x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap'])

    def test_a_word_wrapped_over_two_lines_is_not_an_overlap(self):
        texts = []
        for f in self.frames:
            texts += [word('ACE-Step,', f, 100, 900, w=400, h=140), word('model', f, 100, 980)]
        self.assertFalse([x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap'])

    def test_lines_that_only_touch_are_clean(self):
        texts = [word('Title', f, 120, 100) for f in self.frames] + [word('Row', f, 120, 156) for f in self.frames]
        found = run(audit(texts, self.frames))
        self.assertEqual([x.get('kind') for x in found], ['clean'])
        self.assertIn('4 samples of Episode, 8 texts measured', found[0]['message'])

    def test_no_clean_line_when_something_is_found(self):
        texts = [dict(word('Off', f, 1900, 100), offCanvas=40) for f in self.frames]
        kinds = [x.get('kind') for x in run(audit(texts, self.frames))]
        self.assertIn('offCanvas', kinds)
        self.assertNotIn('clean', kinds)

    # Boxes below are what Chromium measures for PingFang SC: a line's box is 1.4 times its font size (Arial's is 1.12),
    # and the glyphs fill 0.92 of the size, centred in the box

    def test_rows_set_solid_in_a_cjk_font_are_clean(self):
        texts = [word(f'第 {i + 1} 局', f, 84, 407 + 30 * i, w=200, h=42, font=30) for f in self.frames for i in range(4)]
        self.assertFalse([x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap'])

    def test_a_figure_over_its_label_in_a_cjk_font_is_clean(self):
        texts = []
        for f in self.frames:
            texts += [word('6', f, 67, 391, w=51, h=119, font=85), word('约 100 个', f, 72, 499, w=128, h=42, font=30)]
        self.assertFalse([x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap'])

    def test_a_cjk_line_on_the_last_row_is_still_found(self):
        texts = []
        for f in self.frames:
            texts += [word('第 3 局', f, 84, 471, w=200, h=42, font=30),
                      word('这一行压在上面', f, 84, 485, w=210, h=42, font=30)]
        found = [x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap']
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['text'], '这一行压在上面')

    def test_a_collision_is_found_while_the_camera_pushes_in(self):
        # A slow push in moves every box a pixel or two between samples; it is the same collision throughout
        texts = []
        for k, f in enumerate(self.frames):
            texts += [word('Tempo,', f, 120 - k, 380 - 2 * k), word('key', f, 250 - k, 380 - 2 * k)]
            texts += [word('Or', f, 120 - k, 400 - k), word('start', f, 250 - k, 400 - k)]
        found = [x for x in run(audit(texts, self.frames)) if x.get('kind') == 'overlap']
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['text'], 'Or start')
        self.assertEqual(found[0]['other'], 'Tempo, key')
        self.assertIn('0:00.0-0:03.0', found[0]['message'])


if __name__ == '__main__':
    unittest.main()
