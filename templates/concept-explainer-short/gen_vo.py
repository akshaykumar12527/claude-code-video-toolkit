#!/usr/bin/env python3
"""Step 1 — per-scene voiceover from scenes.json.

Writes one .txt per scene into audio/scenes/, drives tools/voiceover.py over
the directory (clone or built-in speaker, pacing-clamped via --max-wpm), and
records the actual durations in vo_durations.json — the timeline anchor that
build.py reads. Run from this project directory:

    uv run gen_vo.py            # generate all scenes
    uv run gen_vo.py --force    # regenerate even if MP3s exist

MP3s made elsewhere (a voice the API won't serve on your plan, a studio take):
set voice.provider to "manual" in config.json and drop one file per scene
into audio/scenes/ as {id}_{slug}.mp3, voicing exactly that scene's text.
gen_vo.py then calls no API and deletes nothing; it measures the files and
writes vo_durations.json. Whenever every MP3 already exists, any provider
does the same, so build.py always gets the real timeline.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHORTS_LIMIT = 178   # seconds; YouTube Shorts and Reels stop at 3 min


def probe_duration(path: Path) -> float | None:
    """Audio length in seconds via ffprobe, or None if it can't be read."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30)
        return round(float(r.stdout.strip()), 2)
    except (FileNotFoundError, ValueError, subprocess.TimeoutExpired):
        return None


def summarize(durations: dict, n_scenes: int, problems: list[str], hint: str) -> None:
    (HERE / "vo_durations.json").write_text(json.dumps(durations, indent=2))
    total = sum(durations.values())
    print(f"Total narration: {total:.1f}s → video ≈ {total + n_scenes * 1.2:.0f}s")
    if total + n_scenes * 1.2 > SHORTS_LIMIT:
        print("Note: over ~3 min — fine for TikTok, too long for YouTube Shorts/Reels.")
    if problems:
        print(f"Pacing flags on: {', '.join(problems)} — {hint}")
    print("Next: uv run gen_captions.py")


def measure_existing(root: Path, scenes: list, scene_dir: Path) -> None:
    """Write vo_durations.json from MP3s already on disk (no TTS call)."""
    sys.path.insert(0, str(root / "tools"))
    from pacing import pace_label

    durations, problems, unreadable = {}, [], []
    for s in scenes:
        mp3 = scene_dir / f"{s['id']}_{s['slug']}.mp3"
        dur = probe_duration(mp3)
        if dur is None:
            unreadable.append(mp3.name)
            continue
        durations[s["id"]] = dur
        wpm, label = pace_label(s["text"], dur)
        note = ""
        if label in ("fast", "slow"):
            note = f" [{label.upper()}]"
            problems.append(mp3.stem)
        print(f"  {mp3.stem}: {dur}s, {wpm if wpm is not None else '?'} wpm{note}")
    if unreadable:
        sys.exit(f"Could not read the length of: {', '.join(unreadable)}\n"
                 "Is ffprobe (FFmpeg) on PATH, and are these real MP3s?")
    summarize(durations, len(scenes), problems,
              "retake at another speed, or edit the scene text")


