# A film over several sessions

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

A film with a character in it is not finished in one sitting, and no session should try. What has worked, on two
films so far, is a run of separate sessions with a person's notes between them, each session started from a
prompt the session before it wrote. It has been run with Claude Fable 5.2 in Claude Code; other models are
untested.

1. **A brief starts the first session.** The person brings it: the idea, the script or the lines, the tone, the
   length. It can be written anywhere (the trailer's was worked out with another assistant, outside the
   toolkit, and pasted in). It also settles what the agent may not decide alone: the scope, the voice and
   whether new audio may be bought, whether anything is uploaded, and what stays off screen.
2. **A storyboard comes before any render.** The first session turns the brief into a board with one row per
   beat: the time, a frame, what happens, what is heard. The 3D frames are the stills `check` writes, so each
   costs seconds and already shows the real set, camera and character; flat scenes are a frame or a sketch of
   the scene. Under it go the questions the brief left open. The person reads the board, answers, and moves
   beats about while a change is still a line in a spec. This is the cheapest place to be wrong: the same
   change after the render is an hour.
3. **Then the build runs without supervision** for a few hours, and the agent writes every choice the brief and
   the board left open, with its reason, in a decisions file in the project.
4. **The session ends with three things.** The rendered film with its checks run and anything that failed said
   plainly; the decisions file; and a prompt for the next session, saved in the project and copied to the
   clipboard.
5. **The prompt is the bridge.** A new session has none of the old conversation, and should not need it. The
   prompt names the files to read and in what order, the render to keep, and the rules that still hold, and
   leaves a gap for the person's notes. It is short because the state lives in the files it points to.
6. **The person watches, then pastes.** They watch and listen to the film, write what they saw in their own
   words ("I seem to be carrying a candle", "the pacing in the middle worries me"), paste that into the gap and
   start a fresh session with it. A note can be loose: finding what "the alignment is out" means, by tiling the
   frames and looking, is the agent's job.
7. **Each revision keeps the last.** Before anything changes, the renders, clips, specs and source of the cut
   being revised are copied aside, so two cuts can be compared and a revision that went wrong costs nothing.
