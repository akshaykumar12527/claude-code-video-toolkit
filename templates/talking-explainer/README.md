# talking-explainer

A 9:16 explainer narrated by the presenter on camera. One recording in, four videos out:

```
hook.mp4    the generated hook clips only (no presenter, no sound), for the presenter's own edit;
            final.mp4 has the split-screen hook (clip on top, presenter below)
main.mp4    the main scene clips only, assembled in order (no voice, no CTA), for the presenter's own edit
recording.mp4  the presenter's take as recorded, voice cleaned and at -14 LUFS
final.mp4   the finished video: split-screen hook, main clips under the voice, CTA on camera, then the brand
            end card (ident and "Follow for more", 2 dB under the CTA) (-14 LUFS)
endcard.mp4 the end card alone, for the presenter's own edit
```

Every visual is an image-to-video clip that moves from a start frame to an end frame, timed to the line
it illustrates. The storyboard comes from the recording's real timing, not from estimates, and nothing
that costs money runs until the presenter has approved what it will make.

## The workflow

| # | Step | Who | Tool | Cost |
|---|------|-----|------|------|
| 1 | Presenter picks the topic; agent drafts the script (`[Hook]`, `[Main]`, `[CTA]`, Roman Hinglish) → presenter edits and **approves** → `script.md` | agent drafts, presenter decides | | free |
| 2 | Presenter shoots the approved script (one 9:16 take) and shares the file → `recording/source.mp4` | presenter | | |
| 2½ | Audio only instead: presenter uploads the audio and a photo; the agent makes the avatar hook and CTA first (**gate: approve the avatar, or record yourself**) | presenter, agent | `avatar.py`, avatar pod | ≈ $0.45 |
| 3 | Transcribe, split into hook / main / CTA | agent | whisper `turbo`, local | free |
| 4 | **Scene list**: one line per shot (time, the words, what we see at the start, what changes by the end, the motion) | agent, or the presenter writes any scene | `storyboard.json` | free |
| 5 | **Gate 1: approve the scenes** in the studio (Approve, or a note + Regenerate per scene) | presenter | `studio.py` | |
| 6 | Start and end frames; the agent looks at every end frame and redoes broken edits | agent | `frames.py`: ChatGPT images (`codex`), Seedream + Qwen Edit as fallback | free (ChatGPT plan) |
| 7 | **Gate 2: approve the frames** (`storyboard.html`; redo one with `frames.py --only M03`) | presenter | | |
| 8 | Start the pod (README "Pod"); hook clip, then the hook preview | agent | `clips.py --only H1`, `build.py --hook` | pod time |
| 9 | **Gate 3: approve the hook** (the look and motion, before the main clips are paid for) | presenter | | |
| 10 | Main clips, then **terminate the pod** | agent | `clips.py`: Wan 2.2 first-last-frame on the pod | pod time |
| 11 | Build and QC: `hook.mp4`, `main.mp4`, `final.mp4`, loudness to -14 LUFS | agent | `build.py`, `tools/qc.py --render … --fix` | free |
| 12 | **Gate 4: approve the final video** (Final in the studio) | presenter | | |
| 13 | Publish kit: 3 covers drawn by ChatGPT images (English headline), title, caption, SEO keywords, hashtags | agent | `publish.py thumbs`, `publish/meta.json` | free |
| 14 | **Gate 5: pick a thumbnail, edit the text or leave a note** (Publish) | presenter | | |
| 15 | Export → `exports/<project>/`: the video with the cover embedded, hook, main and the cleaned recording, `thumbnail.png`, `caption.txt`, `tags.txt` | agent | `publish.py export` | free |

Frames come from ChatGPT's image model on the presenter's ChatGPT plan (`codex`, no per-image bill),
falling back to Seedream + Qwen Edit on the RunPod API (~$0.05 a shot) when it fails. Clips, about 75% of the old cost, run on a GPU pod the agent starts at the clips and terminates
after: ~5 min of model download (38 GB) and ~35 min of clips on a 48 GB card (~$0.59/hr), so about $1 a
video in total against ~$5 with Seedance (measured 2026-11-25). Seedance stays available in `config.json`.
**Not yet run end to end on a live pod:** the first video on it is also its test.

## Starting a video

`uv run templates/talking-explainer/studio.py new <slug>` makes `projects/<slug>`; run `uv run studio.py serve`
there. The studio opens on Script and walks through every step: each approval opens the next step on
its own (the last card approved in a stage moves the page to the next stage).

```
Script → Recording → Scenes → Frames → Clips → Final → Publish → Export
```

## Step 1: the script (Script)