def find_toolkit_root() -> Path:
    import os
    env = os.environ.get("VIDEO_TOOLKIT_ROOT")
    if env and (Path(env) / "tools" / "voiceover.py").exists():
        return Path(env)
    p = HERE
    for _ in range(5):
        if (p / "tools" / "voiceover.py").exists():
            return p
        p = p.parent
    sys.exit("Could not find toolkit root (tools/voiceover.py) above this directory.\n"
             "Projects normally live in <toolkit>/projects/; for copies elsewhere "
             "set VIDEO_TOOLKIT_ROOT=/path/to/agent-video-toolkit")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):   # Windows consoles default to cp1252
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="Regenerate existing MP3s")
    args = ap.parse_args()

    root = find_toolkit_root()
    config = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    scenes = json.loads((HERE / "scenes.json").read_text(encoding="utf-8"))["scenes"]
    voice = config.get("voice", {})
    manual = voice.get("provider") == "manual"

    scene_dir = HERE / "audio" / "scenes"
    scene_dir.mkdir(parents=True, exist_ok=True)

    pending, missing = [], []
    for s in scenes:
        txt = scene_dir / f"{s['id']}_{s['slug']}.txt"
        mp3 = txt.with_suffix(".mp3")
        txt.write_text(s["text"], encoding="utf-8")
        if not mp3.exists():
            missing.append(mp3)
        if args.force or not mp3.exists():
            pending.append(s["id"])

    if manual:
        if args.force:
            sys.exit('voice.provider is "manual": --force would delete your own MP3s. '
                     "Replace the files by hand instead.")
        if missing:
            lines = "\n".join(f"  {m.name}  (text: {m.with_suffix('.txt').name})"
                              for m in missing)
            sys.exit(f"{len(missing)} scene MP3(s) missing in {scene_dir}:\n{lines}\n"
                     "Voice each one with exactly the text in its .txt file.")
    if not pending:
        print("All scene MP3s exist — measuring them (use --force to regenerate).")
        measure_existing(root, scenes, scene_dir)
        return
    if args.force:
        for s in scenes:
            (scene_dir / f"{s['id']}_{s['slug']}.mp3").unlink(missing_ok=True)

    cmd = [
        sys.executable, str(root / "tools" / "voiceover.py"),
        "--provider", voice.get("provider", "qwen3"),
        "--scene-dir", str(scene_dir),
        "--json",
    ]
    if voice.get("maxWpm"):
        cmd += ["--max-wpm", str(voice["maxWpm"])]
    if voice.get("brand"):
        cmd += ["--brand", voice["brand"]]
    if voice.get("provider", "qwen3") == "qwen3":
        cmd += ["--cloud", voice.get("cloud", "modal")]
        ref_audio = voice.get("refAudio", "")
        if ref_audio:
            ref_path = Path(ref_audio)
            if not ref_path.is_absolute():
                ref_path = HERE / ref_path
            if not ref_path.exists():
                sys.exit(f"Clone reference audio not found: {ref_path}")
            if not voice.get("refText"):
                sys.exit("voice.refText is required with voice.refAudio (exact transcript).")
            cmd += ["--ref-audio", str(ref_path), "--ref-text", voice["refText"]]
        else:
            cmd += ["--speaker", voice.get("speaker", "Ryan")]
            if voice.get("tone"):
                cmd += ["--tone", voice["tone"]]

    print(f"Generating {len(scenes)} scene VOs "
          f"({voice.get('provider', 'qwen3')}, max {voice.get('maxWpm', '—')} wpm)...",
          file=sys.stderr)
    r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        sys.exit(f"voiceover.py failed:\n{r.stderr[-1000:]}")

    result = json.loads(r.stdout)
    failed = [Path(i["output"]).stem for i in result["scenes"] if not i.get("success")]
    if failed:
        err = next(i.get("error", "?") for i in result["scenes"] if not i.get("success"))
        sys.exit(f"{len(failed)} scene(s) failed ({', '.join(failed)}): {err}")
    durations, problems = {}, []
    for item in result["scenes"]:
        name = Path(item["output"]).stem            # e.g. 01_hook
        sid = name.split("_", 1)[0]
        durations[sid] = item["duration_seconds"]
        note = ""
        if item.get("pace_adjusted"):
            note = f" (clamped from {item['pace_adjusted']['original_wpm']:.0f} wpm)"
        elif item.get("pacing") in ("fast", "slow"):
            note = f" [{item['pacing'].upper()} {item['wpm']:.0f} wpm]"
            problems.append(name)
        print(f"  {name}: {item['duration_seconds']}s, {item.get('wpm', '?')} wpm{note}")

    summarize(durations, len(scenes), problems, "consider voice.maxWpm in config.json")


if __name__ == "__main__":
    main()