8. **What a revision teaches goes into the rig.** A fault seen in a film (a mug held like a candle, a hand through
   a table) is fixed in `lib/blender`, proven on two bodies, given a check, and written into this page and the
   `blender` skill before the film is rendered again, as in
   [Refining a rig](characters.md#refining-a-rig-one-spec-two-bodies). The next film starts with it.

**What a session checks before it hands over.** The agent does not judge the film by eye alone, and it cannot
hear it at all, so each kind of fault has a measure:

| Where | What is measured |
|---|---|
| `blender_render.py check`, before a frame is rendered | every camera (subject in frame, nothing in the way), and the body: a hand inside the body, a limb through furniture, a sliding foot, a missed touch, a jump in one frame, a stretched cuff, a carried thing tipped or through a table |
| `blender_render.py render` | flicker, read from still points in the finished frames |
| `qc.py --render` | loudness, a missing or silent track, black gaps, stretches where nothing moves, motion that stops dead |
| `qc.py --layout` | text off the canvas, low contrast, type too small for a phone |
| `sync_check.py --cues` | each sound against the movement it belongs to, within 0.1 s |
| Reading the frames | the render tiled every few seconds and looked at, and a shot tiled frame by frame where a check or a note points |
| A blind retelling | what a reader who has not seen the brief says is on the contact sheet, set against the storyboard row by row (below) |

A check that fails and cannot be fixed in the session is not hidden: it is named in the report and the decisions
file with its number, and the agent can carry it into the next prompt as a suggested note, beside the gap for the
person's own. What no check covers is taste and sound: whether the music suits it, whether a line lands, whether
it is too long. Those are what the person's notes are for.

**A second reader who has not seen the brief.** `check` measures what is physically wrong. It does not know
what a shot was for: that the mug should be in view when the line mentions it, that a shot was meant to look up
at the character, that the laptop opens before the sip. The agent that wrote the spec is a poor judge of that,
because it reads the board into the picture. A benchmark of coding agents building multi-shot scenes in Blender
found the same: agents that inspected their own renders and said they matched made camera-angle errors as often
as those that made no such claim ([VibePrevisBench](https://arxiv.org/abs/2611.15789), 2026). Its judge retells
the clip before it is shown the brief, and this borrows that step:

1. Give a fresh reader frames and nothing else: no brief, no board, no spec, no shot names. In Claude Code
   that is a subagent started with only an image path. Before the render, use the stills in `out/stills/`
   copied to numbered names, not `contact_sheet.png`: the sheet prints each shot's name ("K4_sit (wide)"), the
   file names carry it too, and the name gives the intent away. After the render, tile the film evenly,
   `uv run tools/contact_sheet.py out/film.mp4 --count 18`, so each shot has several frames: one still shows
   a pose, and a row such as "sit, pull in, set the mug down" is three actions.
2. Ask it to retell what it sees in time order: who is where, what each person does, what they hold, where the
   camera is (near or far, above, level or below), and anything it can't make out, said as "unclear".
3. Set the retelling against the storyboard one row at a time, and mark each row seen, partly seen or not seen.
   A row is seen only if the retelling named it unprompted.
4. A row that is not seen is a fault to fix in the spec, or a question for the person if the board asks for
   something the shot can't show. Write the rows that failed into the decisions file.

Do it after `check` passes and before the render, when a fix is still a line in the spec, and again on the
finished film. It costs one short model call and no Blender time.

Tried once, on the finished kitchen opening of the toolkit's trailer (27 s, seven storyboard rows, 18 frames
at one every 1.5 s): the reader named four rows in full and three in part, and none was missing. The parts it
missed were smaller than the sampling: a chair pulled in, a blink, and a push in to the screen that read as two
shots. It also said, unasked, that the character's hair looked lighter in the closeup than in the wide shots.
That film had already been revised twice with its author's notes, so this shows the retelling agrees with a
film that is right, not yet that it catches one that is wrong. What it catches on the next film goes here.

Tried a second time, on a cut nobody had revised: a 44 s vertical version of the same trailer, cropped from the
16:9 clips, with four storyboard rows. This time it caught three things, and all three were fixed before anyone
watched the cut:

- **A character who was never introduced.** The film ends on a close shot of a small computer typing. The reader
  wrote that the arms in front of its screen were "unexplained" and that it was "unclear whose they are". In the
  16:9 film a wide two-shot sets the computer on the counter behind the man. The vertical crop had cut it out
  of every earlier shot, and its author, who knew it was there, had not seen that. The two-shot went back in,
  with the crop moved until both are in frame.
- **An end card that named no destination.** The card said to watch the full trailer "on the channel". The
  reader pointed out that no channel was named, so the step only worked for someone already there. The handle
  was added.
- **Small type.** It called the repository address faint and small for a phone; the layout check had passed it
  (it was over the minimum). It was made larger.

What it did not see was again smaller than the sampling, with one exception worth knowing: it described the man
as standing when he had sat down, because the chair is outside a 9:16 crop of that shot. A crop can remove the
thing that tells the viewer what an action is. Two spoken lines and the lid closing fell between frames; 18
frames over 44 s is one every 2.5 s, so for a cut with shots under 2 s raise `--count` until each shot has a
frame.

It also listed things that were meant (a title card with only its word on it for a third of a second, a heading
set at a tilt). Read those as questions, and answer each from the storyboard, not from memory of what was
intended.

A prompt of this kind, as one session left it for the next:

```text
Revise "<film>" (projects/<film>) from my notes on revision 2.

Read in order: the status file, the playbook, then in the project DECISIONS.md ("Revision 2" at the end).
Revision 2 is out/<film>.mp4; keep it (copy renders, clips, specs and source to audition/v2 before changing
anything).

My notes on revision 2 (what I heard and saw):
<PASTE NOTES HERE>

Rules as before: local commits only; every choice I have not settled goes in DECISIONS.md under "Revision 3";
any change to lib/blender is run on two characters, gets a check or a test, and goes into the docs; run every
check and say plainly what did not meet it. I may not be available during the run.
```

Fresh sessions are deliberate. A revision fills a long conversation with frames and logs, and a session that
starts from the files reads what is true now, not what was tried three hours ago. Two to four sessions took each
film from a brief to a cut its author would publish.

## Build once, render from the saved scene

Learned on a three minute film with 37 shots (23 December 2026).

- **`check` saves the whole film.** `out/scene.blend` holds every shot, with its cameras on timeline markers, whichever shots
  `--shots` asked for. Render the frames from that file. Compiling again for each shot repeats the slowest step.
- **The contact check is what takes the time.** It steps through every frame. For 5,874 frames with a fitted character it took
  about 40 minutes with three builds running at once on an M4. A sampled stack showed most
  of it in the contact test.
- **`checks.json` covers shots you didn't ask for.** A spec that places a shot only to keep the timing can fail on that shot. Read
  which shot has `"passed": false` before changing anything.
- **Split the work by what is seen.** A small picture in the corner of a slide can stay in EEVEE on the laptop at about a frame a
  second. Send the shots that fill the screen to [a rented GPU](../blender-cloud-studio.md).