**First, the concept.** The presenter types the topic and presses 📖 Explain the concept. The agent writes
`brief.md`: the idea in one line, how it works step by step with real figures, the other parts, where it
fails and why, common misconceptions, 2 or 3 small tests to try on camera for the hook (each with what should happen), a share angle, and a suggested 50-second story in 3 points. The presenter reads it
(and can ask for more depth), tries a test, then writes the raw inputs from their own understanding, with a rough
hook line saying what happened.

Then the presenter pastes raw inputs: the topic, rough notes, facts, the points to make, an example, even a
rough draft, in any order and language. The agent structures them into the script and the presenter
edits it in the page (💾 Save), or leaves a note and Regenerates, then approves. Nothing else starts
before that approval.

- Three sections: `[Hook]` (about 5 s), `[Main]` (about 40 s), `[CTA]` (about 5 s). **The whole reel is 45 to 60 s
  after the cut**: the presenter speaks at about 270 words a minute, so about 25 to 30 / 180 / 25 words. A longer
  topic becomes two videos (a part 2 the CTA promises), not one long reel.
- Follow **Retention** below: a hook from a real test, the main as 3 points, one takeaway, a
  reason to share.
- Written in Roman Hinglish, the way the presenter speaks; technical terms stay in English. Keep the
  presenter's own phrasing from the raw inputs where it works.
- Check facts before the draft goes to the presenter, and mark anything uncertain.
- Run the draft through `tools/copy_lint.py`. The approved text is `script.md`.

## Retention (applies to every step)

Learned 2026-12-18 from a reel that kept viewers (51 s, 1.9k likes, 1.75k shares) against ours stuck at
300 to 400 views (how-sim-card-works ran 1:46). Instagram widens a reel only when the first viewers watch it
to the end, rewatch, share and save, so every step serves that.

- **The hook is a myth or a question about the viewer, and the reel answers it.** Learned 2026-12-20 from
  research on the SIM topic (`projects/how-sim-card-works/research/REPORT.md`): "SIM tod di, phir bhi
  trace?" got 1.3M views and "The tracking device in your pocket" got 2.4M, while "How does a SIM card work?"
  reels got 31 to 82 likes. The question must be about the viewer's own safety, money or belief ("aapki call
  encrypted hai, phir bhi koi sun sakta hai?"), not about the object ("SIM mein kya hota hai?"). One
  exception: a question raised by a test the viewer has just watched can be about the object. The 3
  points answer it, the tech is the explanation inside the answer, and nothing in the reel is unrelated to it.
- **Short.** 45 to 60 s finished. Cut anything the one takeaway doesn't need.
- **The hook shows the stake before it is said.** Frame 1 is the test happening, or a picture of the
  viewer's problem or risk (a number, a graph, the thing going wrong), with a short boxed English title over it, plus the spoken line.
  A question alone is weaker than a question over a picture of what's at stake.
- **The main is 3 points, in order.** No section titles on screen (`1. Connect`, `2. Cart`): the presenter had them
  removed from the Zepto reel. The picture changes when the point changes.
- **Something changes every 2 to 3 s.** The presenter can stay in one chair; the overlays do the work: a
  B-roll clip, a key word, a number, a simple graphic, a familiar meme or film beat near the end.
- **Name the emotion before writing.** Learned 2026-12-20 from Paritosh Anand's masterclass
  (youtu.be/HErLGR8idLk): the platform earns from ads, so it pushes reels that keep people on it, and saves
  and shares do that best. A reel gets saved and shared when the viewer feels something, in any bucket
  (education, infotainment, entertainment). Write the one emotion at the top of the draft before the hook. For
  this channel: fear for their own money or account, worry for family ("papa har link pe click karte hain"),
  "I didn't know this, now I'm smarter", relief at a simple fix.
- **The hook starts from a real test, in the presenter's words.** Agreed 2026-12-24: hooks written from templates
  sounded like the AI videos already on Instagram. The order is:
  1. **Test.** The brief suggests 2 or 3 small tests the presenter can do on camera with things at home, safe and
     legal, each with what should happen. Mouse example: hold the mouse still, slide a paper under it, and the
     cursor should move.
  2. **His line.** He tries one and says what happened, in a rough line or voice note, the way he would tell a
     friend. The agent only tightens that line. It never writes that a test worked before he has tried it.
  3. **The question.** The hook ends on the question the test raises, and the main answers it. Don't give the
     answer away in the hook ("iske paas ek tiny camera hai" did).

  When a topic has no good test, start from a real problem or a common wrong belief, still from his rough line.
- **Check the hook with the Triple Hook Method** (Mohsan Irshad's guide, the presenter's choice 2026-12-23; a check
  since 2026-12-24, not a formula to fill in). Said in one breath, 5 to 7 s, about 25 to 30 words, does it:
  1. **Stop** them with something specific they see or have lived, never the feature or the news?
  2. Raise a **curiosity** question?
  3. **Lock** them in with an answer the reel really gives?

  If one is missing, fix that part and keep his wording. The short boxed title is on screen in frame 1.
