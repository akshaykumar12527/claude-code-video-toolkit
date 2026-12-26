---
description: Talking-explainer videos in the review studio - new, resume, list, stop
---

# Explainer

Akshay's talking-explainer workflow (`templates/talking-explainer`, method in its README). One studio page
runs every step: Script → Recording → (Avatar, audio-only takes) → Scenes → Frames → Clips → Final
→ Publish → Export.
The page records clicks only; this session does the work by watching the project's queue.

## Arguments

| Typed | Do |
|---|---|
| `/explainer` | List projects (`uv run templates/talking-explainer/studio.py list`), then ask: resume one, or start new (ask the topic) |
| `/explainer new <topic or slug>` | Make a slug (lowercase, hyphens, e.g. `how-wifi-works`), `studio.py new <slug>`, then **Open** |
| `/explainer resume <slug>` | **Open** that project |
| `/explainer list` | Print the list and stop |
| `/explainer stop` | Stop the studio server and the queue monitor, and terminate the project's pod if one is running |

## Open a project

1. Stop any studio server and queue monitor still running from this session (one studio at a time, port 8765).
2. Copy the template's current `*.py` into the project (`cp templates/talking-explainer/*.py projects/<slug>/`)
   so it has the latest studio. Never overwrite `config.json`, `storyboard.json` or anything in `review/`.
3. Start the server in the background: `cd projects/<slug> && uv run studio.py serve` (opens the browser).
4. Arm the monitor: `tail -n 0 -F projects/<slug>/review/queue.jsonl`, timeout 30 min; re-arm on expiry for as
   long as the session works on the video.
5. Read `review/status.json` (`studio.py show`) and tell the user where the video is and what they do next.
   If a stage has cards `pending` that were never finished (a crash or an earlier session), finish that work first.

## Queue events and what to do

