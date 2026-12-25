import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import captions
from captions import export_subtitles


class SubtitleTests(unittest.TestCase):
    def test_srt_and_vtt_preserve_text_and_timing(self):
        words = [{'text': ' Hola', 'startMs': 0, 'endMs': 500},
                 {'text': ' mundo', 'startMs': 600, 'endMs': 1000}]
        self.assertEqual(export_subtitles(words), '1\n00:00:00,000 --> 00:00:01,000\nHola mundo\n')
        vtt = export_subtitles(words, format='vtt', max_words=1)
        self.assertTrue(vtt.startswith('WEBVTT\n\n'))
        self.assertIn('2\n00:00:00.600 --> 00:00:01.000\nmundo', vtt)

    def test_invalid_timing_and_word_limits_are_rejected(self):
        for value in (True, float('nan'), 10**1000, -1):
            with self.subTest(value=str(value)[:20]), self.assertRaises(ValueError):
                export_subtitles([{'text': 'hello', 'startMs': value, 'endMs': 500}])
        for limit in (True, 1.5, 0, 31):
            with self.assertRaises(ValueError):
                export_subtitles([], max_words=limit)
        with self.assertRaises(ValueError):
            export_subtitles([{'text': 'a', 'startMs': 500, 'endMs': 200}])

    def test_overlapping_neighbours_from_our_pipeline_are_clamped(self):
        # to_remotion: a zero-length word at 1.0s becomes 1000-1001 ms while the next starts at 1000
        srt = export_subtitles([{'text': 'a', 'startMs': 1000, 'endMs': 1001},
                                {'text': 'b', 'startMs': 1000, 'endMs': 1400}], max_words=1)
        self.assertIn('00:00:01,001 --> 00:00:01,400\nb', srt)
        # align: an interpolated word stretched past the next matched word
        srt = export_subtitles([{'text': 'brave', 'startMs': 300, 'endMs': 740},
                                {'text': 'world.', 'startMs': 550, 'endMs': 700}], max_words=1)
        self.assertIn('00:00:00,740 --> 00:00:00,741\nworld.', srt)  # a cue is never zero length

    def test_caption_json_is_kept_when_a_subtitle_cannot_be_built(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / 'voice.captions.json'
            words = [{'text': 'hello', 'startMs': 0, 'endMs': 500}]
            with patch.object(captions, 'export_subtitles', side_effect=ValueError('bad')):
                with self.assertRaises(ValueError):
                    captions.write_caption_outputs(out, words, srt=True)
            self.assertEqual(json.loads(out.read_text(encoding='utf-8')), words)

    def test_only_vtt_escapes_markup_and_ampersands(self):
        words = [{'text': 'A & <b>two</b>\n\n --> three', 'startMs': 0, 'endMs': 500}]
        srt = export_subtitles(words)
        self.assertIn('A & <b>two</b>', srt)
        self.assertNotIn('&amp;', srt)
        self.assertEqual(srt.count('-->'), 1)
        vtt = export_subtitles(words, format='vtt')
        self.assertIn('A &amp; &lt;b&gt;two&lt;/b&gt;', vtt)
        self.assertEqual(vtt.count('-->'), 1)

    def test_sentence_and_pause_boundaries_respect_word_limit(self):
        words = [{'text': text, 'startMs': start, 'endMs': end} for text, start, end in [
            (' One.', 0, 300), (' Two', 300, 500), (' three', 1200, 1400),
            (' four', 1400, 1500), (' five', 1500, 1700)]]
        cues = export_subtitles(words, max_words=2).strip().split('\n\n')
        self.assertEqual([cue.splitlines()[-1] for cue in cues], ['One.', 'Two', 'three four', 'five'])
        self.assertIn('00:00:00,300 --> 00:00:00,500', cues[1])

    def test_cli_offline_export_overwrites_without_transcription(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'words.captions.json'
            target = Path(directory) / 'words.srt'
            source.write_text(json.dumps([{'text': 'مرحبا & hello', 'startMs': 0, 'endMs': 500}]), encoding='utf-8')
            command = [sys.executable, str(ROOT / 'tools/captions.py'), str(source), '--srt', '--vtt', '--json']
            for _ in range(2):
                result = subprocess.run(command, capture_output=True, encoding='utf-8',
                                        env={**os.environ, 'PYTHONIOENCODING': 'ascii', 'ELEVENLABS_API_KEY': ''})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIsNone(json.loads(result.stdout)['engine'])
            self.assertIn('مرحبا & hello', target.read_text(encoding='utf-8'))
            self.assertIn('&amp;', target.with_suffix('.vtt').read_text(encoding='utf-8'))
            saved = target.read_bytes()
            source.write_text('[{"text":"bad","startMs":500,"endMs":0}]')
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(target.read_bytes(), saved)

    def test_transcription_creates_json_and_both_subtitles_in_one_call(self):
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / 'voice.wav'
            audio.write_bytes(b'fixture')
            heard = [{'w': 'Author', 's': 0., 'e': .4}, {'w': 'text.', 's': .4, 'e': .8}]
            with patch.dict(os.environ, {'ELEVENLABS_API_KEY': 'test-key'}), patch.object(captions, 'transcribe_scribe', return_value=heard) as transcribe, redirect_stdout(io.StringIO()):
                captions.main([str(audio), '--engine', 'scribe', '--srt', '--vtt', '--json'])
                transcribe.assert_called_once()
            self.assertEqual(json.loads(audio.with_suffix('.captions.json').read_text())[1]['text'], ' text.')
            self.assertIn('Author text.', audio.with_suffix('.srt').read_text())
            self.assertTrue(audio.with_suffix('.vtt').read_text().startswith('WEBVTT'))

    def test_failed_atomic_write_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'words.srt'
            target.write_text('previous')
            with patch.object(captions.os, 'replace', side_effect=OSError('write denied')):
                with self.assertRaises(OSError):
                    captions.write_text_atomic(target, 'replacement')
            self.assertEqual(target.read_text(), 'previous')
            self.assertEqual(len(list(Path(directory).iterdir())), 1)


def timed(text, *, each=400, start=0, gap=0):
    """Caption words from a sentence: one word every `each` ms, with `gap` ms of silence after each."""
    out = []
    for token in text.split():
        out.append({'text': token, 'startMs': start, 'endMs': start + each})
        start += each + gap
    return out


def cues(srt):
    return [block.split('\n')[2:] for block in srt.strip().split('\n\n')]


def spans(srt):
    return [block.split('\n')[1] for block in srt.strip().split('\n\n')]


class ReadingCueTests(unittest.TestCase):
    """The reading cue style: a line budget, a wrap, and a minimum time on screen."""

    SENTENCE = ('Every render is checked against the baseline before it is published, '
                'so a change that moves a single frame cannot reach anybody unseen.')

    def test_reading_style_wraps_every_cue_into_the_line_budget(self):
        words = timed(self.SENTENCE)
        for lines in cues(export_subtitles(words, style='reading')):
            self.assertLessEqual(len(lines), 2)
            self.assertLessEqual(max(len(line) for line in lines), 42)
        # the words style puts the same cue on one line, which the player then wraps where it likes
        one_line = cues(export_subtitles(words))
        self.assertTrue(all(len(lines) == 1 for lines in one_line))
        self.assertGreater(max(len(lines[0]) for lines in one_line), 42)

    def test_a_cue_is_held_through_the_silence_that_follows_it(self):
        words = timed('Short cue.', each=300) + timed('Next one here.', each=300, start=5000)
        # 600ms of speech, stretched to the 1.0s minimum and then held 0.9s into the pause
        self.assertEqual(spans(export_subtitles(words, style='reading'))[0],
                         '00:00:00,000 --> 00:00:01,900')

    def test_a_cue_is_never_stretched_onto_the_one_after_it(self):
        words = timed('Long enough to fill the line.', each=300)
        words += timed('Yes.', each=300, start=4000)
        words += timed('Another sentence follows.', each=300, start=4300)
        starts_next = int(spans(export_subtitles(words, style='reading'))[2][:12].replace(':', '').replace(',', ''))
        ends_short = int(spans(export_subtitles(words, style='reading'))[1][-12:].replace(':', '').replace(',', ''))
        self.assertLessEqual(ends_short, starts_next)

    def test_the_longest_allowed_time_limits_the_hold(self):
        # 6.6 seconds of speech and 0.9 of hold would make 7.5
        words = timed('One two three four five six.', each=1100)
        self.assertEqual(spans(export_subtitles(words, style='reading'))[0],
                         '00:00:00,000 --> 00:00:07,000')
        short = timed('One two three.', each=1000)
        self.assertEqual(spans(export_subtitles(short, style='reading', max_duration=3.5))[0],
                         '00:00:00,000 --> 00:00:03,500')

    def test_the_longest_allowed_time_never_cuts_speech(self):
        # 12 seconds of speech: the cue stays until the last word ends, and gets no hold
        words = timed('One two three four five six.', each=2000)
        self.assertEqual(spans(export_subtitles(words, style='reading'))[0],
                         '00:00:00,000 --> 00:00:12,000')
        self.assertEqual(spans(export_subtitles(words, style='reading', max_duration=4))[0],
                         '00:00:00,000 --> 00:00:12,000')

    def test_a_long_run_without_a_break_is_cut_quickly(self):
        # no punctuation and no pause, as from a recogniser that gives neither
        words = timed(' '.join(['word'] * 600))
        started = time.perf_counter()
        srt = export_subtitles(words, style='reading', max_lines=4)
        self.assertLess(time.perf_counter() - started, 5)
        self.assertTrue(all(len(cue) <= 4 and max(map(len, cue)) <= 42 for cue in cues(srt)))
        self.assertEqual(' '.join(line for cue in cues(srt) for line in cue).split(), ['word'] * 600)

    def test_lines_that_fill_the_budget_exactly_still_wrap(self):
        # 21 characters on two lines of 10: the break takes the space with it
        words = timed('aaaaaaaaaa bbbbbbbbbb')
        self.assertEqual(cues(export_subtitles(words, style='reading', max_line=10)),
                         [['aaaaaaaaaa', 'bbbbbbbbbb']])

    def test_bind_words_keep_a_line_from_ending_on_a_function_word(self):
        english = timed('Every render is checked against the baseline before it is published.')
        self.assertEqual(cues(export_subtitles(english, style='reading'))[0][0],
                         'Every render is checked against the')
        self.assertEqual(cues(export_subtitles(english, style='reading', language='en'))[0][0],
                         'Every render is checked against')
        german = timed('Die Zeile endet nicht auf einem Wort, das zum nächsten gehört.')
        self.assertEqual(cues(export_subtitles(german, style='reading'))[0],
                         ['Die Zeile endet nicht auf einem', 'Wort, das zum nächsten gehört.'])
        self.assertEqual(cues(export_subtitles(german, style='reading', language='de-DE'))[0],
                         ['Die Zeile endet nicht auf einem Wort,', 'das zum nächsten gehört.'])

    def test_a_single_line_budget_splits_instead_of_wrapping(self):
        german = timed('Die Zeile endet nicht auf einem Wort, das zum nächsten gehört.')
        self.assertEqual(cues(export_subtitles(german, style='reading', max_lines=1, language='de')),
                         [['Die Zeile endet nicht auf einem Wort,'], ['das zum nächsten gehört.']])

    def test_a_word_longer_than_the_line_is_still_written(self):
        words = timed('Donaudampfschifffahrtsgesellschaftskapitaensmuetze passt nicht.')
        self.assertIn('Donaudampfschifffahrtsgesellschaftskapitaensmuetze',
                      export_subtitles(words, style='reading', language='de'))

    def test_impossible_cue_settings_are_rejected(self):
        words = [{'text': 'a', 'startMs': 0, 'endMs': 500}]
        for kwargs in ({'style': 'broadcast'}, {'max_line': 9}, {'max_line': 42.0}, {'max_lines': 0},
                       {'max_lines': 5}, {'min_duration': -1}, {'hold': float('nan')},
                       {'min_duration': 4, 'max_duration': 2}, {'max_duration': True}):
            with self.subTest(**{k: str(v) for k, v in kwargs.items()}), self.assertRaises(ValueError):
                export_subtitles(words, style=kwargs.pop('style', 'reading'), **kwargs)

    def test_cli_writes_reading_cues_from_an_existing_caption_json(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'talk.captions.json'
            source.write_text(json.dumps(timed(self.SENTENCE)), encoding='utf-8')
            result = subprocess.run(
                [sys.executable, str(ROOT / 'tools/captions.py'), str(source), '--srt',
                 '--cue-style', 'reading', '--language', 'en', '--json'],
                capture_output=True, encoding='utf-8',
                env={**os.environ, 'ELEVENLABS_API_KEY': ''})
            self.assertEqual(result.returncode, 0, result.stderr)
            written = (Path(directory) / 'talk.srt').read_text(encoding='utf-8')
            self.assertIn('Every render is checked against\nthe baseline', written)
            for lines in cues(written):
                self.assertLessEqual(max(len(line) for line in lines), 42)
