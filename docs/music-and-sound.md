# Music and sound effects

Music with ACE-Step, choosing between takes, mixing a bed under speech, and finding stock sound effects. Run every tool from the toolkit root with `uv run`. Each tool also has `--help`, and the registry lists its options.

## AI Music Generation (ACE-Step 1.5)

Music runs on your own endpoint: `music_gen.py` uses Modal when `MODAL_MUSIC_GEN_ENDPOINT_URL` is in `.env` (XL
Turbo 4B on ACE-Step-1.5 v0.1.8, about $0.01-0.03 a take), then RunPod (2B turbo); with neither it stops and gives
the setup command. Agent video jobs pick the same endpoint (`video_job.py`). The ACE-Step 1.5 weights and code are MIT, so commercial use of the music is free: you pay only for the GPU time. A take can
still sound like an existing song, so listen before publishing.

ACE Music's own app and MCP server are not an alternative: on the Free plan its MCP offers only the ACE Music v1
models (not ACE-Step 1.5), with no downloads and no commercial use (checked 2026-11-26).

```bash
# Background music (on your Modal endpoint: `uv run tools/modal_setup.py music_gen`)
uv run tools/music_gen.py --prompt "Upbeat tech corporate" --duration 60 --bpm 128 --key "G Major" --output music.mp3

# Generate 4 variations (bg_1.mp3 ... bg_4.mp3), then recommend one against the video
uv run tools/music_gen.py --prompt "Subtle corporate tech" --duration 60 --variations 4 --output bg.mp3
uv run tools/pick_music.py bg_*.mp3 --target 58 --cuts 12,31,50 --under voice --fade-out 1.5 --pick bg.mp3

# Fast mode (disable thinking)
uv run tools/music_gen.py --no-thinking --prompt "Quick draft" --duration 30 --output draft.mp3

# Scene presets for video production
uv run tools/music_gen.py --preset corporate-bg --duration 60 --output bg.mp3
uv run tools/music_gen.py --preset tension --duration 20 --output problem.mp3
uv run tools/music_gen.py --preset cta --brand digital-samba --output cta.mp3

# Song with vocals and lyrics (use structure tags for sections)
uv run tools/music_gen.py \
  --prompt "Indie pop anthem, male vocal, bright guitar, studio polish" \
  --lyrics "[Verse]\nWalking through the morning light\nCoffee in my hand feels right\n\n[Chorus - anthemic]\nWE KEEP MOVING FORWARD\nThrough the noise and doubt\n\n[Outro - fade]\n(Moving forward...)" \
  --duration 60 --bpm 128 --key "G Major" --output song.mp3

# Cover / style transfer
uv run tools/music_gen.py --cover --reference theme.mp3 --prompt "Jazz piano version" --output cover.mp3
# A tune sung to its own melody: render the melody (a guide track) and cover it with lyrics, tempo, key, metre
uv run tools/music_gen.py --cover --input guide.wav --lyrics "$(cat lyrics.txt)" --prompt "Warm male vocal, piano" \
  --bpm 108 --key "G Major" --time-sig 3 --cover-strength 0.6 --variations 4 --output song.mp3

# Stem extraction
uv run tools/music_gen.py --extract vocals --input mixed.mp3 --output vocals.mp3

# Fall back to self-hosted
uv run tools/music_gen.py --cloud modal --prompt "Background music" --duration 60 --output bg.mp3

# List presets
uv run tools/music_gen.py --list-presets
```

