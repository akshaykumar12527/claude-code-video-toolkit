# Reusing a finished video

Social cut-downs, transcript highlights, redubbing and NotebookLM branding. Run every tool from the toolkit root with `uv run`. Each tool also has `--help`, and the registry lists its options.

## Social Cut-downs (16:9 → 9:16 / 1:1 / 4:5)

```bash
uv run tools/cutdown.py --input out/video.mp4 --platform shorts                 # whole video, 9:16
uv run tools/cutdown.py --input out/video.mp4 -f 9:16 -f 1:1 --start 1:05 --end 1:50
uv run tools/cutdown.py --input out/video.mp4 --segment 1:05-1:50 --subtitles out/video.srt   # burned in
uv run tools/cutdown.py --input out/video.mp4 --mode crop \
    --segment 0:04-0:11 --segment 0:42-0:58@0.25                                 # highlight reel
```

Outputs land beside the input as `<name>-9x16.mp4` etc. They are quick: 15 s of a 1080p episode to 9:16
`blur` with a logo took 2.5 s on an M-series Mac. A cut-down burns subtitles in only when asked (`--subtitles`, below); a template that draws its Short
for the tall frame (`templates/howto`) burns word-lit captions in and keeps text at full size, where `blur` shows it at 56%. `blur`, `crop` and `pad` need only FFmpeg.
`--mode track` follows a single face, or a textured subject selected with `--box x,y,width,height`
in source pixels at each segment's start. Install its optional dependency with `uv sync --extra vision`.
It supports the same `--platform`, repeated `-f` and `--segment` options as other modes:

```bash
uv run tools/cutdown.py -i input.mp4 --mode track --platform shorts -f 9:16 -f 1:1 --segment 4-11 --segment 42-58
```

Tracking holds the last good position during occlusion, ambiguous multiple faces or a hard scene cut;
before a subject is found it uses `--focus` (including per-segment `@FOCUS`). Split at cuts to start
tracking a new subject. `--track-smoothing` and `--max-pan-speed` limit camera movement. Constant FPS
is required. Reruns overwrite outputs via temporary files and `os.replace`; `--dry-run` writes nothing.

- **Pick the mode by content.** `blur` (default) fits the whole frame over a blurred copy, so
  nothing is cut: right for slides and screen recordings. `crop` fills the frame by cutting the
  sides: right for talking heads and single-subject shots; `--focus 0-1` (or `@FOCUS` per
  segment) picks what to keep. `pad` is `blur` over a solid colour (`--brand` uses `bgDark`, for the subtitle plates as well).
- **A subject that crosses the frame.** Try `--mode track` first: it follows a face that is in frame when the
  segment starts. When the thing to keep is not the face (a mug set down, a laptop lid), or the subject walks in
  after the start, give the segment several focus values and the crop moves through them, evenly spaced in time:
  `--segment 6.5-14.1@0.57,0.7,0.4`. On a sit-down shot, track held the face and let the mug leave the frame as
  it was put down; the focus values kept both.
- **Fitted modes shrink text.** In 9:16 a 1080p source shows at 56% scale, so burned captions
  get small. `--zoom 1.3` trades a little of each side for size. For a vertical cut of a
  captioned Remotion video, consider re-rendering it with larger captions first.
- **Shorts and Reels cap at 3 minutes** (TikTok 10). `--platform` warns past the limit; a
  longer upload just posts as a regular video. YouTube makes any vertical or square upload ≤3 min a Short,
  so `/publish` needs no special flag.
- `--overlay frame.png` lays a full-frame PNG (with transparency) on top, e.g. a branded header
  band made with Ideogram or by hand.
- **A mark in the corner.** `--logo mark.png` sets a PNG with transparency in one corner of every
  output, scaled to `--logo-height` (output pixels, 96 by default) and `--logo-inset` from both
  edges. `--logo-corner` moves it where the footage itself already shows something in that corner.
  It goes on last, over `--overlay` as well. Unlike `--overlay` it fades in and out, and it does
  not have to stand for the whole video: `--logo-window 0-48`, repeatable, says when it is on
  screen. Windows that overlap or touch count as one. Those times are in the finished cut-down, not in the source, so a window still means
  what it says after `--segment` has joined several ranges. Take the mark down before the video's
  own sign-off, where a second one would sit on top of the first.
- **Subtitles burned in.** Feeds play without sound, so a cut-down needs its words in the picture.
  `--subtitles video.srt` (or `.vtt`) takes the subtitle file of the source video and burns it in,
  each line on a rounded plate of its own. Unlike a logo window, its times are the source's: every
  cue follows the cuts, so one file serves any `--segment` selection, and a cue that a cut runs
  through shows for the part that is kept. The text is wrapped again for the frame, by width, on up
  to four lines, at `--subtitle-size 48` output pixels. A cue with more words than four lines hold
  (a sentence or a paragraph from another tool) is shown in parts, one after another; when a single
  word is wider than the frame, the whole cut-down is set smaller. A warning says so either way. In 9:16 the plates stand a fifth of the
  height above the bottom edge, clear of the app's own caption and buttons; `--subtitle-bottom`
  moves them. `--subtitle-font` takes a TTF or OTF file (a bold system sans by default, which has Latin, Greek
  and Cyrillic: name a font for any other script or for emoji, or they come out as empty boxes), and
  `--brand name` sets the plate in the brand's `bgDark`, the colour pad mode takes, with white text, or the
  brand's `textDark` where the ground is light. `--subtitle-color` and `--subtitle-plate` set either by hand
  and win over the brand; text that is hard to read on its plate (under 3 to 1) is warned about. The logo goes over the
  plates. This is drawn with Pillow and laid on as one input, so it needs neither the `subtitles`
  nor the `ass` filter, which many ffmpeg builds leave out. For karaoke captions inside a Remotion
  video, see `docs/captions.md` instead.

## Transcript highlights

`highlights.py` selects complete sentences, keeps the last repeated take (`--keep first` overrides),
and shortens long pauses. It runs by default and overwrites its output. Use `--dry-run` to review
the JSON plan without writes. `--transcript` must cover the **whole source video timeline**;
per-scene captions are relative to their audio file and cannot be passed without offsetting them.
`--transcribe` uses the existing optional Whisper extra locally and may download model weights.

```bash
uv run tools/highlights.py --video input.mp4 --transcript words.json --seconds 45 --keyword launch --output highlights.mp4 --save-plan edit.json
```

The plan's `cutdownArgs` array contains repeated `--segment START-END` arguments. Pass them to
`cutdown.py --input input.mp4 --platform shorts` to crop the selected ranges directly from the
original video. Review the selection before publishing; keyword ranking is a first editing pass.

## Redub Sync Mode

```bash
uv run tools/redub.py --input video.mp4 --voice-id VOICE_ID --sync --output dubbed.mp4
```

The `--sync` flag enables word-level time remapping, essential when TTS voice pacing differs from original. Without it, audio can drift 3-4+ seconds by the end.

**How it works:** Scribe transcribes original → TTS generates new audio with timestamps → segment mapping (15 words/segment) → FFmpeg variable speed per segment.

## NotebookLM Branding

Post-processes NotebookLM videos with custom branding. Solves the problem where redubbed TTS audio extends beyond the safe visual trim point.

```bash
uv run tools/notebooklm_brand.py \
    --input video_synced.mp4 \
    --logo assets/logo.png \
    --url "mysite.com" \
    --output video_final.mp4
```

Trims NotebookLM visuals, keeps full audio, bridges with freeze frame, adds branded outro.