- **No repeated openings.** Compare the hook with the `[Hook]` of the last 5 scripts in `projects/*/script.md` and
  open differently. Six explainers opened on "kabhi socha hai" and most closed on "chalo samajhte hain": rest both.
  "Agar aap..." is one opening among many.
- **No AI-sounding hooks.** Every hook idea gets the humanizer pass before he sees it, in the brief, the script or
  the chat. Reject clipped drama ("Kharab nahi hai."), a teased "ek cheez hai jo...", "X nahi, Y" reversals and
  lines that would fit any channel.
- **The hook can carry four emotions.** Stop is relatable and fear, Curiosity is curiosity, Lock
  is smarter or relief. Relatable (a moment the viewer has lived:
  "remote kaam nahi kar raha"), then fear (what that moment costs them), curiosity (a gap or a "kaise?"
  that only the reel closes) and smarter (a promise they'll know something most people don't). Example: "OTP
  kisi ko nahi bataya, phir bhi account khali?" One line can carry
  two of them; skip fear when the topic has no risk.
- **A reason to share, from the sharer's side.** People share what makes them look smart or caring to the
  people they send it to. Before writing, answer: who will they send it to, and what does sending it say about
  them? Name that person in the CTA ("ye reel unko bhejo jo har OTP bata dete hain") before the follow ask.
- **A reason to save.** A save means "I'll need this again". Give one thing worth coming back to: the exact
  settings path, a 3-step checklist, the number to call. Put it on screen as text and say "save kar lo, kaam
  aayega" in the CTA.
- **Badges on the script.** After every draft the Script page shows the reel's category (educational,
  infotainment, entertainment), its emotions with the line that makes each one land, who it gets shared to
  and what gets saved (`analysis.json`, written with `studio.py analysis`). A missing share or save shows
  in red. When the script is edited the badges are marked stale; Analyse again reads it afresh.
  Under the badges it reviews the script like a resume reviewer: a score out of 10 for the hook, the main and
  the CTA, and for each weak line a rewrite with the reason and the emotion it serves. ✓ Apply swaps the
  rewrite into the script.
- **The script matters more than the shoot.** A phone take in one chair is enough if the script hits an
  emotion; better light and sound only add to it. Spend the time on the hook and the 3 points, not the setup.