| Event | Work | Then |
|---|---|---|
| `brief-request` (topic) | Write `brief.md`: one-line idea, how it works step by step with real figures, other parts, where it fails, misconceptions, 2 or 3 small tests he can do on camera for the hook (safe, legal, things at home; each with what should happen and the question it raises; a real problem or wrong belief when no test fits), a share angle, a 50 s story in 3 points. End by asking him to try one and add a rough hook line to the raw inputs, in his own words. Facts checked, copy-linted. | `studio.py done brief` |
| `script-draft` (raw inputs in `raw.md`) | Structure into `[Hook] [Main] [CTA]`, Roman Hinglish, keep the presenter's words, fix spelling, order for flow. Budget **~270 wpm** (his real pace): ~25 to 30 / ~180 / ~25 words, **45 to 60 s finished**. Follow the README's **Retention** rules: write the one emotion first (fear for money, worry for family, "now I'm smarter"), then the hook: **tighten his own line** about the test he tried (README Retention), ending on the question it raises, never "X kaise kaam karta hai", and the whole reel answers it. Never write that a test worked unless he said so. No line from him in `raw.md`: write a plain one from his notes, and tell him it is a placeholder until he sends his. Then **check** it with the Triple Hook Method (stop, curiosity, lock; one breath, 5 to 7 s) and against the `[Hook]` of the last 5 `projects/*/script.md`: no repeated opening. Write in `[Hook]` what frame 1 shows and its boxed English title. The main is **3 points**, no section titles on screen, the CTA names who to send it to (a reason to share) and one thing worth saving (settings path, checklist) before the follow ask. A topic too big for 60 s becomes a 2-part series. Flag inputs that don't match the topic instead of using them. Then badge it (the `script-analyse` row). | `studio.py analysis analysis.json`, then `studio.py done script` |
| `script-regen` (note, edited text already saved) | Rework `script.md` from the note (no note: tighten and strengthen; keep his hook wording and fix only what the Triple Hook check finds, unless the note says otherwise). Keep the previous version in `review/`. Badge it again. | `studio.py analysis analysis.json`, then `studio.py done script` |
| `script-analyse` (Analyse; also after every draft and regen) | Read `script.md` and write `analysis.json`: `category` (educational, infotainment or entertainment), `emotions` as `{name, line}` (name from curiosity, fear, protective, smarter, surprise, relief, anger, relatable, nostalgia, humour, pride; line quotes the script words that make the viewer feel it), `share` (who they send it to and what sending it says about them), `save` (what they come back for: settings path, checklist, number), `verdict` (one line: what is strong, what is missing). Review it like a resume reviewer: `scores` gives `hook`, `main` and `cta` each `{score 0-10, note}` (against the category, the emotions and the README Retention rules; the `hook` note names which of stop, curiosity or lock is weak or missing); `suggestions` lists the weak lines, each `{section, line, rewrite, issue, emotion}` where `line` is copied exactly from `script.md` (the page's Apply swaps it in), `rewrite` is in his voice and word budget, `issue` says why in one line and `emotion` is the one it serves. Up to 2 per section, weakest first; none for a section that scores 8 or more. Leave `share` or `save` empty when the script has none: the page shows it as missing. Judge what the words do, not what was meant. | `studio.py analysis analysis.json` (refused if a field is wrong) |
| `script-approve` | Copy `script.md` to `review/script_approved.md` | nothing |
| `recording-uploaded` (the take the editor rendered to `recording/source.*`; the note says how it was edited) | Check the take (9:16, audio, length, face position, level, mirroring); whisper `turbo`, `language="hi"`, `condition_on_previous_text=False` → `work/transcript.json`; split hook / main / CTA from the script; write `storyboard.json` (shots of 4 to 8 s, each with `text`, `see`, `source`, and prompts and motion for AI clips; **every scene described in the connected style, then given a way to make it**, README "Describing scenes"; hook end frame from the start frame; frame 1 shows the hook's stake; something changes on screen every 2 to 3 s: plan key words, numbers and cut-ins, no section titles). **Audio file** (no video stream): same, minus the picture checks | video: `studio.py stage scenes`; audio: `studio.py stage avatar`; then `studio.py done record` |
| `insta-request` (Edit in Insta Edits, optional note) | Copy `recording/parts/*` into `~/Movies/<Project>/` (the Edits sandbox); through the edits MCP build an Edits project: cut pauses and repeats on silence, clean sound and picture, follow the note. Save it, no export. Check it with a frame sheet | `studio.py done insta "<Edits project name>"` (failure: `studio.py fail insta "reason"`) |
| `insta-use` (Use my Edits cut) | Export the Edits project once to `recording/source.mp4`, then the `recording-uploaded` work below | as `recording-uploaded`, plus `studio.py done insta "<project>"` |
| `avatar-image` (audio mode, photo uploaded or last one reused) | Look at `recording/avatar.*`; `avatar.py check` (size, sharpness, light; cuts `avatar/hook.wav`, `cta.wav`). Bad photo (face small, cut off, covered, mouth wide open): `studio.py fail avatar-image "reason"`. Else write `avatar/avatar.json` (hook: the topic's prop in his hand; CTA: hands empty), `studio.py done avatar-image`, `avatar.py frames`, look at both | `studio.py done avatar-frame hook cta` |
| `avatar-regen` (id hook/cta, note) | Frame phase: edit `avatar.json` from the note, `avatar.py frames <id>`. Clip phase: `avatar.py clips <id>` on the running pod | `studio.py done avatar-frame <id>` or `done avatar-clip <id>` |
| `avatar-clips` (both frames approved) | **Start the avatar pod** (README "Pod" card choice, price stated), `sh pod_setup.sh avatar`, `review/pod.json`, `avatar.py pod-check` clean, then `avatar.py clips`; look at both clips | `studio.py done avatar-clip hook cta` |
| `avatar-approve-all` | **Terminate the avatar pod**, read it back, remove `review/pod.json`. The page is on Scenes: write the scenes as usual | nothing |
| `avatar-reject` ("I'll record myself") | Terminate the pod if one is up; wait for the video upload (normal path) | nothing |
| `regen` scenes / frames / clips (id, note) | Rewrite that shot from the note; frames: `frames.py --only <id>`; clips: `clips.py --only <id>`; a `graphic` scene: change its local build and take new stills or render it again. Look at every result before marking it. | `studio.py done <stage> <id>` |
| `approve-stage` → frames | `graphic` scenes: build them locally and take the start and end stills from that build, so what he approves is what moves. `broll` and `camera` scenes: first and last frame of the recording. AI clip scenes: check ChatGPT usage (`npx -y codex-imagegen-mcp status`); fill missing frames 4 at a time, shots with a `start_ref` after the shot they reference (`review/run_frames.sh`, ChatGPT images, Seedream + Qwen Edit fallback); inspect every end frame (duplicated hands or objects, edits that did nothing) and fix before marking. (Only if config puts frames on the pod: start the pod here.) | per shot `done frames <id>` |
| `approve-stage` → clips | Render `graphic` scenes on this machine and cut `broll` and `camera` scenes from their recordings, on the word times. **No AI clip scenes: no pod, nothing paid.** Otherwise **start the pod** (README "Pod": stock read, card by cost per clip (L40S, RTX 6000 Ada, RTX 5090, A40, RTX 4090 at 480p; `gpu_bench.json` has measured speeds), price stated, `pod_setup.sh`, `review/pod.json`, `uv run comfy.py` check); clips 2 to 3 at a time (`review/run_clip.sh`, Wan on the pod); inspect them | per shot `done clips <id>` |
| `approve-stage` → final | **Terminate the pod** and read it back; remove `review/pod.json`. Then `build.py` (no burned-in captions), `tools/qc.py --render … --fix` on final, hook and main | `studio.py done final` |
| `final-note` | Fix what the note asks, rebuild | `studio.py done final` |
| `final-approve` | Write `publish/meta.json` (English title; one `post`: English caption opening with a curiosity line, not a summary, keywords, hashtags with blank lines between) and `publish/thumbs.json` (3 covers drawn by ChatGPT images, `"engine": "codex"`: 2-line headline in English naming the stake or the share reason, one word in the brand orange, a presenter still in `inputs` for one of them); `publish.py thumbs`; copy-lint the text | `studio.py done publish` |
| `thumb-regen` (id, note) | Edit that entry in `thumbs.json`, `publish.py thumbs <name>` | `studio.py done thumb <file>` |
| `publish-regen` (note) | Rewrite text and/or thumbnails | `studio.py done publish` |
| `export` | `publish.py export` | `studio.py done publish` |

## Rules

- Nothing paid starts without the presenter's approval in the page. Frames use ChatGPT images on the
  presenter's plan (free); a fallback to Seedream + Qwen Edit costs ~$0.05 a shot. Clips run on a pod: start it at Frames → Clips, stop it if the presenter is away more than ~30 min, terminate it when
  the clips are approved. Never leave a pod running at the end of a session (`/explainer stop` terminates it too).
- **Explanations and B-roll use one editing style: continuous, each scene turning into the next.** It shapes how `see` is
  written, not the script and not the page. First describe the scene, then decide yourself whether it is 3D, a diagram, a
  screen recording, his face or an AI clip, and say which and why in the last line of `see` (README "Describing scenes").
- No LLM calls from the page or scripts: this session does the writing.
- **Humanizer pass on every script and every hook idea** (`script-draft`, `script-regen`, and hooks suggested in chat): before he sees it, load the
  `humanizer` skill and edit the draft with it, so it sounds like him talking. It is written for English: apply the
  ideas to the Roman Hinglish and never translate his words. His notes, his direct explainer style, the Retention rules
  (hook, 3 points, CTA), the `[Hook] [Main] [CTA]` markers and the word budget win over it. Facts and
  numbers stay as they are. Badge the script after this pass.
- No captions burned into the video. Publish text in English; scripts in Roman Hinglish.
- After a template change, copy the scripts into the open project and restart its server.
