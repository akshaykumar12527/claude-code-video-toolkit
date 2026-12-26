# QC before and after a render

What `qc.py` checks in a project and in a render, and how to place a sound effect on a generated movement. Run every tool from the toolkit root with `uv run`. Each tool also has `--help`, and the registry lists its options.

## Pre-render QC (before every render)

```bash
uv run tools/qc.py --project projects/my-video                       # assets, timing, pacing, loudness
uv run tools/qc.py --project projects/my-video --render projects/my-video/out/video.mp4
uv run tools/qc.py --project projects/my-video --fix                 # normalise scene VO loudness (a line under 3 s gets one gain)
uv run tools/qc.py --render projects/my-video/out/video.mp4 --fix    # writes video.loudnorm.mp4
```

Exit 1 on errors (narration cut off, a missing asset the template doesn't guard), so it can
gate a render. **Loudness is the check nothing else does:** the templates mix VO + music
without normalising, and renders land well under YouTube's -14 LUFS, which YouTube turns
*down* when too loud but never *up* when too quiet. Scene VO targets -16 LUFS (headroom for
music); the render targets -14 LUFS / -1 dBTP. Optional keys (`backgroundMusicFile`,
`chimeFile`, `screenshotFile`, `voiceoverFile`) are warnings, not errors: the templates skip
them with `getStaticFiles()`, so the render succeeds silently without them.

`--fix` uses two-pass FFmpeg normalisation for finished renders and copies the video stream.
It starts with a -2 dBTP limiter target to make room for peaks introduced by AAC encoding.
QC measures the encoded audio and retries with more headroom if the true peak is above -1 dBTP.
It returns exit 1 if it cannot verify a safe output. The JSON `render` entry describes the
verified file and `source_render` records the input measurement.

**A render that will not reach -14.** `--fix` raises a render by one gain and stops where the true peak would pass
the ceiling, so a mix whose voice already peaks near it stays quiet. A cloned voice levelled to -16 LUFS peaked at
-1.5 dBFS, and the film built on it landed at -15.3 LUFS: every further decibel had to come off the voice's peaks
with a limiter (4 dB of gain gave -15.3, 6.5 dB gave -14.4). FFmpeg's one-pass `loudnorm` landed in the same place
and rides the gain through the film as well. Choose with the person whose voice it is: leave it a decibel under,
which YouTube plays as it is, or limit harder and have them listen. To see it coming, compare a voice file's
loudness with its peak before the build: a gap near 14 dB leaves no room.

Projects without a template can run the same `--project` check. It looks for narration in the
project root, `audio/`, `public/audio/`, `narration/` and their scene or phrase folders. A sibling
`.txt` supplies the script for the pace check. It checks word order and ranges in `.captions.json`,
event times in Manim `.events.json` and `sync-cues.json`, and segment times in toolkit `timeline.json`
files. The report explains when it lacks a template, matching audio, or a timing format it understands.

**`--render` also watches the picture** (a few seconds even for a 4-minute render; `--skip-frames` to
skip):
- **Still stretches:** more than 3s (`--max-still`) where nothing on screen changes. The comparison is per
  tile, so a moving cursor or a talking-head PiP counts as change. The last 3s may hold.
- **Black gaps:** black for 0.5s or more mid-video, usually a gap between sequences or media that didn't load.
- **Motion that stops dead:** part of the frame moving for 3s or more, then frozen for 2s or more while the rest of the
  video goes on. Usually an image-to-video clip that ran out and held its last frame; lengthen it with `tools/ltx_extend.py`
  rather than holding or looping it. The whole-frame still check misses it because something else is always moving.
  **One long stretch may be several short holds.** The check reads twelve regions of the frame and joins holds that
  overlap in time into one warning, naming every region. A slide beside a talking circle, where a new line arrived
  every second, was reported as "13.8s" over six regions; its longest real hold was 1.9s. Before changing the picture,
  look at the stretch a frame a second and time the longest gap between two changes anywhere outside the part that
  keeps moving.
- **Empty first frame:** background only. A warning on vertical and square renders, whose frame 0 is
  the Shorts/Reels cover, and info on landscape renders, which get a custom thumbnail.
- **Audio:** a missing or silent audio track is an error. `--allow-silent` makes it info, for a deliverable that is
  silent on purpose; the picture checks still run.

**On a short vertical or square render it also measures the opening** (3 minutes or less, the length YouTube
treats as a Short), because a viewer in a feed stays or swipes on the first seconds. One line of numbers, and a
warning when:
- nothing on screen moves in the first 2 s;
- the first shot runs over 5 s before the picture changes (a move inside the shot or new text is not counted);
- the first sound comes later than 1 s, or the first 2 s are 10 dB or more under the video as a whole.

`--layout` adds a warning when a vertical composition has no text on screen in its first 2 s. A slow, quiet
opening can be the point; the check makes it a choice. Speech is not detected: it hears sound, not words.

Still stretches are warnings, not defects: a hold the narration needs is fine, but give it a next action
(see `.claude/skills/remotion/motion-craft.md`).

**`--layout` measures the text itself** (Remotion projects; needs Node, `playwright/` installed and Chrome or
Playwright's Chromium). It bundles the project, opens it in a browser, seeks a frame a second with Remotion's own
hooks and reports, as warnings:
- text off the canvas or clipped by its own box, held across two samples (entrances and exits pass through);
- contrast under WCAG AA at the size the text is shown, grouped by colour pair, with a passing colour suggested;
- text that never reaches 2.6% of the short side (28px at 1080p), the smallest a phone viewer reads.
- text that runs into other text and stays there for two samples: a line under a list landing on its last row,
  as episode 7 of the how-to series had (a still found it; `--layout` did not check for it then). The template's
  words are separate elements, so the words that collide are joined into one finding. A text that wraps over two
  lines has one box round both and is left out of this check. A line's box is cut to 1.2 times its font size
  first: a CJK font such as PingFang SC measures 1.4, room above and below its glyphs that would read as an overlap
  in a table set at line-height 1. A collision is followed through a camera push, which moves every box a pixel or
  two between samples.

When it finds nothing it says what it measured (`120 samples of Episode, 1300 texts measured: nothing off the
canvas, ...`), so a clean run reads as a run.

What it does not see: text over a picture or a waveform (only text is measured), a title crowding the row under it
without touching, a word said wrong. Take stills of every scene as well.

Text under `data-qc="product"` is the product's own UI (Stage marks its browser window; mark a hand-built phone or
tablet mockup the same way). It's reported separately, as info, without the overflow check, since the camera crops
it on purpose: the video can't fix the product's colours, but it's worth knowing where the UI is hard to read.
`data-qc-ignore` skips an element. About 10s to bundle, then ~0.15s a sample.

## Sound effects on generated movement

A sound laid over a generated clip (a sneeze over an LTX face, a thud when a jacket lands) is placed at a frame by
hand, and is easily half a second off the movement. Place it by measurement, then check the render:

```bash
# before rendering: where in the clip should the sound start? (its loudest moment meets the movement)
uv run tools/sync_check.py --clip public/people/theo-sneeze.mp4 --sfx public/audio/sfx/sneeze.mp3 --window 2.5:4.5
uv run tools/sync_check.py --clip public/people/theo-desk.mp4 --sfx public/audio/sfx/thump.mp3 --kind impact --window 1.5:3.8

# after rendering, before presenting: every cue in one go (exit 1 if any is off by more than 0.1 s)
uv run tools/sync_check.py --video out/video.mp4 --cues sync-cues.json
```

`--kind peak` (default) puts the sound on the biggest movement: a sneeze, a laugh. `--kind impact` puts it where a
movement stops: a landing, a stamp. `--kind onset` puts it where a sustained movement starts (a badge lifted
slowly), which has no single spike for `peak` to find. A hit that sets off something bigger (a clap that knocks a
shape up, a light that comes on) is `peak`: as `impact` it reads up to 0.36 s late, on whatever it set off. Something picked up (chalk off a table, a cup raised) is
`onset` too: measured as `impact`, a chalk tap read 0.37 s early, because the check found the hand settling
after the lift. Give a `--window` around the action: an extended clip's seam
or a later gesture can be bigger than the one the sound is for. Keep the cues in the project's `sync-cues.json`
(`{name, sfx, at, region, kind, window}`, times in the render, regions as `w:h:x:y`; sound paths relative to the
cue file or the toolkit root) so the check re-runs on every render. Keep the window clear of the shot's dissolve and
any text that animates in near the movement.

For a walk made in 3D there is no need to look for the movement: read it from the rig. Take the ankle bones on every
frame, and call it a landing when a foot that was moving faster than about 0.9 m a second drops under about 0.36 (30 and
12 mm a frame at 30 fps). That gave 11 landings, left and right in turn, for one ten second stroll. Treat the numbers as
a start, and check the count and the left and right order on another walk. Cut single steps out of a recording and put one on each, a
different one each time, a little quieter for the last two. Keep the camera's distance in mind: steps seven metres away
belong under the birds, not over them. The person who asked for it has to listen, since levels and timing can be
measured and taste cannot.
