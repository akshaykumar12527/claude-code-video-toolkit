---
description: Talking-explainer videos in the review studio - new, resume, list, stop
---

# Explainer

Akshay's talking-explainer workflow (`templates/talking-explainer`, method in its README). One studio page
runs every step: ⓪ Script → ⓵ Recording → (⓵½ Avatar, audio-only takes) → ① Scenes → ② Frames → ③ Clips → ④ Final
→ ⑤ Publish → Export.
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
| `brief-request` (topic) | Write `brief.md`: one-line idea, how it works step by step with real figures, other parts, where it fails, misconceptions, Hinglish hook ideas, a 60 s story. Facts checked, copy-linted. | `studio.py done brief` |
| `script-draft` (raw inputs in `raw.md`) | Structure into `[Hook] [Main] [CTA]`, Roman Hinglish, keep the presenter's words, fix spelling, order for flow. Budget **~270 wpm** (his real pace): ~30 / ~270 / ~30 words. Flag inputs that don't match the topic instead of using them. | `studio.py done script` |
| `script-regen` (note, edited text already saved) | Rework `script.md` from the note (no note: tighten and strengthen). Keep the previous version in `review/`. | `studio.py done script` |
| `script-approve` | Copy `script.md` to `review/script_approved.md` | nothing |
| `recording-uploaded` (the take the editor rendered to `recording/source.*`; the note says how it was edited) | Check the take (9:16, audio, length, face position, level, mirroring); whisper `turbo`, `language="hi"`, `condition_on_previous_text=False` → `work/transcript.json`; split hook / main / CTA from the script; write `storyboard.json` (shots of 4 to 8 s, each with `text`, `see`, prompts, motion; hook end frame from the start frame). **Audio file** (no video stream): same, minus the picture checks | video: `studio.py stage scenes`; audio: `studio.py stage avatar`; then `studio.py done record` |
| `avatar-image` (audio mode, photo uploaded or last one reused) | Look at `recording/avatar.*`; `avatar.py check` (size, sharpness, light; cuts `avatar/hook.wav`, `cta.wav`). Bad photo (face small, cut off, covered, mouth wide open): `studio.py fail avatar-image "reason"`. Else write `avatar/avatar.json` (hook: the topic's prop in his hand; CTA: hands empty), `studio.py done avatar-image`, `avatar.py frames`, look at both | `studio.py done avatar-frame hook cta` |
| `avatar-regen` (id hook/cta, note) | Frame phase: edit `avatar.json` from the note, `avatar.py frames <id>`. Clip phase: `avatar.py clips <id>` on the running pod | `studio.py done avatar-frame <id>` or `done avatar-clip <id>` |
| `avatar-clips` (both frames approved) | **Start the avatar pod** (README "Pod" card choice, price stated), `sh pod_setup.sh avatar`, `review/pod.json`, `avatar.py pod-check` clean, then `avatar.py clips`; look at both clips | `studio.py done avatar-clip hook cta` |
| `avatar-approve-all` | **Terminate the avatar pod**, read it back, remove `review/pod.json`. The page is on ① Scenes: write the scenes as usual | nothing |
| `avatar-reject` ("I'll record myself") | Terminate the pod if one is up; wait for the video upload (normal path) | nothing |
| `regen` scenes / frames / clips (id, note) | Rewrite that shot from the note; frames: `frames.py --only <id>`; clips: `clips.py --only <id>`. Look at every result before marking it. | `studio.py done <stage> <id>` |
| `approve-stage` → frames | Check ChatGPT usage (`npx -y codex-imagegen-mcp status`); fill missing frames 4 at a time, shots with a `start_ref` after the shot they reference (`review/run_frames.sh`, ChatGPT images, Seedream + Qwen Edit fallback); inspect every end frame (duplicated hands or objects, edits that did nothing) and fix before marking. (Only if config puts frames on the pod: start the pod here.) | per shot `done frames <id>` |
| `approve-stage` → clips | **Start the pod** (README "Pod": stock read, card by cost per clip (L40S, RTX 6000 Ada, RTX 5090, A40, RTX 4090 at 480p; `gpu_bench.json` has measured speeds), price stated, `pod_setup.sh`, `review/pod.json`, `uv run comfy.py` check); clips 2 to 3 at a time (`review/run_clip.sh`, Wan on the pod); inspect them | per shot `done clips <id>` |
| `approve-stage` → final | **Terminate the pod** and read it back; remove `review/pod.json`. Then `build.py` (no burned-in captions), `tools/qc.py --render … --fix` on final, hook and main | `studio.py done final` |
| `final-note` | Fix what the note asks, rebuild | `studio.py done final` |
| `final-approve` | Write `publish/meta.json` (English title; one `post`: English caption, keywords, hashtags with blank lines between) and `publish/thumbs.json` (3 covers drawn by ChatGPT images, `"engine": "codex"`: 2-line headline in English, one word in the brand orange, a presenter still in `inputs` for one of them); `publish.py thumbs`; copy-lint the text | `studio.py done publish` |
| `thumb-regen` (id, note) | Edit that entry in `thumbs.json`, `publish.py thumbs <name>` | `studio.py done thumb <file>` |
| `publish-regen` (note) | Rewrite text and/or thumbnails | `studio.py done publish` |
| `export` | `publish.py export` | `studio.py done publish` |

## Rules

- Nothing paid starts without the presenter's approval in the page. Frames use ChatGPT images on the
  presenter's plan (free); a fallback to Seedream + Qwen Edit costs ~$0.05 a shot. Clips run on a pod: start it at ② → ③, stop it if the presenter is away more than ~30 min, terminate it when
  the clips are approved. Never leave a pod running at the end of a session (`/explainer stop` terminates it too).
- No LLM calls from the page or scripts: this session does the writing.
- No captions burned into the video. Publish text in English; scripts in Roman Hinglish.
- After a template change, copy the scripts into the open project and restart its server.
