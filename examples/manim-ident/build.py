#!/usr/bin/env python3
"""Render the idents as a brand's open and close, in both shapes with sound, and add them to its ident folder.

    uv run examples/manim-ident/build.py                          # Typed opens, Chain closes, into brands/video-toolkit/ident
    uv run examples/manim-ident/build.py --brand my-brand --name typed --open Typed --close ChainClose
    uv run examples/manim-ident/build.py --collect-only           # collect what out/ already has

Each clip is one `tools/manim_render.py render` of a scene in idents.py; the sound is built from the events the
scene wrote (sound.py). This names the files, measures the frame of the hit and the frame the picture comes to
rest, checks both, and adds one entry to the folder's ident.json beside whatever is already there. Needs Manim
(optional: `uv run tools/manim_render.py doctor`); a template that plays the clips needs nothing.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "out"
SHAPES = {"16x9": "1920x1080", "9x16": "1080x1920"}
FPS = 30
PEAK_DB = -2.0  # the hit's peak: the level of the Blender ident's hit
# Clicks and whooshes are thin beside a voice: at the same peak the open's loudest 400 ms measured 6 dB under the
# Blender ident's and 7 under narration at -16 LUFS. The open is lifted under a limiter; the close stays quiet.
LIFT_DB = {"open": 5.0, "close": 0.0}

sys.path.insert(0, str(HERE))
import sound  # noqa: E402  (this folder's sound.py)


def run(*cmd) -> bool:
    return subprocess.run([str(c) for c in cmd]).returncode == 0


def gray_frames(clip: Path, w=96, h=96) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(float)


def rest_frame(clip: Path, after: int) -> int | None:
    """The first frame after `after` from which the picture no longer changes: where a title may come in."""
    frames = gray_frames(clip)
    if len(frames) < 2:
        return None
    change = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))  # change[i]: frame i to i + 1
    still = change < max(0.15, change.max() * 0.03)
    for f in range(after, len(frames)):
        if still[f:].all():
            return f
    return None


def ends_on_mark(clip: Path, flat: Path) -> bool:
    """The clip's last frame against a still of the flat mark. H.264 softens edges, so a small difference passes."""
    last, still = gray_frames(clip, 192, 192)[-1], gray_frames(flat, 192, 192)[-1]
    return float(np.abs(last - still).mean()) < 1.0


def mix(clip: Path, events: list, lift: float = 0.0) -> tuple[Path, float]:
    """The clip's sound as a WAV, and the second its loudest moment falls on."""
    seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)],
                                   capture_output=True, text=True, check=True).stdout)
    out = sound.build(events, seconds)
    out = out / np.abs(out).max() * sound.db(PEAK_DB)
    wav = clip.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sound.SR)
        w.writeframes((out * 32767).astype("<i2").tobytes())
    if lift:
        raw = wav.with_suffix(".raw.wav")
        wav.replace(raw)
        limit = f"volume={lift}dB,alimiter=limit={sound.db(PEAK_DB):.3f}:level=disabled:attack=1:release=40"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", limit, "-ar", str(sound.SR), str(wav)], check=True)
        raw.unlink()
    return wav, float(np.abs(out).argmax() / sound.SR)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brand", default="video-toolkit", help="a folder in brands/, for the colours and the mark")
    ap.add_argument("--to", type=Path, help="the ident folder to write (default: brands/<brand>/ident)")
    ap.add_argument("--name", default="manim", help="the ident's name in ident.json")
    ap.add_argument("--open", default="Typed", help="the scene that opens")
    ap.add_argument("--close", default="ChainClose", help="the scene that closes")
    ap.add_argument("--collect-only", action="store_true")
    a = ap.parse_args()
    to = a.to or ROOT / "brands" / a.brand / "ident"
    render = [sys.executable, ROOT / "tools" / "manim_render.py", "render", HERE / "idents.py"]
    runs = [(part, scene, shape) for part, scene in (("open", a.open), ("close", a.close)) for shape in SHAPES]

    failed = []
    if not a.collect_only:
        for shape, size in SHAPES.items():
            run(*render, "Flat", "--brand", a.brand, "--size", size, "--out", OUT / f"flat-{shape}.mp4")
        for part, scene, shape in runs:
            if not run(*render, scene, "--brand", a.brand, "--size", SHAPES[shape], "--out", OUT / f"{a.name}-{part}-{shape}-silent.mp4"):
                failed.append(f"{scene} {shape}: the render")

    to.mkdir(parents=True, exist_ok=True)
    entry: dict = {}
    for part, scene, shape in runs:
        silent = OUT / f"{a.name}-{part}-{shape}-silent.mp4"
        events_file = silent.with_suffix(".events.json")
        if not silent.exists() or not events_file.exists():
            print(f"not rendered yet: {silent}")
            continue
        events = json.loads(events_file.read_text())
        wav, loudest = mix(silent, events, LIFT_DB[part])
        name = f"{a.name}-{part}-{shape}.mp4"
        if not run("ffmpeg", "-v", "error", "-y", "-i", silent, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", to / name):
            failed.append(f"{scene} {shape}: the sound")
            continue
        frames = len(gray_frames(to / name, 8, 8))
        e = entry.setdefault(part, {"made_by": f"examples/manim-ident/build.py ({scene})", "scene": scene, "seconds": round(frames / FPS, 2),
                                    "frames": frames, "fps": FPS, "ground": "light", "files": {}})
        e["files"][shape] = name
        land = next((ev["at"] for ev in events if ev["what"] == "land"), None)
        if land is not None:
            hit = round(land * FPS)
            if abs(loudest - land) > 2 / FPS:  # the sound's loudest moment must be the hit, to within two frames
                failed.append(f"{scene} {shape}: the loudest sound is at {loudest:.2f} s and the mark lands at {land:.2f} s")
            if not ends_on_mark(to / name, OUT / f"flat-{shape}.mp4"):
                failed.append(f"{scene} {shape}: the last frame is not the flat mark")
            if shape == "16x9":
                shutil.copy(wav, to / f"{a.name}-{part}.wav")
                e["sound"] = f"{a.name}-{part}.wav"
                e["hit_frame"] = hit
                rest = rest_frame(to / name, hit)
                if rest is not None:
                    e["title_frame"] = rest
    if not any(k in entry for k in ("open", "close")):
        print("nothing to collect: render first (run without --collect-only)")
        return 1
    for part in ("open", "close"):
        if part in entry and "hit_frame" in entry[part]:
            entry[part]["hit_checked"] = not any(f.startswith(entry[part]["scene"] + " ") for f in failed)

    manifest_file = to / "ident.json"
    manifest = json.loads(manifest_file.read_text()) if manifest_file.exists() else {"idents": {}}
    manifest.setdefault("idents", {})[a.name] = entry  # the other idents in the folder stay as they are
    manifest.setdefault("default", a.name)
    manifest_file.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{a.name}: {sum(len(entry[p]['files']) for p in ('open', 'close') if p in entry)} clips in {to}")
    for part in ("open", "close"):
        if part in entry:
            e = entry[part]
            print(f"  {part}: {e['scene']}, {e['seconds']} s, hit at frame {e.get('hit_frame')}, at rest from {e.get('title_frame')}")
    for f in failed:
        print(f"  FAILED: {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