**A cover re-performs its recording.** ACE-Step 1.5 takes the recording as the song to cover (`src_audio`); sent as
a style reference only, every cover failed with "Task 'cover' requires source audio" (fixed in both endpoints:
redeploy with `uv run tools/modal_setup.py music_gen`, and stop the app's warm containers with `modal container
stop -y <id>`, or the old code answers until they go idle). A prompt alone does not sing a known tune: it sings
the lyrics to a melody of its own. To keep a tune (a public domain carol), render its melody as a guide track and
cover that with `--lyrics`, `--bpm`, `--key` and `--time-sig`.

**A song in a cloned voice** (tested December 2026, not a toolkit tool yet). Singing voice conversion (Seed-VC,
GPL-3.0, run in its own Modal container) re-voices a sung vocal with the timbre of a speaking clip. Two ways were
tried. Text mode is quick and sings a melody of its own, which suits a song nobody knows. A tune everyone knows
needs the second way, a cover of a guide.

A song with its own melody:

1. Generate the vocal **a cappella** in text mode (prompt: one solo voice, unaccompanied, dry, slow and clear
   diction), several variations, and keep the take Whisper understands best.
2. Convert that take with `--f0-condition`, and choose `--semi-tone-shift` to land the voice in the speaker's range.
3. Generate the backing as an instrumental cover of the chosen vocal, so they share its phrasing, and check the key
   with chroma before mixing.

A tune everyone knows (three carols, measured against their written melodies): text-mode takes were on the tune's
note 30% of the time, which is chance. What held the tune:

1. **Make a guide that carries the tune.** Render the melody as piano, or as a sung guide (each word from a system
   speech voice, stretched to its notes and set on their pitch with Praat).
2. **Cover the guide** with an a cappella prompt and the lyrics. A piano guide at strength 0.7 kept one tune well
   (94% of sung frames on the note, 55 of 56 words). For the other two the piano guide lost words as it gained the
   tune, so they were covers of the sung guide at 0.8: the words and the timing come out right and the notes wander.
3. **Convert the best takes to the clone**, several passes each. The words kept vary from pass to pass (the same
   input gave 15, 53 and 59 of 60), so transcribe every pass and keep the best.
4. **Set the pitch after the conversion, if the notes wander.** Praat overlap-add on the converted voice, each sung
   frame moved to the guide's note with half the singer's vibrato kept. Setting the pitch before the conversion gave
   octave slips and lost endings, because Praat mistracks ACE-Step vocals; on the clean converted voice it gave
   none. A second conversion after the pitch setting made the tune cleaner and cost words every time (38 down to 29
   of 40). Notes moved a long way can sound tuned, so a person listens before it is used.
5. **Backing and mix** as above: an instrumental cover of the finished vocal at 0.5, the key checked.

A long last note comes from a guide whose last note is long and has piano in it; a sung-only guide ends short, and
a short ending stretched afterwards can sound static.

**Seed-VC's `--semi-tone-shift` is literal.** An earlier version of this page said the output came out an octave
above the source. That was the pitch tracker: a plain autocorrelation or Praat tracker reads many frames of an
ACE-Step vocal an octave or a twelfth low, so the source looked lower than it was. Checked again by comparing
source and output at the same moments: the commonest interval was the shift asked for (0 at shift 0, -12 at shift
-12), and the same take converted at two shifts differed by exactly their difference. So measure the source's
range with care (look at where its harmonics sit, not at one tracker's number), then choose the shift that lands it
in the speaker's range: -5 to -12 for the takes here, whose singers sat high.

What didn't: a vocal separated from a full mix (ACE-Step's `--extract vocals`) lost its consonants in conversion,
at any shift ("We went to a merry little village"). Transcribe every converted take before anyone listens.

**Choosing between takes:** `pick_music.py` measures, it can't listen. It rules out a take shorter than the video,
clipping, or with a gap mid-track, then prefers a calm bed under narration or text, some movement, a clean ending
(or one the video's own `--fade-out` covers) and a note or level change on the act cuts, and says why against the
runner-up. An agent with nobody to ask takes its pick and records the reasons.

**Set a bed's volume by its loudness, not by the number another bed used.** Four takes made on the Modal endpoint
in December 2026 measured -11.9 to -13.1 LUFS; an older bed measured -18.4. At the same `volume` the new take would
sit 6 dB louder under the voice. Measure the take (`ffmpeg -i take.mp3 -af ebur128 -f null -`) and scale the volume
so it lands about 11 dB under narration levelled to -16.5 LUFS (0.18 for those takes, 0.35 for the older bed).

**Times and cost of a take, measured (December 2026, Modal, XL Turbo):** 200 seconds of music took 49 s on a cold
container, then 14 to 15 s a take. Four takes and one more call cost $0.068 for the hour on the bill, idle time
included.

**Checking a bed for a voice.** `--extract vocals` regenerates a stem rather than separating one: on a take made
with "no vocals" it came back about as loud as the whole mix, so it is no evidence either way. A transcript is a
better quick screen (Whisper heard three stray words at a no-speech probability of 0.45 on an instrumental take,
which is noise), and listening is the real check.

**With a person, choose against the picture.** A take that sounds best alone may not be the one that sits best
under the video, and clean takes often tie on the measures. The picture doesn't depend on the music, so one render
serves every take: `audition.py` mixes each in with ffmpeg in seconds, at the composition's level and fades, and
normalised to -14 LUFS. Show its measured pick first, then ask the user to watch every render and choose.

```bash
# a narrated video: render once with the music file moved aside (the templates skip it), then
uv run tools/audition.py --video out/video.nomusic.mp4 --music public/audio/bg_*.mp3 --volume 0.15 --fade-out 1.5 \
    --recommend --cuts 12,31,50 --under voice                  # -> out/audition/video.bg_1.mp4 ...
# music only (the render's audio is the old bed): --drop-audio
```

8 scene presets: `corporate-bg`, `upbeat-tech`, `ambient`, `dramatic`, `tension`, `hopeful`, `cta`, `lofi`. See `.claude/skills/acestep/` for prompt engineering patterns and video production integration guide.

`addmusic.py --duck` lowers an existing music bed while speech is active and lets it recover in
pauses. Omit `--duck` for a fixed level. `--speech narration.wav` replaces the video's audio with
isolated narration; otherwise the video's audio controls ducking. Music loops to the video length.

```bash
uv run tools/addmusic.py -i input.mp4 -m music.wav --duck --events effects.json -o mixed.mp4
uv run tools/qc.py --render mixed.mp4 --fix
uv run tools/qc.py --render mixed.loudnorm.mp4
```

Effects use `[{"path":"chime.wav","atSeconds":1.5,"gain":0.5}]`, with paths relative to the JSON
(generate them with `sfx.py` or find a recording with `sfx_search.py`).
Attack/release controls (`--duck-attack`, `--duck-release`) use milliseconds. The peak limiter does
not set integrated loudness; use QC's normalized output for the -14 LUFS delivery target. Reruns
replace completed outputs atomically. `--dry-run` performs no writes or API calls.

## Stock Sound Effects (Openverse)

`sfx.py` generates a sound with ElevenLabs; `sfx_search.py` finds a real recording on Freesound through the
Openverse API. It's free and needs no key (20 requests/minute, 200/day).

```bash
uv run tools/sfx_search.py --query "camera shutter" --max-duration 3   # list matches
uv run tools/sfx_search.py --query "whoosh" --output public/audio/whoosh.mp3   # top match
uv run tools/sfx_search.py --id ID --output public/audio/whoosh.mp3    # one from the list
```

- **Licenses:** only `cc0,by` by default, the two that allow commercial use with no share-alike. `--license` widens
  it, and an `nc` or `nd` download prints a warning.
- **Credit CC BY sounds in the video.** Every download leaves a `<name>.attribution.txt` with the credit line.
- Don't filter on `category=sound_effect`: Openverse leaves `category` empty on Freesound records, so it returns
  nothing. The tool filters on `source=freesound` instead.
- Files are Freesound's HQ MP3 previews, fine for a mix. Search in English.
- Openverse copies licence data from Freesound and doesn't guarantee it: before commercial use, open the source
  link in the credit file and confirm the licence there.
