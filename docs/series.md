# Running a series across sessions

A one-off video lives in one project. A series (a channel's episodes) needs more: a look every episode
shares, characters and places that come back, and approvals that span weeks. This is the shape that worked
for Ireland in the Telling (2026-11), written so another series can copy it.

For a series with a shared 3D set, see [cloud setup and checking a diagram against the spoken cue](unreal/discoveries/short-series.md).

## A hub folder per series

`projects/<series>/` holds what every episode shares; each episode's video is an ordinary toolkit project
(`projects/<series-prefix>-<episode>/`, with `project.json` naming the series), so `/video`, `qc.py` and
`/publish` work unchanged.

| In the hub | What |
|------------|------|
| `CLAUDE.md` | start here: what the series is, the rules, the pipeline, what's where |
| `series.json` | the state: channel, people, stages, characters, episodes, approvals, open questions, sessions |
| `series.py` | `status` (a one-screen dashboard), `check` (files on disk against the state), `stage`, `approve`, `log` |
| `BIBLE.md` | the series bible (below) |
| `characters/<id>/` | a character's description, the artist's originals in `art/` (never edited), derived files in `work/` |
| `sets/`, `props/` | the shared library |
| `episodes/<id>/` | the script, the brief, review notes |
| `DECISIONS.md` | what was decided, when and by whom |

Change state only through the script, and start every session with `status`. A fresh session then knows
where everything stands in one command.

## Approvals stay with people

Some decisions are people's: approving the bible, a character, an episode brief, the final cut, and making a
video public. The state records each one with who gave it and when, and the script refuses to move an episode
into a stage whose approval is missing (animation waits for approved characters, release waits for the final
cut). Record an approval only when the person has said it in words. Uploads stay private for review.

## The series bible

Write the bible before the first episode, and approve it, because every episode inherits it:

- **Look:** style frames (six to ten), palette, light, how characters are drawn, the set vocabulary.
- **Motion:** how the camera moves and how characters act; a ten-second motion test in the real pipeline.
- **Cast rules:** each character's recurring features (the ones to keep in every shot), from their sheet.
- **Sound:** the narration voice (picked by ear), the music's mood, how loud it sits under the voice.
- **Structure:** episode length, the opening and closing, titles, captions, chapters.
- **Words:** tone of the narration and of titles and descriptions (all through `copy_lint.py`).

The channel art is a good first draft of the bible: it already chose a palette, a type and a feel.

## Build a library, not everything per episode

Characters and places recur, so make each once, get it approved, and reuse it; per episode, make only what
that story needs (a ship, a flood, a landing). Each episode then costs less than the one before. With Blender,
the library is the cast JSON (`kits/<name>/cast/`), sets and imported props; see `docs/blender.md`.

## Per episode

script (the writer) -> brief (scenes with word budgets, characters, animation route, voice, music, cost; the
owner approves) -> art (approved per character) -> narration -> assembly -> animation -> captions -> checks
(`qc.py --render --layout`, `sync_check.py`, a contact sheet) -> private upload -> final cut (owner) -> public
(owner) -> stats (`youtube_stats.py`).

Pilot the whole pipeline on the first sixty seconds of episode one before building the rest of it.

## A first pass with several agents

An episode's first pass (sources, script, boards, a test shot, an animatic) has parts that do not wait on each
other, so one session can lead while others work. It costs several times the tokens of one session. It is
worth it when the brief is rich and the parts are independent. For a short video with one script and one
render, work alone.

Tried once, on the first episode of the series above (2026-11): seven agents over about three hours beside the
lead. Research took three jobs. A Blender shot agent ran longest, at 400,000 tokens. There were two script
readers, a storyboard painter (three rounds), a cut reviewer, and one agent sent to a tool that was not
installed. Paid services came to under $2 and 4,600 characters of speech. What it taught:

- **The lead keeps the story and the decisions.** It writes the script itself, reads every review, and is the
  only one that changes shared state or talks to the owner. Each agent gets one job, the files to read, the
  files it owns, and what to report.
- **Approvals do not move.** Every brief says the agent approves nothing, uploads nothing and spends nothing
  above a stated cap.
- **Sources before script.** A research agent reads the brief's sources and writes notes in which every
  statement carries a section or page it read in that session, nothing from memory. Ask it to check the
  brief's own claims one by one. Ours found that a place the brief credited to a paper was not in that paper,
  and that a cited section range was too short.
- **Three readers for a draft, each kept from the others.** The research agent checks every spoken line
  against its notes (supported, invented, mixes two tellings, wrong). A fresh agent reads the draft as
  something heard once, at speaking pace, and counts words per scene. A third is told to argue against the
  draft's boldest idea and not to open the other reviews. The fresh reader caught what the author could not:
  the lead character said nothing for three and a half minutes. The same kind of reader works on pictures: see
  the blind retelling in [A film over several sessions](blender/film-over-sessions.md).
- **Reviews before boards.** The storyboard paintings were started from draft 1 to save time, and the reviews
  then added four beats and changed two scenes. Lock the shot list after the reviews, then paint.
- **One agent owns each scarce thing.** One Blender, one render at a time: give it to a single agent and tell
  the others not to touch it.
- **The owner's standing rules go into every brief twice:** as a hard rule, and as a check the agent must
  report on ("no farmed land in frame: looked at on every sheet"). Send a new note from the owner on to every
  running agent the moment it arrives. A rule that lives only in a decisions file gets missed.
- **Check a tool is there before handing work to it.** A review sent to a second model's command line came
  back in a minute with "not installed" and nothing read.
- **Ask each agent for a progress line.** An agent that looks at every picture before it delivers any looks,
  from outside, the same as one that has stopped: no files, no message. Have each keep a one-line status file
  the lead can read, and say in the brief whether work in progress should be visible.
- **The lead says what is weakest before moving on.** At each stage, write down the thing most likely to be
  wrong with your own work, then look at the frames and files yourself. An agent's "pass" is a claim. The cut
  reviewer found three boards that broke a rule the lead had passed at thumbnail size: look at pictures at the
  size they will be watched.
- **Build the cut before the pictures exist.** The animatic script drew a card with the shot's name for any
  board or 3D shot that was missing, so the timeline, the narration and the maps were checked while the
  paintings and renders were still being made, and each arrived into a cut that already played.
- **Transcribe the scratch narration blind.** Each line is its own file. A local Whisper pass with no script
  beside it showed every word was right and that the delivery tags in brackets were not spoken. It also showed
  one line 11 dB quieter than the rest: level the lines before mixing.

### Storyboards that hold one look

For boards that have to match a style frame, edit from the frame instead of describing it. On that episode
Ideogram 4 drew a flat cartoon from one wording of the style and near-photographs from another. FLUX.2 edits
with the owner's style frame as the input picture (`tools/flux2.py --input frame.png --prompt "..."`) held the
palette and brushwork across 47 boards for about $1.30. Ideogram's own edit mode (`ideogram4.py --edit`) came
later and has not been tried for this.

- Say "a new picture in exactly the same hand-painted style as the reference image", then describe only the
  new scene. For a recurring person: "the same woman as in the reference image", then her features.
- The reference brings its content with it. Name what must go ("no boat and no sea").
- An edit takes the shape of its input: for a vertical board, crop the reference to 9:16 first.
- Period clothes: "cloak" drew modern coats. "Rough wool blankets wrapped round the shoulders and pinned at
  the chest, nothing tailored: no buttons, no collars, no pockets" fixed it.
- A rule about the land goes first in its sentence and names the ground: "dense ancient woodland covering
  all the land, right down to the rocks; no grass, no open ground; the ground bare rock, roots and dead
  leaves". "No path" and "no oars" on their own were ignored: look at every board and swap out the ones that
  fail.
- Label the cut "not final art". Generated faces drift from board to board, and a board is not a character
  design.

## Joining short films with their own closing beats

**One production observation, December 2026.** Ten separately captioned 1280 × 720 films used a 30 fps timeline. The illustration pass sampled every other frame for a stepped motion effect and FFmpeg repeated those drawings at 30 fps. Six timelines ended on odd frame counts. Each of those picture streams gained one frame. The planned total was 22,654 frames, but decoding the films gave 22,660. Using the planned durations for every chapter would put the end of the last one 200 ms early.

For a matching set of constant frame rate, H.264 and AAC exports:

1. Check codec settings, dimensions, time base and frame rate on all the parts. Use ffprobe with `-count_frames -select_streams v:0 -show_entries stream=nb_read_frames` when you need a decoded count. Compare the count to the timeline before joining.
2. Keep the approved picture streams. For the [FFmpeg concat demuxer](https://ffmpeg.org/ffmpeg-formats.html#concat), set each duration from its picture count divided by 30. Set chapter boundaries in integer frames with a time base of 1/30. Check the first presentation timestamp too. Matching durations alone do not guarantee a common origin.
3. At 48 kHz, allow 1,600 samples per output frame per channel. This edit had silence after each closing cue. Pad the shorter uncompressed mixes there and encode the assembled sound once. Investigate longer audio before trimming anything. Other frame rates can require fractional sample accounting.
4. Verify the first join and the last chapter. Check decoded picture count, sound duration, seek behaviour, chapter markers and the actual bytes of each download. Test a phone viewport as well as a desktop. A narrow navigation rule hid the project link in this trial.

**Review practice.** A single recurring example lets viewers recognise what changed. Compute the results by hand before recording. For a second run with a changed input, give editing its own state. Show the edited location, clear stale results and wait for the spoken restart before highlighting the first instruction. Sampling just the final answer missed an earlier frame showing an old result beneath new operands. Sample a changing motif halfway through its movement too. Clearing each old mark immediately before drawing its replacement can erase part of a neighbour that has already moved. Clear the old group first and then draw the entire new group.
