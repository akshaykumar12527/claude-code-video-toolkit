"""Offline CLI and adapter tests. No MLX, model download or cloud key needed."""

import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import voice_mlx
import voiceover


class LocalVoiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "model"
        for directory in (self.model, self.model / "speech_tokenizer"):
            directory.mkdir()
            (directory / "config.json").write_text(json.dumps({
                "model_type": "qwen3_tts", "tts_model_type": "base",
            }))
            (directory / "model.safetensors").touch()
        self.ref = self.root / "voice.wav"
        self.ref.write_bytes(b"keep")
        self.script = self.root / "one.txt"
        self.script.write_text("A cup of coffee.")
        self.out = self.root / "line.wav"
        self.options = ["--provider", "mlx", "--mlx-model", str(self.model)]
        self.single = ["--script", str(self.script), "--output", str(self.out)]
        self.reference = ["--ref-audio", str(self.ref), "--ref-text", "Private reference words"]

    def cli(self, args, fails=False):
        stdout = io.StringIO()
        with (
            patch.object(sys, "argv", ["voiceover.py", "--json", *self.options, *args]),
            patch.object(voiceover, "load_dotenv"),
            patch.object(voiceover, "generate_single_audio_qwen3", side_effect=AssertionError),
            patch.object(voiceover, "generate_batch_audio_qwen3", side_effect=AssertionError),
            contextlib.redirect_stdout(stdout),
        ):
            if fails:
                with self.assertRaises(SystemExit) as raised:
                    voiceover.main()
                self.assertNotEqual(raised.exception.code, 0)
            else:
                voiceover.main()
        self.assertNotIn("Private reference words", stdout.getvalue())
        return json.loads(stdout.getvalue())

    def test_brand_dry_run_without_loading_mlx(self):
        config = {"qwen3": {"clone": {"refAudio": "voice.wav", "refText": self.reference[-1]}}}
        with (
            patch.object(voiceover, "load_brand_voice_config", return_value=config),
            patch.object(voiceover, "get_brand_dir", return_value=self.root),
            patch.object(voice_mlx.LocalClone, "_load") as load,
        ):
            result = self.cli(["--brand", "test", "--dry-run", *self.single])
            self.assertEqual(result["speaker"], "local clone")
            load.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_missing_reference_or_tokenizer_and_overwrite_fail_closed(self):
        self.assertIn("recording", self.cli(self.single, True)["error"])
        same = [*self.single[:-1], str(self.ref)]
        self.assertIn("reference", self.cli([*same, *self.reference], True)["error"])
        self.assertEqual(self.ref.read_bytes(), b"keep")
        (self.model / "speech_tokenizer" / "model.safetensors").unlink()
        self.assertIn("weights", self.cli([*self.single, *self.reference], True)["error"])

    def test_uncached_design_never_starts_cloud_generation(self):
        config = {"qwen3": {"clone": {"design": {"seedText": "hello", "instruct": "warm"}}}}
        with (
            patch.object(voiceover, "load_brand_voice_config", return_value=config),
            patch.object(voiceover, "get_brand_dir", return_value=self.root),
            patch.dict(sys.modules, {"qwen3_tts": None}),
        ):
            self.assertIn("cached", self.cli(["--brand", "test", *self.single], True)["error"])

    def test_missing_metal(self):
        with patch.object(voice_mlx.platform, "system", return_value="Linux"):
            self.assertIn("Apple silicon", self.cli([*self.single, *self.reference], True)["error"])

    def test_bad_audio_and_limit_preserve_existing_output(self):
        self.out.write_bytes(b"original")
        for count, audio in [(1024, [1]), (2, [float("nan")]), (2, [0]), (0, [])]:
            model = Mock(sample_rate=24000)
            model.generate.return_value = [SimpleNamespace(audio=audio, token_count=count, peak_memory_usage=1)]
            with patch.object(voice_mlx.LocalClone, "_load", return_value=model):
                result = self.cli([*self.single, *self.reference], True)
                self.assertFalse(result["success"])
                self.assertEqual(self.out.read_bytes(), b"original")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_scene_reuse_json_and_relative_concat(self):
        import os
        from contextlib import ExitStack
        (self.root / "two.txt").write_text("[tone: warm]\nAnother cup.")
        model = Mock(sample_rate=24000)
        model.generate.return_value = [SimpleNamespace(audio=[.1, -.1] * 12000, token_count=12,
                                                       peak_memory_usage=2.1)]
        with ExitStack() as stack:
            stack.callback(os.chdir, Path.cwd())
            os.chdir(self.root)
            load = stack.enter_context(patch.object(voice_mlx.LocalClone, "_load", return_value=model))
            result = self.cli(["--scene-dir", ".", "--concat", "both.mp3", *self.reference])
            self.assertTrue(result["concat"]["success"])
            self.assertAlmostEqual(result["concat"]["duration_seconds"], 2, delta=.25)
            self.assertEqual(model.generate.call_args.kwargs["text"], "Another cup.")
            self.assertEqual(model.generate.call_count, 2)
            load.assert_called_once()
            self.assertEqual(result["scenes"][0]["mlx_peak_gb"], 2.1)
            with patch.object(voiceover, "concat_audio_files", return_value={"success": False}):
                self.assertFalse(self.cli(["--scene-dir", ".", "--concat", "bad.mp3", *self.reference], True)["success"])
