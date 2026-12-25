"""Optional offline Qwen3-TTS Base clone backend for voiceover.py."""

import contextlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time


class LocalClone:
    """One lazy model per invocation, shared across scene scripts."""

    def __init__(self, directory, recording, transcript, language, temperature, top_p, seed):
        if not directory or not Path(directory).is_dir():
            raise ValueError("Supply --mlx-model with a downloaded Qwen3-TTS Base directory")
        self.directory = Path(directory).resolve()
        for folder in (self.directory, self.directory / "speech_tokenizer"):
            if not (folder / "config.json").is_file() or not any(folder.glob("*.safetensors")):
                raise ValueError(f"Missing local config or model weights in {folder}")
        config = json.loads((self.directory / "config.json").read_text())
        if config.get("model_type") != "qwen3_tts" or config.get("tts_model_type") != "base":
            raise ValueError("Local cloning needs Qwen3-TTS Base weights")
        if not recording or not Path(recording).is_file() or not (transcript or "").strip():
            raise ValueError("Local cloning needs an existing recording and its exact transcript")
        self.options = dict(ref_audio=str(Path(recording).resolve()), ref_text=transcript,
                            lang_code=language.lower(), temperature=temperature, top_p=top_p)
        self.seed = seed
        self.model = None

    def _load(self):
        if platform.system() != "Darwin" or platform.machine() != "arm64":
            raise RuntimeError("The MLX provider needs Apple silicon and native macOS Python")
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
        try:
            import mlx.core as mx
            from mlx_audio.tts.utils import load_model
        except ImportError as exc:
            raise RuntimeError("Check MLX Audio installation and Metal access. See docs/voiceover.md") from exc
        # Bound reusable allocations, separate from active model memory.
        mx.set_cache_limit(256 * 1024**2)
        model = load_model(str(self.directory))
        if model.tokenizer is None or not getattr(model.speech_tokenizer, "has_encoder", False):
            raise RuntimeError("Incomplete local text or speech tokenizer. Download the entire Base model")
        if self.seed is not None:
            mx.random.seed(self.seed)
        return model

    def check_output(self, output):
        if output.suffix.lower() not in (".mp3", ".wav"):
            raise ValueError("Choose .mp3 or .wav for local narration")
        if output.resolve() == Path(self.options["ref_audio"]):
            raise ValueError("Choose an output different from the reference recording")

    def generate(self, script, output):
        import numpy as np

        output = Path(output)
        self.check_output(output)
        if not script.strip():
            raise ValueError("Empty narration after removing voice directions")
        start = time.monotonic()
        # The model logs tokenizer initialization on stdout. Keep CLI JSON clean.
        with contextlib.redirect_stdout(sys.stderr):
            if self.model is None:
                self.model = self._load()
            chunks = []
            peak = 0
            for part in self.model.generate(text=script, max_tokens=1024, **self.options):
                peak = max(peak, part.peak_memory_usage)
                if part.token_count >= 1024:
                    raise ValueError("Generation hit the token limit. Split the script into shorter scenes")
                chunks.append(np.asarray(part.audio, dtype="<f4").reshape(-1))
        if not chunks or not sum(map(len, chunks)):
            raise ValueError("MLX produced no audio")
        samples = np.concatenate(chunks)
        if not np.isfinite(samples).all() or not samples.any():
            raise ValueError("MLX produced invalid or silent audio")
        rate = self.model.sample_rate
        output.parent.mkdir(parents=True, exist_ok=True)
        codec = ["-b:a", "192k"] if output.suffix.lower() == ".mp3" else ["-c:a", "pcm_s16le"]
        with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
            target = Path(tmp) / output.name
            subprocess.run(
                ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1",
                 "-i", "pipe:0", *codec, str(target)], input=samples.tobytes(), check=True,
            )
            target.replace(output)
        duration = len(samples) / rate
        return dict(success=True, output=str(output), duration_seconds=duration,
                    duration_frames_30fps=int(duration * 30), script_chars=len(script),
                    generation_seconds=round(time.monotonic() - start, 3), mlx_peak_gb=round(peak, 3), cost_usd=0)
