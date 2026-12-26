# Voiceover

Narration with ElevenLabs, Qwen3-TTS or 60db, and how to fix a cloned voice that sounds flat or rushed. Work from the toolkit root. Use `uv run` unless a section specifies its own environment. Each tool also has `--help`, and the registry lists its options.

## Voiceover Generation

Use `voiceover.py --provider` to choose **elevenlabs** (default), **qwen3** on Modal or RunPod,
**60db**, or [**mlx** for local cloning on Apple silicon](#local-voice-cloning-on-apple-silicon).
ElevenLabs and 60db share a 0 to 1 scale for stability and similarity.
The toolkit converts those two values to 0 to 100 for 60db. Speed stays a multiplier.
The local clone takes its delivery from your recording.

```bash
# Per-scene generation (recommended, ElevenLabs default)
uv run tools/voiceover.py --scene-dir public/audio/scenes --json

# Using Qwen3-TTS on a cloud GPU (provider charges may apply)
uv run tools/voiceover.py --provider qwen3 --tone warm --scene-dir public/audio/scenes --json

# Using 60db (premium cloud TTS — needs SIXTYDB_API_KEY)
uv run tools/voiceover.py --provider 60db --scene-dir public/audio/scenes --json
uv run tools/voiceover.py --provider 60db --voice-id <uuid> --stability 0.6 --script SCRIPT.md --output out.mp3

# Single file (legacy)
uv run tools/voiceover.py --script SCRIPT.md --output out.mp3
```

ElevenLabs takes a set number of requests at once per account (three on Starter). Takes voiced in parallel, or
two projects voicing on one account at the same time, get `429 concurrent_limit_exceeded` and the run stops part
way through a folder. Voice take folders one after another, and re-run a folder that stopped.

### 60db (standalone)

`tools/sixtydb_tts.py` is the dedicated 60db tool (counterpart to `qwen3_tts.py`).
It exposes a `generate_audio()` used by `voiceover.py` and `redub.py`, plus a CLI.
Three transports all produce a finished audio file: `synthesize` (REST, default),
`stream` (NDJSON), and `websocket` (realtime; needs `pip install websocket-client`).

```bash
uv run tools/sixtydb_tts.py --text "Hello world" --output hello.mp3
uv run tools/sixtydb_tts.py --text "Hello" --transport stream --output hello.mp3
uv run tools/sixtydb_tts.py --list-voices          # GET /myvoices
```

Config: `SIXTYDB_API_KEY` (required), `SIXTYDB_VOICE_ID` (optional, falls back to
60db's default voice). Brands carry a `sixtydb` block in `voice.json` (voiceId +
settings). `redub.py --tts-provider 60db` uses 60db for the new voice while
transcription stays on ElevenLabs Scribe (60db has no STT); in `--sync` mode the
60db output is run back through Scribe to recover word timestamps.

## Clone Prosody (when a cloned voice sounds flat or rushed)

A clone copies its reference clip's **pace and intonation**. If the lines come out fast and flat, the clip is
fast and flat, and `--max-wpm` stretching below ~0.9x only smears them. Measure, then fix the clip:

```bash
uv sync --extra prosody
uv run tools/voice_prosody.py measure assets/voices/lugh-ref.wav public/audio/scenes/*.mp3   # sd < 2 st = flat
uv run tools/voice_prosody.py expand assets/voices/lugh-ref.wav assets/voices/lugh-ref-expressive.wav \
    --pitch 2.0 --tempo 0.85          # same voice and accent, bigger melody, 15% slower; clone from this
```

Then generate **one `.txt` per sentence**, three takes, and let `pick_takes.py` choose by pace then pitch spread
(it stretches only a winner still over 170 wpm, never below 0.9x):

```bash
for t in 1 2 3; do cp -r public/audio/phrases public/audio/takes/t$t; \
  uv run tools/voiceover.py --provider qwen3 --ref-audio assets/voices/lugh-ref-expressive.wav \
    --ref-text "..." --scene-dir public/audio/takes/t$t; done
uv run tools/pick_takes.py --takes-dir public/audio/takes --output public/audio/scenes --json
```

**Pronunciation (Qwen3 has no phoneme tags):** short words that look like acronyms can come out spelled, so "ops
escalations" became "O-P-S escalations". Fix it in the text: sentence case ("Ops"), or let a phrase carry it ("the ops
team"). The `.txt` is also the caption text, so prefer a rewording to a respelling ("opps"). To check by transcript,
copy the MP3s to a folder without their `.txt` and run `captions.py` there: the raw transcript shows letters as
"OP-IS" or "OPS".

**A high voice needs its own pitch range.** `measure`, `expand` and `pick_takes.py` look for pitch between 60 and
350 Hz by default, which suits a low voice. For a voice whose median is over about 160 Hz (the `medHz` column) pass
`--floor 100 --ceiling 500` to all three. With the default range a calm reference at 178 Hz measured 5.2 st
("theatrical") where the right range gives 2.5 st, so the label was wrong and the picker's choice by pitch meant
little.

**What preparing a reference bought, measured (how-to episode 6, a clone narrating a whole episode).** Nine takes
of the same three sentences from each clip. Pace is words over the spoken span, first sound to last:

| Reference | Clone pace, mean (range) | Clone pitch sd |
|---|---|---|
| Raw, 18.5 s, 2.5 st | 224 wpm (204 to 248) | 2.5 st |
| `expand --tempo 0.8 --pitch 1.5`, default range | 192 wpm (174 to 223) | 2.8 st |
| The same with `--floor 100 --ceiling 500` | 191 wpm (176 to 203) | 2.7 st |

So the clip sets the middle, and takes still spread 30 to 50 wpm around it. A clone reads faster than its
reference: this one reads at about 95 wpm (it is full of initials and pauses) and the clone still came out at 190.

- **Measure pace over the spoken span, not the file.** A generated line carries up to a second of silence before
  the first word or after the last. Counted as speech, it made these takes read 20 to 25 wpm slower than they
  are (200 and 171 in place of 224 and 192), and the calmest-looking take was often the one with the most
  silence. `pick_takes.py` measures the span. The `wpm` that `voiceover.py` and `qwen3_tts.py` print, and their
  `--max-wpm` clamp, still use the file's length: read them as a floor.
- **Set the ceiling where the voice can reach it.** From 190 wpm, a 150 ceiling means slowing every line by a
  fifth, which smears. This episode used `--pace-min 140 --pace-max 170 --max-wpm 165 --min-tempo 0.85`: 16 of
  24 lines were slowed, six of them by more than a tenth, and three stayed over (171 to 180). For a slower
  narrator, slow the reference further and clone again; do not stretch the output more.
- **More takes stop helping after four.** Eight and twelve takes of the fastest lines found nothing slower.
- **A line that rushes on every take is the sentence, not the luck.** Two short sentences in one file, or a line
  ending on a throwaway clause ("for you to listen to"), read fastest on every take. Reword it as one sentence
  with a real ending and voice it again.
- Cut the silence before levelling: ffmpeg's `silenceremove` did not catch it, so cut each file by where its
  level first and last passes about -42 dB, keeping 0.1 s before and 0.25 s after.
- Check the words with a raw transcript, as below. Names are often fine as written: "Qwen three" and "ElevenLabs"
  needed no respelling. A transcript can also catch a soft word ("our" heard as "her").

**Where a reference goes.** For cloning, the recording is uploaded so the endpoint can fetch it. With R2 set up it
goes to your own bucket and is deleted after the call. If R2 is missing, or the upload to it fails, the tools try a
public temporary file host, and `qwen3_tts.py` warns after that has happened. Nothing turns this off, so for a voice
you would not post in public check that R2 works first (`uv run tools/verify_setup.py --remote`), or clone it
[on your own Mac](#local-voice-cloning-on-apple-silicon). Clone only a voice whose owner has agreed.

Lugh's expressive reference lives at `assets/voices/lugh-ref-expressive.wav`. Measured on release 650: the raw
clip gave clones at 1.7-2.1 st sd and 180-215 wpm; the expanded clip gave 3-4 st at 145-165 wpm with no stretch.
Short closing sentences still rush; take selection handles most of it.

### Recording a reference that doesn't rush

Measured on a new clone of a male voice (December 2026, Qwen3, the same two test lines on every reference):

- **The clone runs faster than the reference, not at its pace.** References spoken at 168 and 183 wpm gave
  clones at 190 to 250 wpm. A take spoken deliberately slowly, at 130 wpm with a one to two second pause between
  sentences, gave 145 to 195. Ask for that: slower than feels natural, with real pauses. Fast, chatty takes
  can't be rescued later, and stretching them below about 0.85x starts to sound stretched.
- **Record about 40 seconds and cut two 20-second windows** on sentence breaks. Windows from the same take
  gave clones 30 wpm apart, and the ear didn't always pick the slower one. Test both on the video's own lines,
  then clamp the chosen one's pace with `--max-wpm` if it needs it.
- **Freestyle beats reading a script.** Talking about something real (a trip to the shops) gives livelier
  intonation than read text. Transcribe the window with Whisper, then correct names and turns of phrase by hand.
  The transcript must match what was said, dialect included, and numbers spelled as spoken ("twenty-six").
- **Keep a person's voice out of the repo.** `assets/voices/*.wav` is gitignored. A brand's `qwen3.clone.refAudio`
  can point there (`../../assets/voices/<name>.wav`, relative to the brand folder).

## Local voice cloning on Apple silicon

Use a recording you have permission to clone and an exact transcript. This route runs
Qwen3-TTS Base on an Apple silicon Mac with Metal access, FFmpeg and ffprobe.
It is optional. Other machines can still use the separate cloud providers.

### One-time setup

Run these commands from the toolkit root with network access. They install into
an isolated environment and download the [4-bit Base model](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit)
including the speech tokenizer. Allow about 1.6 GiB for model files plus the
environment and download cache. Keep the whole directory together.

```bash
uv venv --python 3.12 scratch/voice-mlx/env
uv pip install --python scratch/voice-mlx/env/bin/python mlx-audio==0.6.11 python-dotenv huggingface-hub
scratch/voice-mlx/env/bin/hf download mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit --local-dir scratch/voice-mlx/model
```

### Generate offline

Use the isolated Python below. Set NAME to your brand with a local
`qwen3.clone.refAudio` and `refText` in voice.json. Alternatively replace
`--brand NAME` with `--ref-audio recording.wav --ref-text "Exact words spoken"`.
Use a fresh destination for each take. Keep reference recordings and outputs private.

```bash
py=scratch/voice-mlx/env/bin/python
model=scratch/voice-mlx/model
"$py" tools/voiceover.py --provider mlx --mlx-model "$model" --brand NAME \
  --script script.txt --output scratch/voice-mlx/take.wav --mlx-seed 47 --json
"$py" tools/voiceover.py --provider mlx --mlx-model "$model" --brand NAME \
  --scene-dir public/audio/scenes --concat scratch/voice-mlx/all.mp3 --json
```

Add `--dry-run` to check paths and scripts without loading MLX. Actual synthesis
requires a complete local model and a usable GPU. The provider sets Hugging Face
offline mode and has no cloud fallback, asset upload or API key requirement.
A cached VoiceDesign reference also works. Creating a new designed voice is
a separate cloud operation. Tone instructions and built-in speaker names do
not control clone delivery. Use `--temperature`, `--top-p` or a different
`--mlx-seed` for alternative takes. Listen for numbers, names and clipped endings.
A quiet reference can produce quiet takes. Check levels before mixing and
measure the finished render with `uv run tools/qc.py --render out/video.mp4`.

One process loads the model once and generates scenes in order. The seed starts
that sequence. Use short scripts. Split long narration into scenes if a generation
reaches the 1,024 token limit. Single outputs support WAV and MP3. Scene outputs
and their optional combined file use MP3. JSON reports synthesis time including
initialization on the first scene, the MLX process peak in decimal GB and zero
provider fees. Memory use depends on the reference and script. The 256 MiB cache
setting limits reusable allocations only. If Metal is unavailable, check that
Python runs natively and that its environment allows GPU access.

## Qwen3-TTS (Standalone)

```bash
uv run tools/qwen3_tts.py --text "Hello world" --speaker Ryan --output hello.mp3
uv run tools/qwen3_tts.py --text "Hello world" --tone warm --output hello.mp3
uv run tools/qwen3_tts.py --text "Hello" --instruct "Speak enthusiastically" --output excited.mp3
uv run tools/qwen3_tts.py --text "Hello" --ref-audio sample.wav --ref-text "transcript" --output cloned.mp3
uv run tools/qwen3_tts.py --list-voices   # 9 speakers: Ryan, Aiden, Vivian, etc.
uv run tools/qwen3_tts.py --list-tones    # neutral, warm, professional, excited, etc.
```

Temperature controls expressiveness: `--temperature 1.2` (more expressive) or `--temperature 0.4` (more consistent).