- **The post caption opens with a curiosity line,** not a summary ("DO NOT…", "Your SIM does this every
  time…"), then the explanation, keywords and hashtags.

## Step 2: shooting

After approving the script, the page opens Recording. The presenter shoots it and uploads the take
there: one file or several pieces, in one go or a few at a time. Each upload lands in
`recording/parts/` and opens in the page's editor, which works like a phone edit app: play the whole
timeline, split at the playhead, trim a piece's start or end, delete, duplicate, reorder, speed
(a bar from 0.5x to 3x), volume or mute, mirror, undo. The timeline is saved in `review/edit.json`.
Stopping the playhead on a cut (it snaps) offers **Join**: two halves of a split become one piece again;
any other two pieces become one joined piece (the same `g` in `edit.json`) that is selected, moved, sped
up and deleted as one, with every cut inside it kept, so nothing deleted comes back. On a cut inside a
joined piece the button is **Unjoin**.
**⏸ Pauses** finds the silences in every upload (ffmpeg `silencedetect`, 0.4 s or longer, 22 dB under the
take's speech level; measured once a file and kept in `edit.json`) and splits each one inside a piece out as
its own piece, marked in yellow (`"pause": true`), with 0.1 s of quiet left on the speech side so no word is
clipped. Nothing is deleted: tap one to watch it, then **Delete pause** or **Keep pause**, or **Delete N
pauses** with nothing selected; undo brings them back. On the noise video's takes speech sat near -28 dB and
pauses near -63 dB.
**Auto** merges the timeline (if the preview is stale) and measures it: loudness and true peak of the
sound, and brightness, contrast and colour of the presenter's face (the middle of the frame, one frame a
second; a white wall would fool a whole-frame average). It then makes `recording/preview_enhanced.mp4`:
the voice chain of `build.py`, plain gain to -14 LUFS with a limiter under -2 dBFS (not loudnorm: a quiet take needs so much gain
that it falls back to its dynamic mode and flattens the speech), and an `eq` only
for a value out of range (face brightness 41 to 67 %, spread 110 to 200, colour 26 to 45), plus light
sharpening. **Original** and **Enhanced** switch at the same moment while it plays, under a report of what
was measured and changed. With **Use the enhancement in my take** on, **Use as my take** applies it at full
quality and writes `recording/source.enhanced.json`, so `build.py` doesn't clean the voice twice. On the
first real take: -27.7 to -14.0 LUFS, the face already well exposed (sharpening only), 21 s for 1:37.
The live preview plays the pieces through two stacked players, the next one already running under the
shown one, so a cut doesn't stall.
**Merge & play** joins the whole timeline into `recording/preview.mp4` (540x960, a few seconds for a
minute and a half) and plays it in one go, to hear the take as it will be before using it.
**Use this as my take** joins it at full size with ffmpeg in the studio itself (no agent, nothing paid) into
`recording/source.mp4` (`source.m4a` for audio only; one untouched piece is copied as it is), then
queues `recording-uploaded` with a note such as `edited take: 3 pieces, 58.2 s`. Both joins are hard
cuts in the picture with the sound blended: each piece's sound runs 80 ms past its cut and crossfades
(equal power) into the next, and each piece is a whole number of frames with its sound cut to match, so
the lips stay in sync however many cuts there are. A take uploaded before
the editor existed can be opened in it with **Edit this take**.

**Edit in Insta Edits** is the other way to cut the take. The agent puts the uploaded pieces into a project in the
Edits app (`~/Movies/`, through the edits MCP), cuts the pauses and repeats and cleans the sound and picture, and
saves it without exporting. The presenter reviews it in Edits on the Mac or phone and presses **Use my Edits cut**:
the agent exports it once to `recording/source.mp4` and checks it like any other take. A note in the card goes to
the agent with either button.

The agent checks the take before anything else: 9:16, has audio, length, the face position for the hook
crop, and the audio level. An audio-only take goes the avatar path instead ("Audio only: the avatar" below).
Pieces of different sizes are fitted to the first video piece's size with black bars; mixing video and
audio-only pieces is refused.

- Frame the face in the upper-middle of the picture: the hook crops the presenter to the bottom half
  from `faceCropY` (150 px down in a 1080x1920 take).
- One take, the three sections in order. The split is found from the script, so no clapper is needed.
- A lav mic recorded at -31 LUFS on the first video. `qc.py --fix` brings it to the -14 target, but a
  little more gain at the source gives cleaner sound.

## Audio only: the avatar (Avatar)

The presenter can upload only the audio of the script instead of a video (any of m4a, mp3, wav, aac, flac,
ogg, opus). Then they also upload a photo of themselves on the same page (or press **Use last avatar image**:
the last photo is kept in `projects/.avatar-last/`), and the hook and the CTA are spoken by an avatar made
from that photo. The avatar comes **before the scenes**, so the presenter sees it before anything else is made
and can press **I'll record myself** to go back and upload a video instead.

1. **Upload** (`recording-uploaded`, an audio file): check the level and length, transcribe, split, write
   `storyboard.json` as for a video, then `studio.py stage avatar` and `studio.py done record`.
2. **Photo** (`avatar-image`): look at `recording/avatar.*` and run `avatar.py check`, which measures size,
   sharpness and light and cuts `avatar/hook.wav` and `avatar/cta.wav` from the parts. Refuse a photo with the
   face small, cut off or covered, or the mouth wide open: `studio.py fail avatar-image "reason"`. Otherwise
   write `avatar/avatar.json` (the hook prompt names the topic's prop in his hand; the CTA one keeps his hands
   empty), `studio.py done avatar-image`, then `avatar.py frames` and `studio.py done avatar-frame hook cta`.
   Look at both pictures first: same face as the photo, mouth closed, the prop in focus.
3. **Frames approved** (`avatar-clips`): start the **avatar pod** (README "Pod", same card choice), copy
   `pod_setup.sh` and run `sh pod_setup.sh avatar` (avatar models only, ~17 GB, the RIFE and SeedVR2 nodes,
   LatentSync and its worker, then a ComfyUI restart). `avatar.py pod-check` must show nothing missing and the
   worker running. Then `avatar.py clips` (hook, then CTA) and `studio.py done avatar-clip hook cta`.
4. **Both clips approved** (`avatar-approve-all`): terminate the pod and read it back; the page moves to
   Scenes. **Regenerate** on a clip reruns `avatar.py clips <name>` (pod still up); on a frame, edit
   `avatar.json` from the note and rerun `avatar.py frames <name>`.
5. **I'll record myself** (`avatar-reject`): terminate the pod if one is up; the page is back on Recording.
   Leave `avatar/` in place; a video upload simply takes the video path.

`build.py` sees an audio recording and puts `avatar/hook.mp4` on the hook's bottom half (crop from
`avatarCropY`, default 540 px: the avatar pictures sit lower than a phone take) and `avatar/cta.mp4` full screen for the CTA, under the uploaded audio.

