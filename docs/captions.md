# Burned captions and subtitles

Word-level captions from the scene audio, and SRT or VTT subtitles. Run every tool from the toolkit root with `uv run`. Each tool also has `--help`, and the registry lists its options.

## Burned Captions (after voiceover)

```bash
uv run tools/captions.py projects/my-video/public/audio/scenes            # every scene MP3
uv run tools/captions.py projects/my-video/public/audio/scenes --engine whisper   # local, free
uv run tools/captions.py projects/my-video/public/audio/voiceover.mp3 --script narration.txt
```

Writes `<name>.captions.json` (word-level, `@remotion/captions` `Caption[]` shape) beside each
audio file. sprint-review, sprint-review-v2 and product-demo render it through the shared
`<Captions>` component (`lib/components/Captions.tsx`) as soon as the file exists, with karaoke
highlighting in the theme's primary colour. `captions: { enabled: false }` in the config turns them
off; any other `Captions` prop in that block restyles them (`fontSize`, `bottom`, `karaoke`, ...).

- **Captions spell what the script says, not what was heard.** The words of the sibling `.txt`
  (which `voiceover.py --scene-dir` leaves beside every MP3) are aligned onto the transcript's
  timing, so "Remotion" never becomes "remote". A match below 60% means the `.txt` is stale.
  A line that says numbers in words matches less without being wrong: Scribe writes "one hundred
  and eighty six percent" as "186%", so lines of numbers measured 70 to 92% on how-to episode 9
  while every other line was 100%. The captions still spell the number as the script does, its
  words spread over the time of the digits.
  `--script` must be narration only, markdown headings in it would become caption words.
- **Engines:** `scribe` (ElevenLabs, default when `ELEVENLABS_API_KEY` is set) or `whisper`
  (`uv sync --extra whisper`). Both just provide timing when a script is present.
- **A phrase with no words** (a few seconds of music, a sound effect) gets an empty `.txt`. The
  tool writes its captions as `[]` without transcribing it, since a recogniser hears words in
  music; with `--joined` the phrase still takes its length on the joined timeline.
- **Re-run after re-timing audio.** The JSON holds times relative to the audio file, so changing
  `durationSeconds` is fine, but regenerating or `--max-wpm`-clamping a scene's MP3 needs new captions.
- `align_captions.py` is different: it re-times hand-written `cap()` phrases in a config, rather than
  generating word captions.

`--srt` and/or `--vtt` also write sibling subtitles, splitting cues at sentence ends, pauses
over 0.6 seconds, and `--max-words 7`. For an existing caption JSON, export offline without
transcribing again: `uv run tools/captions.py voiceover.captions.json --srt --vtt`.
Outputs overwrite atomically. Each subtitle uses the same audio-relative timeline as its JSON;
scene captions need offsets before use as subtitles for a complete render.

## Cues cut for reading

`--max-words 7` bounds a cue by word count, puts it on one line, and lets the player wrap it.
That is right for karaoke captions inside a Remotion video, where the component does the
layout. It is wrong for a subtitle file somebody else's player shows: a sentence's last words
get a cue of their own and flash past, and a line of long words runs off the side.

`--cue-style reading` cuts the same captions the way a subtitle file is usually cut.

```bash
uv run tools/captions.py talk.captions.json --srt --cue-style reading --language en
uv run tools/captions.py narration.mp3 --vtt --cue-style reading --language de --max-line 38
```

- **A line budget, and a wrap.** Up to `--max-lines 2` lines of `--max-line 42` characters,
  broken where the line reads best rather than where the words run out. A cue that will not fit
  is split at punctuation, then as evenly as the words allow.
- **A minimum time on screen.** Every cue gets `--min-duration 1.0` seconds, taken from the
  silence that follows it, and then holds another 0.9 seconds of that silence. A cue is never
  stretched onto the next one, so a cue whose successor starts straight away stays short.
- **No cue held past 7 seconds**, even when the speaker pauses for a minute afterwards. The
  limit is on the hold and never on the speech: a cue whose words take longer than that to say
  stays up until the last of them.
- **`--language` adds that language's bind words.** A line should not end on a word the eye
  reads with the next one (`against the | baseline`), so `en` and `de` ship a list of the words
  that bind. Without `--language` the break falls on punctuation and balance alone, which is
  still better than a word count. German also keeps an inflected adjective with its noun.

Measured over the same word timings, on a 14 minute recorded talk:

| | cues | longest line | cues under 1s | shortest |
|---|---|---|---|---|
| `--max-words 7` | 411 | 66 characters, one line | 70 | 0.14s |
| `--cue-style reading` | 267 | 42 characters over two lines | 3 | 0.76s |

`--max-words` applies to the `words` style only. `captions.py`'s default is unchanged, so burned
captions in the templates keep the cues they had. `publish_kit.py` cuts its `video.srt` for
reading by default, since YouTube's player shows it as it is (`--cue-style words` for the old
cues).

## Word cues on joined audio

Transcribe the sentence clips individually when animating on a spoken word. Whisper can put the
first word of a sentence in the preceding silence when given the joined file.

```bash
uv run --extra whisper tools/captions.py audio/phrases --engine whisper \
    --joined audio/narration.captions.json --gap-ms 250
```

Pass the same sentence clips in the same order as the audio edit. A directory is read in filename
order, so use names such as `01-intro.wav` and `02-example.wav`. `--gap-ms` is the silence between
consecutive clips and defaults to zero. Use the same silence when joining the decoded audio.

The CLI shifts each clip's word timings using decoded sample lengths before rounding to milliseconds.
This keeps the cues on the joined clock when the clips are placed end to end with the chosen gap.
The timing of a word within its clip comes from the transcriber. `--srt` and `--vtt` export the joined
timeline too. If any clip fails, the command leaves the previous joined caption file in place.