**The clip pipeline** (`avatar.py clips`, one part at a time; settings from the 2026-11-29 test on the mouse
video, `projects/how-mouse-works/work/avatar_test/`):

| Step | What | Why |
|---|---|---|
| Wan 2.2-S2V 14B, fp8, 4-step lightx2v LoRA, 720x1280, 16 fps | animates the start picture on the part's audio | the full-quality setting (bf16, 20 steps) lip-synced better but dropped the prop from his hand, and took 24 min |
| RIFE 4.9, 16 to 32 fps | smooth motion | ffmpeg's interpolation smears hands |
| LatentSync 1.6 (worker on the pod, outside ComfyUI) | redraws the mouth from the audio | Whisper-based, so Hinglish syncs; the presenter's pick over plain S2V. Outputs 25 fps |
| SeedVR2 3B, to 1080x1920 | restores skin, beard and cloth detail | temporally stable, unlike Real-ESRGAN per frame |

No colour grade: the test grade (brightness, sharpen, grain) made it worse, and there is no camera footage to
match. Known limits: the hands mostly keep the start picture's pose; the mouth is slightly softer than the
rest of the face; a start picture with the mouth open or the prop blurred carries into every frame.
About 15 min of GPU for ~12 s of avatar plus ~7 min of setup: ≈ $0.45 on an L40S. LatentSync needs the GPU
memory ComfyUI holds, so `avatar.py` frees it (`POST /free`) before each mouth pass.

## Transcript and captions

**No burned-in captions by default.** The presenter adds subtitles in the app they post with, so `build.py`
leaves the video clean. `config.json` `"captions": {"enabled": true}` turns them back on.

- Hinglish is heard as Hindi: transcribe with `language="hi"`, `condition_on_previous_text=False`
  (without it whisper `small` stopped after 22 s of a 71 s take). Only the timing is used.
- Captions are the script's own words in Roman Hinglish (shot `text` in `storyboard.json`, `script.md`
  `[CTA]`), laid onto whisper's word times for the same span.
- Shot boundaries sit on whisper segment edges and are contiguous, so no line is left without a picture.

## Step 3 onward: the studio (all gates on one page)

**The look:** brand black, cream and orange in Archivo (JetBrains Mono for times), served from
`brands/akshay-tech-core/assets/fonts`; the system font is used if they are missing. Orange marks only the current
step and the page's main button, approved cards go quiet, and icons are line icons from `IC` in the page, not emoji.

**On a phone:** `uv run studio.py serve --lan` also listens on the Wi-Fi and prints the address to open
(e.g. http://192.168.1.7:8765/). The page is laid out for phones under 700 px: the stage tabs scroll sideways,
a clip card shows the clip full width with its start and end frames under it, and the editor's tools wrap onto
two lines. There is no login, so anyone on that Wi-Fi can use the page: only on a home network.

`uv run studio.py serve` opens http://127.0.0.1:8765, one page with four stages:
Scenes → Frames → Clips → Final. Each card shows the time, the line and one plain sentence of
what the viewer sees, then the frames, then the clip playing in the browser. The presenter approves a
card or writes a note and presses Regenerate; "Approve all" moves to the next stage (the Clips step shows
the cost first).

The page generates nothing and calls no model. Every click is appended to `review/queue.jsonl`; the agent
watches it (Monitor on `tail -n 0 -F review/queue.jsonl`, re-armed every 30 min), rewrites the scene from
the note itself, runs `frames.py` / `clips.py` / `build.py`, and marks the card with
`studio.py done <stage> <ids>` (or `fail … "reason"`). The page polls `review/status.json` and the media
folders and updates in place, with a spinner while a card is being worked on. `scenes.py` is the older
static page for when no agent session is running.

### Describing scenes: one connected picture

The editing style for every explanation and B-roll. Write the description first, in plain words, and choose the tool after.

Each `see` says, in this order:

1. **Comes in:** what is on screen at the first frame. It is the object the scene before ended on.
2. **Changes:** what moves or turns into something else, tied to the words spoken at that moment.
3. **Goes out:** what the last frame holds, and how it becomes the next scene.
4. **Made with:** one short last line, the tool and the reason.

Example: "The address bar flies into a long room of drawers and slides into one. On 'IP address' the drawer opens and an
orange card rises with the number. The wall opens and the card flies ahead to the server. *Made with: 3D, the journey is
the explanation.*"

- One object carries the story from scene to scene (address bar, then IP card, then box). No cut or fade inside an
  explanation: things move, open, turn or fold.
- 1 to 3 words on screen at a time, besides captions.
- 10 to 15 s of explanation at a stretch, then the presenter's face or real proof.
- Cuts are for a change of kind: explanation to face, or face to screen recording. Match the place and size of the object
  across that cut when you can (a drawn cart onto the real one).

**Then decide how to make it.** The agent decides, and the presenter can change it in the scene's note:

| The scene has to | Make it with | `source` |
|---|---|---|
| Take the viewer somewhere, or show inside, scale or a journey | 3D: Three.js in HyperFrames, with ChatGPT pictures as surfaces and Pillow for exact text | `graphic` |
| Show who talks to whom, an order, a comparison or a number | Diagram: SVG and GSAP in HyperFrames | `graphic` |
| Prove it: a real app, price, page or result | Screen recording | `broll` |
| Give an opinion, a hook or the CTA | The presenter | `camera` |
| Show people, places or feelings in motion | AI clip from ChatGPT frames, on the pod, price shown first | leave out |

- If one wrong detail would make the scene false (a logo, a price, a button, a name), it is never an AI clip.
- Use one way of making for a whole explanation, so the picture can stay connected. When a diagram says it as well as 3D,
  use the diagram: it is quicker to build and to change.
- Take word times from `work/transcript.json`, so each change lands on its word.

### Shots

- **Something on screen changes every 2 to 3 s** (Retention): inside a 4 to 8 s clip, plan a key word, a number or a cut-in in the edit. No section titles.
- **Plan shots of 4 to 8 seconds** (a connected explanation can be split into shots at any word). Seedance bills at least 4 s a clip and makes up to 12, so a 2.5 s
  shot costs the same as a 4 s one. Merge short lines into one shot with one idea.
- `"source"` on a shot says it is not an AI clip: `camera` (the presenter's take), `broll` (a screen recording) or
  `graphic` (a diagram drawn on this machine). `clips.py` never sends these to the pod, and the studio leaves them out
  of its price ("free" when there is nothing else). Without `source` the shot is an AI clip.
- Each AI clip shot: `start_prompt` (what we see), `end_edit` (what changes), `motion` (how it moves, camera
  included). Keep the change between start and end to one thing a viewer can follow.
- Show the list as a table before any frame is made. The presenter may rewrite any scene in plain words
  (the TV-remote hook came from the presenter: a man on a sofa raises the remote and the volume bar fills).
- Avoid runs of similar shots (five circuit-board macros in a row read as one).

## Frames (gate 2)

**Default: ChatGPT images (`"startModel"/"endModel": "codex"`).** `imagegen.py` calls
[codex-imagegen-mcp](https://github.com/ShalomObongo/codex-imagegen-mcp) through `npx`: it uses the Codex
sign-in already on the machine (`~/.codex/auth.json`, read-only) and counts against the ChatGPT plan's
5-hour and weekly limits (`npx -y codex-imagegen-mcp status`), not a bill. Start frames are text-to-image;
end frames and `start_ref` frames are edits of the given picture ("Edit Image 1 … keep every other pixel
identical"). It returns 941x1672 (9:16) or 5:4 for the hook, cropped to the sizes below. It is unofficial,
so on any failure (no sign-in, a usage limit) that frame falls back to Seedream or Qwen Edit on its own.

Why (side-by-side test 2026-11-29, `how-mouse-works` M01, M04, M09): it drew a real iPhone camera screen,
the words ALPHABET and PHABET and a single mouse cable right first time, shots that took three or more
Seedream + Qwen Edit rounds or a PIL composite; its end frames changed less outside the edit (SSIM to
the start 0.94 against 0.79 on the cable shot). About 30 s an image.

Fallback and other models: Seedream 4.0 ($0.027) for starts, Qwen Image Edit 2511 ($0.02) for edits, which
won the earlier test against FLUX.2 klein and Z-Image Turbo. `config.json` `startModel` / `endModel` also take
`seedream`, `qwen-edit`, `zimage`, `qwen-image`, `seedream-edit`, `flux2`, `pod`.

- **Look at every end frame before showing it.** Moving a hand that holds something can leave a second
  hand and a second object behind. Name what moves and what is now empty ("his right hand holding the
  remote rises; his lap is now empty"), and try two seeds.
- Edits change content, not the camera. A camera move goes in `motion`; a push-in can also be an
  `end_zoom` (`{"cx": 0.55, "cy": 0.72, "scale": 0.5}` crops the start frame and scales it back up).
- On-screen UI the model draws (a volume bar) needs its shape spelled out: "a thin white horizontal
  slider with a speaker icon, eighty percent filled", or it draws an equaliser.
- Sizes: hook 864x768 (the 1080x960 top half), main 864x1536.

**One world across the shots.** Draw the first frame (usually H1, the presenter at the desk) and build the
other shots from it with `"start_ref": "H1_start"`: each becomes a new camera shot in that room, not a copy.
A shot carries over only what it needs: the place (room, desk, daylight) always, plus the recurring things
its `start_prompt` names (the man, hands, mouse, monitor, phone, paper, cable, chair; `KEEP_WORDS` in
`frames.py`). Anything else in the reference is left out, so a chip close-up does not bring the man along.
`"keep": ["mouse", "phone"]` lists them by hand. One `style` for the whole video (the presenter asked for the
first frame's bright room everywhere on 2026-11-29; a dark style per shot made the main part look like
another video).

**Settle scenes and frames before the pod starts.** On 2026-11-29 the scenes were rearranged during the
clips, so about half the clips were made twice: ~$0.70 extra on a ~$0.65 run.

## Pod (default for clips)

One RunPod GPU pod runs ComfyUI with Wan 2.2 14B first-last-frame for the clips (`comfy.py`). It can also
make the frames with Qwen-Image and Qwen-Image-Edit (`"startModel"/"endModel": "pod"`), but frames default to
ChatGPT images (free on the presenter's plan), so the pod only runs the clips. The agent drives the pod with the RunPod
MCP tools:

1. **When:** the presenter approves the frames (Frames → Clips); with pod frames, at Scenes → Frames. Read GPU stock first.
2. **Card: cheapest per clip, not per hour.** A faster card costs more an hour but less a clip, until the
   model download (billed on the same card) outweighs it. Pick the first one in stock:

   | Order | Card | VRAM | ~$/hr community (2026-11) | Clip size |
   |---|---|---|---|---|
   | 1 | L40S | 48 GB | 0.79 | 720p |
   | 2 | RTX 6000 Ada | 48 GB | 0.74 | 720p |
   | 3 | RTX 5090 | 32 GB | 0.69 | 720p |
   | 4 | A40 | 48 GB | 0.35 | 720p, about 2.5x slower |
   | 5 | RTX 4090 | 24 GB | 0.34 | 480p |
   | in a hurry | H100 | 80 GB | 2.69 | 720p, fastest |

   Expected for a 17-clip video on the first choice: ~7 min of download and ~80 s a clip, about half an
   hour and $0.40. These speeds are estimates until measured: `clips.py` writes the median time per clip
   to `review/pod.json` and `gpu_bench.json` (per card), so the studio's cost line and the next choice use
   real numbers. `"clipSize": "auto"` picks 720p on 32 GB or more and 480p below. The RTX 4090 ran out
   twice on 2026-11-25, and stock reads go stale in minutes: re-read just before creating.
3. **Create:** the official ComfyUI pod template matching the card's CUDA (CUDA 12.8 `cw3nka7d08` or the
   current 13.x one), persistent volume **120 GB** at `/workspace`, container disk 40 GB, port `8188/http`
   only, no SSH or Jupyter (60 GB is enough for clips only). State the hourly price before creating.
4. **Set up:** copy `pod_setup.sh` into `/workspace` and run it in the background with exec-pod
   (`nohup sh /workspace/pod_setup.sh > /workspace/setup.log 2>&1 &`; add `qwen` for pod frames). It checks
   the links first, then downloads in parallel (38 GB, or 91 GB with Qwen), skipping files already there;
   wait for `SETUP DONE` in the log.
5. **Connect:** write `review/pod.json` `{"id": "<podId>", "url": "https://<podId>-8188.proxy.runpod.net",
   "gpu": "L40S", "vram": 48, "pricePerHr": 0.79}`, wait for ComfyUI to answer, then `uv run comfy.py`
   must print no missing nodes or files.
6. **Run:** `clips.py` (and `frames.py` with pod frames) use the pod through `comfy.py`, 2 to 3 shots at a time.
7. **Stop:** terminate the pod as soon as the clips are approved, and read it back to confirm. If the
   presenter leaves the review for more than ~30 minutes, **stop** it (the volume stays, compute billing
   ends) and start it again when they return.

The proxy URL is public while the pod runs, so keep the pod's life short. A network volume would keep
the models between videos (no download, small monthly storage fee); that is the next optimisation.

All 12 model links were checked on 2026-11-25 (Comfy-Org repackaged repos and lightx2v Lightning LoRAs):
Wan set 38 GB, Qwen set 53 GB.

## Clips (gate 3, then the rest)

Default: **Wan 2.2 14B first-last-frame** on the pod (`clips.py`, `comfy.wan_flf`), 16 fps, 720x1280 for
main shots and 704x640 for the hook (480x832 and 640x576 on a 24 GB card). The build retimes each clip to
its line. What keeps it cheap:

- **The LightX2V 4-step Lightning LoRAs** (one per expert): 4 steps at CFG 1 instead of ~20 steps at
  CFG 3.5, two model passes a step. RunPod measured ~71 s instead of ~513 s for a 5 s clip, about 7x less
  GPU time. Keep them on for every clip; a 20-step render only for a shot the presenter wants polished.
- **fp8 weights:** half the memory, so a 32 to 48 GB card runs 720p without offloading.
- **Frames follow the line:** a 3 s line renders 49 frames, a 7 s line 113, at most 121 (7.5 s), rounded up to
  4n+1, so each clip plays at real speed. Before 2026-11-29 the cap was 81 (5 s) and a 7.5 s line played
  at 0.68x. Above 81 frames Wan is past its training length: watch those clips for looping motion.

**Look at every clip before showing it.** Wan's weak spots, from the mouse video (2026-11-29):

- **Words on a screen** get scrambled as they change (ALPHABET to PHABET came out as PLPHABIE).
- **Things that change on their own** (a shell turning see-through, snapshots sliding together) get a hand
  that walks in and does it. "No hands" in the motion prompt and a new seed did not stop it.
- **Long flashes:** a camera flash in the end frame can turn the screen white for half the clip; ask for
  "a very brief flash that fades within half a second".

For the first two, give the shot `"clip": "dissolve"`: `clips.py` makes it on this machine with ffmpeg, the
start frame dissolving into the end frame under a slow push-in (`"dissolveZoom"`, default 0.06), at the
line's exact length. Free, and the text stays sharp because the frames carry the change. Good for diagrams,
on-screen comparisons and reveals; keep Wan for real movement (a hand, a camera move, a cursor).

Fallback: `"clipEngine": "seedance"` uses Seedance 1.5 Pro I2V on a RunPod Public Endpoint (`image` +
`last_image`, 720p, $0.052 a second, 4 s minimum). The hook came back in 75 s for $0.36 and moved exactly
from its start frame to its end frame. RunPod marks it deprecated (Seedance 2.5 replaces it at about 7x
the price). Managed Wan endpoints take a start image only, which is why Wan runs on the pod.

## Sound effects (optional, after Final is built)

`sfx_mix.py` lays effects under the narration: `out/final.mp4` + `sfx.json` (cues `{name, file, at, vol, dur, skip,
fade_in, fade_out, note}`, times in the final) -> `out/final.sfx.mp4`, limited at -2 dBFS so a final at -14 LUFS stays at the standard as mixed; copy it to
`final.sfx.loudnorm.mp4` (avoid `qc.py --fix` when the level is already right: for a small peak trim loudnorm
switches to its dynamic mode and flattens the speech), which Final shows beside the version without effects and the export prefers
(`config.json "exportFinal"` names another). Sounds: `tools/sfx_search.py` (Freesound CC0 first: no credit needed),
`tools/sfx.py` (ElevenLabs) for what isn't there, or a tone made with ffmpeg. Place hits with `tools/sync_check.py`
and then look at the frames: on the first video it put an arrow clash 3 s late, on the growing flash instead of the
meeting. Measure each effect alone against the voice at its moment: 13 to 21 dB under the voice read well; a swoosh
35 dB under was inaudible, a click 7 dB under poked through the words.

## Covers (Publish)

Three covers, each drawn whole by ChatGPT images (`"engine": "codex"` in `publish/thumbs.json`, see
`publish.py`): a two-line headline in English, one word in the accent cyan (#06B6D4) on a dark navy band,
spelled out in the prompt. The headline names the stake or the share reason (Retention), not the topic. One cover has the presenter: give a still from the take (`work/face_4s.png`) as
an input with the shot's frame, and ask the presenter to check the likeness, since the model redraws the
face. The older PIL covers (a frame with a text band) still work without `engine`. Copy-lint the headlines.

## Files

```
script.md           the script, with [Hook] [Main] [CTA]
recording/          the take (source.*, rendered by the editor from parts/), and in audio mode the presenter's photo (avatar.*)
avatar/             audio mode: avatar.json (start-picture prompts), hook/cta .wav, _start.png, .mp4, timings.json
work/transcript.json  whisper word timings
storyboard.json     parts, style, shots
frames/  clips/     generated images and clips
storyboard.html     gate 2 page;  compare.html when models are compared
out/                final.mp4 (+ .loudnorm.mp4 from qc --fix), hook.mp4 and main.mp4 (clips only, no sound), endcard.mp4,
                    recording.mp4 (the take, voice cleaned, -14 LUFS; reused until the take changes)
publish/            meta.json, thumbs.json, thumb_*.png
config.json         startModel (codex), endModel (codex), clipEngine (wan), clipSize (auto), faceCropY, avatarCropY, captions,
                    endcard (true; false leaves the end card off)
gpu_bench.json      (template) measured seconds per clip by card, written by clips.py
review/pod.json     the running pod's id and ComfyUI URL (written by the agent, removed when it ends)
```
