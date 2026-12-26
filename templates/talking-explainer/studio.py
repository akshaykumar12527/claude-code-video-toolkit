#!/usr/bin/env python3
"""Review studio: one local page for every gate (scenes → frames → clips → final).

The page records the presenter's clicks; it never generates anything itself. Every click is appended to
review/queue.jsonl, which the agent watches (Monitor on `tail -F`). The agent rewrites the scene from the
note, runs frames.py / clips.py / build.py, and marks the work done with `studio.py done`; the page polls
review/status.json and the media folders and updates in place.

    uv run studio.py new my-topic                 # new project in projects/my-topic (then serve from there)
    uv run studio.py list                         # every talking-explainer project and its stage
    uv run studio.py serve [--port 8765] [--lan]  # start the page (opens the browser); --lan: phones on the same Wi-Fi too
    uv run studio.py done frames M02 M10          # agent: these shots' frames are ready for review
    uv run studio.py fail clips M07 "reason"      # agent: show an error on the card
    uv run studio.py working frames M06 "note"    # agent: the card spins as "regenerating" while it is redone
    uv run studio.py stage clips                  # agent: move the page to a stage
    uv run studio.py done avatar-image            # agent: the avatar photo is checked (fail ... "reason" to refuse it)
    uv run studio.py done avatar-frame hook cta   # agent: avatar frames ready for review (avatar-clip for the clips)
    uv run studio.py analysis analysis.json       # agent: the script's category, emotions, share and save badges
    uv run studio.py show                         # print status
"""
import fcntl
import json
import mimetypes
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path.cwd()
REVIEW = HERE / "review"
STATUS = REVIEW / "status.json"
QUEUE = REVIEW / "queue.jsonl"
STAGES = ["script", "record", "avatar", "scenes", "frames", "clips", "final", "publish"]  # avatar: audio-only takes
PUBLISH = HERE / "publish"
AVATAR = HERE / "avatar"
# Script badges (README "Retention"): the content bucket and the emotions a reel taps, so saves and shares follow.
CATEGORIES = ("educational", "infotainment", "entertainment")
EMOTIONS = ("curiosity", "fear", "protective", "smarter", "surprise", "relief", "anger", "relatable", "nostalgia", "humour", "pride")
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aac", ".flac", ".ogg", ".opus", ".caf", ".aiff", ".aif"}
LAST_AVATAR_DIR = HERE.parent / ".avatar-last"  # the last avatar photo, offered again on the next audio-only video
AVATAR_ITEMS = ("hook", "cta")
FONT_DIR = HERE.parent.parent / "brands" / "akshay-tech-core" / "assets" / "fonts"
FONTS = {"/fonts/archivo.ttf": "Archivo[wdth,wght].ttf", "/fonts/mono.ttf": "JetBrainsMono[wght].ttf"}
SEEDANCE_PER_S = 0.052  # 720p, RunPod docs 2026-11
POD_PER_HR, POD_S_PER_CLIP = 0.79, 80  # default card L40S (community, 2026-11 read); Wan 4-step 720p, estimate


@contextmanager
def locked():
    REVIEW.mkdir(exist_ok=True)
    with open(REVIEW / ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def storyboard() -> dict:
    f = HERE / "storyboard.json"
    return json.loads(f.read_text()) if f.exists() else {"title": HERE.name.replace("-", " "), "shots": []}


def load_status() -> dict:
    if STATUS.exists():
        st = json.loads(STATUS.read_text())
    else:
        st = {"stage": "scenes" if (HERE / "storyboard.json").exists() else "script", "shots": {}}
    for s in storyboard()["shots"]:
        sh = st["shots"].setdefault(s["id"], {})
        for stage in ("scenes", "frames", "clips"):
            sh.setdefault(stage, {"status": "review", "note": "", "error": ""})
        rv = s.get("review", {})
        if rv and sh["scenes"]["status"] == "review" and rv.get("status") == "approved" and not STATUS.exists():
            sh["scenes"]["status"] = "approved"
    return st


def save_status(st: dict) -> None:
    tmp = STATUS.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False))
    tmp.replace(STATUS)


def enqueue(event: dict) -> None:
    event["t"] = time.strftime("%H:%M:%S")
    with open(QUEUE, "a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def script_hash() -> str:
    import hashlib
    f = HERE / "script.md"
    return hashlib.sha1((f.read_text() if f.exists() else "").strip().encode()).hexdigest()[:12]


def load_analysis() -> dict:
    """analysis.json, marked stale when script.md changed after it was written."""
    f = HERE / "analysis.json"
    if not f.exists():
        return {}
    a = json.loads(f.read_text())
    return {**a, "stale": a.get("scriptHash") != script_hash()}


def write_analysis(a: dict) -> None:
    """Check the agent's analysis and stamp it with the script it describes."""
    errs = []
    if a.get("category") not in CATEGORIES:
        errs.append(f"category must be one of {', '.join(CATEGORIES)}")
    ems = a.get("emotions") or []
    if not ems:
        errs.append("name at least one emotion")
    for e in ems:
        if not isinstance(e, dict) or e.get("name") not in EMOTIONS:
            errs.append(f"each emotion is {{name, line}} with name one of {', '.join(EMOTIONS)}: {e}")
    sections = ("hook", "main", "cta")
    for k, v in (a.get("scores") or {}).items():  # {"hook": {"score": 7, "note": "..."}}
        if k not in sections or not isinstance(v, dict) or not isinstance(v.get("score"), int) or not 0 <= v["score"] <= 10:
            errs.append(f"scores.{k} is {{score: 0-10, note}} and the key one of {', '.join(sections)}")
    text = (HERE / "script.md").read_text() if (HERE / "script.md").exists() else ""
    for sg in a.get("suggestions") or []:  # each rewrites one line the presenter can apply with a click
        if sg.get("section") not in sections:
            errs.append(f"suggestion section must be one of {', '.join(sections)}: {sg.get('line', '')[:40]}")
        if not sg.get("line") or text.count(sg["line"]) != 1:
            errs.append(f"suggestion line must appear exactly once in script.md: {sg.get('line', '')[:60]!r}")
        if not sg.get("rewrite") or not sg.get("issue"):
            errs.append(f"suggestion needs issue and rewrite: {sg.get('line', '')[:40]}")
        if sg.get("emotion") and sg["emotion"] not in EMOTIONS:
            errs.append(f"suggestion emotion must be one of {', '.join(EMOTIONS)}")
    if errs:
        sys.exit("analysis refused:\n  " + "\n  ".join(errs))
    a = {k: a.get(k, "") for k in ("category", "emotions", "share", "save", "verdict", "scores", "suggestions")}
    a["scriptHash"] = script_hash()
    (HERE / "analysis.json").write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n")


def mtime(p: Path):
    return int(p.stat().st_mtime) if p.exists() else None


def state() -> dict:
    sb = storyboard()
    with locked():
        st = load_status()
    shots = []
    for s in sb["shots"]:
        i = s["id"]
        shots.append({"id": i, "part": s["part"], "start": s["start"], "end": s["end"], "text": s["text"],
                      "see": s.get("see") or s.get("shot", ""), **st["shots"][i],
                      "media": {"start": mtime(HERE / "frames" / f"{i}_start.png"),
                                "end": mtime(HERE / "frames" / f"{i}_end.png"),
                                "clip": mtime(HERE / "clips" / f"{i}.mp4")}})
    # only AI clips cost anything: clips.py skips the same sources
    todo = [s for s in sb["shots"] if not (HERE / "clips" / f"{s['id']}.mp4").exists() and s.get("clip") != "dissolve"
            and s.get("source") not in ("camera", "broll", "graphic")]
    secs = sum(min(12, max(4, -(-(s["end"] - s["start"]) // 1))) for s in todo)
    cfg = json.loads((HERE / "config.json").read_text()) if (HERE / "config.json").exists() else {}
    if not todo:
        clip_cost = "free"
    elif cfg.get("clipEngine", "wan") == "wan":
        pod = json.loads((REVIEW / "pod.json").read_text()) if (REVIEW / "pod.json").exists() else {}
        per_hr, per_clip = pod.get("pricePerHr", POD_PER_HR), pod.get("sPerClip", POD_S_PER_CLIP)
        mins = len(todo) * per_clip / 60 + (0 if pod else 7)  # + model download when no pod is up yet
        clip_cost = f"≈ {mins:.0f} min of {pod.get('gpu', 'L40S')}, ${mins / 60 * per_hr:.2f}"
    else:
        clip_cost = f"≈ ${secs * SEEDANCE_PER_S:.2f}"
    out = {k: mtime(HERE / "out" / f"{k}.mp4") for k in ("hook", "main", "final", "final.loudnorm", "final.sfx.loudnorm", "recording")}
    meta = json.loads((PUBLISH / "meta.json").read_text()) if (PUBLISH / "meta.json").exists() else {}
    thumbs = [{"name": f.name, "v": mtime(f)} for f in sorted(PUBLISH.glob("thumb_*.png"))] if PUBLISH.exists() else []
    exp = HERE / "exports"
    exports = sorted(str(f.relative_to(HERE)) for f in exp.rglob("*") if f.is_file()) if exp.exists() else []
    script = (HERE / "script.md").read_text() if (HERE / "script.md").exists() else ""
    brief = (HERE / "brief.md").read_text() if (HERE / "brief.md").exists() else ""
    rec = next((f for f in sorted((HERE / "recording").glob("source.*"))), None) if (HERE / "recording").exists() else None
    photo = avatar_photo()
    last = next(iter(sorted(LAST_AVATAR_DIR.glob("avatar.*"))), None) if LAST_AVATAR_DIR.exists() else None
    av = st.get("avatar", {})
    avatar = {"phase": av.get("phase", "image"), "image": av.get("image", {}),
              "photo": f"{photo.name}?v={mtime(photo)}" if photo else None, "last": bool(last),
              "items": {k: {**av.get(k, {}), "frameV": mtime(AVATAR / f"{k}_start.png"), "clipV": mtime(AVATAR / f"{k}.mp4"),
                            "line": avatar_line(k)} for k in AVATAR_ITEMS}}
    return {"title": sb.get("title", ""), "slug": HERE.name, "stage": st["stage"], "shots": shots, "final": st.get("final", {}),
            "script": {**st.get("script", {}), "text": script, "brief": brief, "analysis": load_analysis(),
                       "raw": (HERE / "raw.md").read_text() if (HERE / "raw.md").exists() else ""},
            "record": {**st.get("record", {}), "file": rec.name if rec else None,
                       "kind": "audio" if rec and rec.suffix.lower() in AUDIO_EXT else ("video" if rec else None),
                       "mb": round(rec.stat().st_size / 1e6, 1) if rec else None},
            "avatar": avatar,
            "insta": st.get("insta", {}),
            "edit": {**load_edit(), "render": st.get("edit", {}),
                     "preview": {**st.get("preview", {}), "v": mtime(HERE / "recording" / "preview.mp4")},
                     "enhanceJob": {**st.get("enhance", {}), "v": mtime(HERE / "recording" / "preview_enhanced.mp4")},
                     "sig": timeline_sig(clean_timeline(load_edit()["timeline"], {p["file"]: p for p in load_edit()["parts"]})),
                     "thumbs": sorted(f.name for f in PARTS.glob("*.jpg")) if PARTS.exists() else []},
            "pageV": PAGE_V,
            "clipEstimate": clip_cost, "out": out,
            "publish": {**st.get("publish", {}), "meta": meta, "thumbs": thumbs, "exports": exports}}


# ── Take editor: the presenter uploads one or more pieces, splits, trims, reorders, then renders one take ──
PARTS = HERE / "recording" / "parts"
EDIT = REVIEW / "edit.json"
SPEED_MIN, SPEED_MAX = 0.5, 3.0  # the editor's speed bar; atempo takes this range in one step


def load_edit() -> dict:
    return json.loads(EDIT.read_text()) if EDIT.exists() else {"parts": [], "timeline": []}


def save_edit(ed: dict) -> None:
    REVIEW.mkdir(exist_ok=True)
    tmp = EDIT.with_suffix(".tmp")
    tmp.write_text(json.dumps(ed, indent=1, ensure_ascii=False))
    tmp.replace(EDIT)


def probe(p: Path) -> dict:
    """Duration, kind (video/audio) and display size of a media file; raises if it is not one."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                         capture_output=True, text=True)
    info = json.loads(out.stdout or "{}")
    streams = info.get("streams", [])
    vids = [s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    auds = [s for s in streams if s.get("codec_type") == "audio"]
    dur = float(info.get("format", {}).get("duration") or 0)
    if dur <= 0 or not (vids or auds):
        raise ValueError("not a video or audio file")
    res = {"dur": round(dur, 3), "kind": "video" if vids else "audio", "audio": bool(auds), "w": 0, "h": 0}
    if vids:
        v = vids[0]
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            rot = int(sd.get("rotation", rot) or rot)
        rot = rot or int((v.get("tags") or {}).get("rotate", 0) or 0)
        w, h = int(v.get("width", 0)), int(v.get("height", 0))
        res["w"], res["h"] = (h, w) if abs(rot) % 180 == 90 else (w, h)
    return res


def add_part(path: Path) -> None:
    """Register an uploaded piece and put it at the end of the timeline (caller holds the lock)."""
    info = probe(path)
    if info["kind"] == "video":
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{min(1.0, info['dur'] / 2):.2f}", "-i", str(path),
                        "-frames:v", "1", "-vf", "scale=180:-2", str(path.with_suffix(".jpg"))], capture_output=True)
    ed = load_edit()
    ed["parts"].append({"file": path.name, **info})
    ed["timeline"].append({"id": f"s{int(time.time() * 1000) % 10**9}{len(ed['parts'])}", "file": path.name,
                           "in": 0, "out": info["dur"], "speed": 1, "vol": 1, "flip": False})
    save_edit(ed)
    if info["kind"] == "video":
        import threading
        threading.Thread(target=build_strip, args=(path.name,), daemon=True).start()


STRIP_W, STRIP_H, STRIP_MAX = 54, 96, 600  # one frame per tile, at most 600 tiles a file


def build_strip(name: str) -> None:
    """Filmstrip for the editor's timeline: one small frame every second (or every dur/600 s), tiled in one jpg."""
    with locked():
        part = next((p for p in load_edit()["parts"] if p["file"] == name), None)
    if not part or part.get("kind") != "video" or part.get("strip"):
        return
    src = PARTS / name
    every = max(1.0, part["dur"] / STRIP_MAX)
    n = int(part["dur"] // every) + 1
    out = src.with_name(src.stem + "_strip.jpg")
    vf = (f"fps=1/{every:.3f},scale={STRIP_W}:{STRIP_H}:force_original_aspect_ratio=increase,"
          f"crop={STRIP_W}:{STRIP_H},tile={n}x1,format=yuvj420p")  # mjpeg refuses limited-range yuv
    out.unlink(missing_ok=True)
    # keyframes only is fast (5 min of iPhone HEVC in ~5 s); a file with few keyframes leaves the tile
    # unfilled and writes nothing, so decode every frame then
    for skip in (["-skip_frame", "nokey"], []):
        subprocess.run(["ffmpeg", "-y", "-v", "error", *skip, "-i", str(src), "-an", "-vf", vf, "-frames:v", "1",
                        "-q:v", "5", str(out)], capture_output=True)
        if out.exists():
            break
    else:
        return
    with locked():
        ed = load_edit()
        for p in ed["parts"]:
            if p["file"] == name:
                p["strip"] = {"file": out.name, "n": n, "every": round(every, 3)}
        save_edit(ed)


def backfill_strips() -> None:
    for p in load_edit()["parts"]:
        if p.get("kind") == "video" and not p.get("strip") and (PARTS / p["file"]).exists():
            build_strip(p["file"])


def next_part_path(name: str) -> Path:
    PARTS.mkdir(parents=True, exist_ok=True)
    n = len([f for f in PARTS.iterdir() if f.suffix != ".jpg"]) + 1
    stem, ext = Path(name).stem, (Path(name).suffix or ".mp4").lower()
    return PARTS / f"{n:02d}_{re.sub(r'[^A-Za-z0-9_-]', '_', stem)[:40]}{ext}"


PAUSE_MIN = 0.4  # seconds of silence in the source that count as a pause


def detect_pauses(f: Path) -> list:
    """Silences of PAUSE_MIN or more in a file, as [[start, end], ...] in source seconds. The threshold follows the
    take: 22 dB under its speech level (integrated loudness), so a quiet room and a loud one both work."""
    try:
        speech = float(measure_loudness(f)["input_i"])
    except (ValueError, KeyError):
        return []
    noise = min(-30.0, max(-65.0, speech - 22))
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-vn", "-af",
                          f"silencedetect=noise={noise:.1f}dB:d={PAUSE_MIN}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    out, start = [], None
    for line in err.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            out.append([round(start, 3), round(float(m.group(1)), 3)])
            start = None
    if start is not None:  # silent to the end of the file
        out.append([round(start, 3), probe(f)["dur"]])
    return out


def find_pauses() -> dict:
    """⏸ Pauses: the silences in every uploaded piece with sound, measured once a file and kept in edit.json."""
    with locked():
        parts = [p for p in load_edit()["parts"] if p.get("audio") and "pauses" not in p]
    found = {p["file"]: detect_pauses(PARTS / p["file"]) for p in parts if (PARTS / p["file"]).exists()}
    with locked():
        ed = load_edit()
        for p in ed["parts"]:
            if p["file"] in found:
                p["pauses"] = found[p["file"]]
        save_edit(ed)
        return {p["file"]: p.get("pauses", []) for p in ed["parts"]}


def clean_timeline(tl: list, parts: dict) -> list:
    """Keep only valid segments, with their numbers clamped to the source file."""
    out = []
    for s in tl or []:
        p = parts.get(s.get("file"))
        if not p:
            continue
        a = max(0.0, float(s.get("in", 0)))
        b = min(p["dur"], float(s.get("out", p["dur"])))
        if b - a < 0.1:
            continue
        sp = round(min(SPEED_MAX, max(SPEED_MIN, float(s.get("speed", 1)))) * 20) / 20  # steps of 0.05
        out.append({"id": str(s.get("id") or f"s{len(out)}")[:40], "file": p["file"], "in": round(a, 3),
                    "out": round(b, 3), "speed": sp,
                    "vol": round(min(2.0, max(0.0, float(s.get("vol", 1)))), 2), "flip": bool(s.get("flip")),
                    **({"g": str(s["g"])[:40]} if s.get("g") else {}),  # g: pieces joined into one (cuts inside kept)
                    **({"pause": True} if s.get("pause") else {})})  # pause: a silence ⏸ Pauses split out, to review
    return out


def set_render(key: str = "edit", **kw) -> None:
    with locked():
        st = load_status()
        st[key] = {**st.get(key, {}), **kw}
        save_status(st)


XFADE = 0.08  # s of sound overlap at every join, so the pieces run together like one shot (no click, no jump in room tone)


def timeline_sig(segs: list) -> str:
    import hashlib
    return hashlib.sha1(json.dumps(segs, sort_keys=True).encode()).hexdigest()[:10]


def join_cmd(segs: list, parts: dict, out: Path, audio_only: bool, preview: bool) -> list:
    """ffmpeg command joining the timeline. Video pieces are hard cuts (as filmed); the sound of each piece runs
    XFADE past its cut (into the footage that was cut out) and crossfades into the next, so the total length and
    the lip sync stay exact while the joins are blended."""
    n = len(segs)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1"]
    for i, s in enumerate(segs):
        ext = XFADE * s["speed"] if i < n - 1 else 0  # read a little past the cut for the crossfade
        dur = min(parts[s["file"]]["dur"], s["out"] + ext) - s["in"]
        cmd += ["-ss", f"{s['in']:.3f}", "-t", f"{dur:.3f}", "-i", str(PARTS / s["file"])]
    first = next(parts[s["file"]] for s in segs)
    W, H = first["w"], first["h"]
    cap = 960 if preview else 1920
    k = min(1.0, cap / max(W, H or 1)) if W else 1
    W, H = int(W * k) // 2 * 2, int(H * k) // 2 * 2
    fl, vp = [], ""
    for i, s in enumerate(segs):
        sp = s["speed"]
        nf = max(1, round((s["out"] - s["in"]) / sp * 30))  # whole frames, and the sound cut to the same length,
        d = nf / 30                                          # so picture and sound never drift apart over many cuts
        ad = d + (XFADE if i < n - 1 else 0)
        if not audio_only:
            fl.append(f"[{i}:v]setpts=(PTS-STARTPTS)/{sp},fps=30,trim=end_frame={nf},{'hflip,' if s['flip'] else ''}"
                      f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,"
                      f"setsar=1,format=yuv420p[v{i}]")
            vp += f"[v{i}]"
        if parts[s["file"]]["audio"]:
            fl.append(f"[{i}:a]asetpts=PTS-STARTPTS,atempo={sp},volume={s['vol']},aresample=48000,"
                      f"aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=duration={ad:.3f}[a{i}]")
        else:
            fl.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={ad:.3f}[a{i}]")
    last = "a0"
    for i in range(1, n):  # equal-power crossfade at every join
        fl.append(f"[{last}][a{i}]acrossfade=d={XFADE}:c1=qsin:c2=qsin[x{i}]")
        last = f"x{i}"
    if audio_only:
        cmd += ["-filter_complex", ";".join(fl), "-map", f"[{last}]", "-c:a", "aac", "-b:a", "192k"]
    else:
        fl.append(f"{vp}concat=n={n}:v=1:a=0[v]")
        enc = (["-preset", "ultrafast", "-crf", "28"] if preview else ["-preset", "veryfast", "-crf", "18"])
        cmd += ["-filter_complex", ";".join(fl), "-map", "[v]", "-map", f"[{last}]", "-c:v", "libx264", *enc,
                "-c:a", "aac", "-b:a", "128k" if preview else "192k", "-movflags", "+faststart"]
    return cmd + [str(out)]


def run_join(cmd: list, total: float, key: str) -> None:
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    last = 0.0
    for line in pr.stdout:
        if line.startswith("out_time_us=") and line.strip()[12:].isdigit():
            pct = min(99, int(int(line.strip()[12:]) / 1e6 / max(total, 0.1) * 100))
            if time.time() - last > 1:
                set_render(key, progress=pct)
                last = time.time()
    err = pr.stderr.read()
    if pr.wait() != 0:
        raise RuntimeError("ffmpeg failed: " + err.strip()[-300:])


def check_timeline(segs: list, parts: dict) -> bool:
    """Raise if the timeline can't be joined; return True when it is audio only."""
    if not segs:
        raise ValueError("The timeline is empty: upload a video first.")
    kinds = {parts[s["file"]]["kind"] for s in segs}
    if len(kinds) > 1:
        raise ValueError("The timeline mixes videos and audio-only files: use only videos, or only audio.")
    return kinds == {"audio"}


def render_preview() -> None:
    """Merge the timeline into recording/preview.mp4 (small, fast) to watch it in one go before using it."""
    ed = load_edit()
    parts = {p["file"]: p for p in ed["parts"]}
    segs = clean_timeline(ed["timeline"], parts)
    try:
        audio_only = check_timeline(segs, parts)
        rd = HERE / "recording"
        tmp = rd / "preview_render.mp4"
        run_join(join_cmd(segs, parts, tmp, audio_only, preview=True),
                 sum((s["out"] - s["in"]) / s["speed"] for s in segs), "preview")
        tmp.replace(rd / "preview.mp4")
    except Exception as e:  # noqa: BLE001  shown on the page
        set_render("preview", status="error", error=str(e), progress=0)
        return
    set_render("preview", status="done", error="", progress=100, sig=timeline_sig(segs))


# ── ✨ Auto enhance: measure the merged take, then fix sound (voice clean-up + -14 LUFS) and picture (exposure,
# contrast, colour, light sharpening) by what was measured. Same voice chain as build.py.
VOICE_CHAIN = ("highpass=f=80,afftdn=nr=12:nf=-50:tn=1,equalizer=f=220:t=q:w=1:g=-2,"
               "equalizer=f=3500:t=q:w=1.2:g=2.5,acompressor=threshold=-24dB:ratio=2:attack=10:release=200:makeup=1")
LUFS, TRUE_PEAK = -14, -1.5  # YouTube, Instagram and TikTok all play speech at about -14 LUFS


def measure_loudness(f: Path, chain: str = "") -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-vn", "-af",
                        (chain + "," if chain else "") + f"loudnorm=I={LUFS}:TP={TRUE_PEAK}:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    return json.loads(r[r.rindex("{"):r.rindex("}") + 1])


def audio_fix(f: Path) -> str:
    """Voice chain, then plain gain to -14 LUFS and a peak limiter. Not loudnorm: a quiet take needs so much gain
    (+13 dB on the first real one) that loudnorm falls back to its dynamic mode and flattens the speech (loudness
    range 2.7 LU, where natural speech is 4 to 8), which sounds loud even at the right level."""
    j = measure_loudness(f, VOICE_CHAIN)
    gain = LUFS - float(j["input_i"])
    return VOICE_CHAIN + f",volume={gain:.2f}dB,aresample=48000,alimiter=limit=0.79:level=false:attack=5:release=50"


def picture_fix(f: Path) -> tuple:
    """Brightness, contrast and colour of the presenter's face (the middle of a 9:16 talking head), one frame a
    second, and the smallest eq that brings each into a good range. A white wall would make the whole frame read
    bright and grey, so only the face is measured, and a value already in range is left alone."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-an", "-vf",
                        "fps=1,crop=iw*0.36:ih*0.28:iw*0.24:ih*0.32,scale=120:-2,signalstats,metadata=print:file=-",
                        "-f", "null", "-"], capture_output=True, text=True).stdout
    v = {}
    for k in ("YAVG", "YLOW", "YHIGH", "SATAVG"):
        xs = [float(x) for x in re.findall(rf"lavfi\.signalstats\.{k}=([\d.]+)", r)]
        v[k] = sum(xs) / len(xs) if xs else None
    if v["YAVG"] is None:
        return "", v, {}
    clamp = lambda x, a, b: max(a, min(b, x))
    y, spread, sat = v["YAVG"], v["YHIGH"] - v["YLOW"], v["SATAVG"]
    b = (105 - y) / 255 * 0.8 if y < 105 else (-(y - 170) / 255 * 0.8 if y > 170 else 0)   # face 41-67 % is fine
    c = 1 + (110 - spread) / 300 if spread < 110 else (1 - (spread - 200) / 400 if spread > 200 else 1)
    sa = 1 + (26 - sat) / 60 if sat < 26 else (1 - (sat - 45) / 100 if sat > 45 else 1)   # skin ~26-45
    adj = {"brightness": round(clamp(b, -0.06, 0.08), 3), "contrast": round(clamp(c, 0.95, 1.12), 3),
           "saturation": round(clamp(sa, 0.9, 1.2), 3)}
    eq = (f"eq=brightness={adj['brightness']}:contrast={adj['contrast']}:saturation={adj['saturation']},"
          if adj != {"brightness": 0, "contrast": 1, "saturation": 1} else "") + "unsharp=5:5:0.4:3:3:0"
    return eq, v, adj


def enhance_report(before: dict, after: dict, v: dict, adj: dict) -> list:
    pct = lambda x: f"{'+' if x >= 0 else ''}{round(x * 100)}%"
    lines = [f"Loudness {float(before['input_i']):.1f} → {float(after['input_i']):.1f} LUFS (target {LUFS}, the level "
             f"YouTube and Instagram play speech at); peak {float(before['input_tp']):.1f} → {float(after['input_tp']):.1f} dBTP",
             "Voice: rumble below 80 Hz cut, background hiss reduced, less boom at 220 Hz, more clarity at 3.5 kHz, "
             "gentle compression so quiet words aren't lost"]
    if adj:
        bits = [f"brightness {pct(adj['brightness'])}" if abs(adj["brightness"]) >= 0.005 else "",
                f"contrast {pct(adj['contrast'] - 1)}" if abs(adj["contrast"] - 1) >= 0.005 else "",
                f"colour {pct(adj['saturation'] - 1)}" if abs(adj["saturation"] - 1) >= 0.005 else ""]
        bits = [b for b in bits if b]
        lines.append(f"Picture (measured on your face): brightness {v['YAVG'] / 2.55:.0f}%, contrast spread "
                     f"{v['YHIGH'] - v['YLOW']:.0f}, colour {v['SATAVG']:.0f}: " +
                     (", ".join(bits) + ", light sharpening" if bits else "already well exposed, only light sharpening"))
    return lines


def render_enhance() -> None:
    """Merge (if the preview is stale), measure, and make recording/preview_enhanced.mp4 to compare with the original."""
    ed = load_edit()
    parts = {p["file"]: p for p in ed["parts"]}
    segs = clean_timeline(ed["timeline"], parts)
    sig = timeline_sig(segs)
    rd = HERE / "recording"
    try:
        with locked():
            pv = load_status().get("preview", {})
        if pv.get("sig") != sig or not (rd / "preview.mp4").exists():
            set_render("enhance", step="Merging the whole take", progress=0)
            render_preview()
            with locked():
                pv = load_status().get("preview", {})
            if pv.get("status") != "done":
                raise RuntimeError(pv.get("error") or "the merge failed")
        src = rd / "preview.mp4"
        set_render("enhance", step="Measuring loudness, brightness and colour", progress=0)
        audio_only = check_timeline(segs, parts)
        before = measure_loudness(src)
        eq, v, adj = ("", {}, {}) if audio_only else picture_fix(src)
        af = audio_fix(src)
        set_render("enhance", step="Making the enhanced version", progress=0)
        tmp = rd / "preview_enhanced_render.mp4"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostats", "-progress", "pipe:1", "-i", str(src),
               "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "128k"]
        cmd += (["-vf", eq, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26"] if eq else ["-c:v", "copy"])
        run_join(cmd + ["-movflags", "+faststart", str(tmp)],
                 sum((x["out"] - x["in"]) / x["speed"] for x in segs), "enhance")
        tmp.replace(rd / "preview_enhanced.mp4")
        after = measure_loudness(rd / "preview_enhanced.mp4")
        report = enhance_report(before, after, v, adj)
        with locked():
            e2 = load_edit()
            e2["enhance"] = {**e2.get("enhance", {"on": True}), "eq": eq, "adj": adj, "report": report}
            save_edit(e2)
    except Exception as e:  # noqa: BLE001  shown on the page
        set_render("enhance", status="error", error=str(e), progress=0)
        return
    set_render("enhance", status="done", error="", progress=100, sig=sig, step="")


def enhance_file(src: Path, dst: Path, audio_only: bool, eq: str) -> None:
    """The final take with the enhancement: two-pass loudness on this file, the picture eq measured on the preview."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-af", audio_fix(src),
           "-ar", "48000", "-c:a", "aac", "-b:a", "192k"]
    if audio_only:
        cmd += ["-vn"]
    else:
        cmd += (["-vf", eq, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"] if eq
                else ["-c:v", "copy"])
    r = subprocess.run(cmd + ["-movflags", "+faststart", str(dst)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("enhance failed: " + r.stderr.strip()[-300:])


def render_edit() -> None:
    """Join the timeline into recording/source.* with ffmpeg, then hand it to the agent as a new take."""
    ed = load_edit()
    parts = {p["file"]: p for p in ed["parts"]}
    segs = clean_timeline(ed["timeline"], parts)
    try:
        audio_only = check_timeline(segs, parts)
        rd = HERE / "recording"
        total = sum((s["out"] - s["in"]) / s["speed"] for s in segs)
        s0, p0 = segs[0], parts[segs[0]["file"]]
        untouched = (len(segs) == 1 and s0["in"] <= 0.05 and s0["out"] >= p0["dur"] - 0.05 and s0["speed"] == 1
                     and s0["vol"] == 1 and not s0["flip"])
        if untouched:  # one piece, nothing changed: use the file as it is (no re-encode)
            import shutil
            ext = Path(s0["file"]).suffix.lower()
            tmp = rd / f"edit_render{ext}"
            shutil.copy(PARTS / s0["file"], tmp)
        else:
            ext = ".m4a" if audio_only else ".mp4"
            tmp = rd / f"edit_render{ext}"
            run_join(join_cmd(segs, parts, tmp, audio_only, preview=False), total, "edit")
        enh = ed.get("enhance", {})
        enhanced = bool(enh.get("on") and enh.get("report"))
        if enhanced:
            set_render(progress=99)
            ext = ".m4a" if audio_only else ".mp4"
            tmp2 = rd / f"edit_enhanced{ext}"
            enhance_file(tmp, tmp2, audio_only, enh.get("eq", ""))
            tmp.unlink()
            tmp = tmp2
        for old in rd.glob("source.*"):
            old.unlink()
        tmp.replace(rd / f"source{ext}")
        if enhanced:  # build.py reads this: the voice is already cleaned and at -14 LUFS
            (rd / "source.enhanced.json").write_text(json.dumps({"lufs": LUFS, "eq": enh.get("eq", "")}))
    except Exception as e:  # noqa: BLE001  shown on the page
        set_render(status="error", error=str(e), progress=0)
        return
    set_render(status="done", error="", progress=100)
    what = ("untouched upload" if untouched else f"edited take: {len(segs)} pieces, {total:.1f} s, sound blended at the joins") + \
        (", auto-enhanced (voice cleaned, -14 LUFS, picture checked)" if enhanced else "")
    act({"stage": "record", "action": "recording-uploaded", "note": what})


def avatar_photo():
    rd = HERE / "recording"
    return next(iter(sorted(rd.glob("avatar.*"))), None) if rd.exists() else None


def avatar_line(name: str) -> str:
    """The script words the avatar speaks in that part (the hook, or the CTA)."""
    txt = (HERE / "script.md").read_text() if (HERE / "script.md").exists() else ""
    m = re.search(rf"\[{name}\]\s*(.*?)(?=\n\[|\Z)", txt, re.S | re.I)
    return " ".join(m.group(1).split()) if m else ""


def avatar_card(st: dict, name: str, kind: str) -> dict:
    return st.setdefault("avatar", {}).setdefault(name, {}).setdefault(kind, {"status": "review", "note": "", "error": ""})


def advance(st: dict, stage: str) -> None:
    """Move to the stage after `stage`; cards of a generating stage start as pending (the agent picks them up)."""
    nxt = STAGES[STAGES.index(stage) + 1]
    st["stage"] = nxt
    if nxt in ("frames", "clips"):
        for sh in st["shots"].values():
            if sh[nxt]["status"] != "approved":
                sh[nxt]["status"] = "pending"


def act(body: dict) -> dict:
    stage, sid, action, note = body.get("stage"), body.get("id"), body.get("action"), (body.get("note") or "").strip()
    if action == "edit-pauses":  # the page splits them out itself; ffmpeg runs outside the lock
        return {"ok": True, "pauses": find_pauses()}
    with locked():
        st = load_status()
        if action in ("regen", "approve") and sid in st["shots"]:
            card = st["shots"][sid][stage]
            card["note"], card["error"] = note, ""
            card["status"] = "pending" if action == "regen" else "approved"
            if action == "regen" and stage == "scenes":  # the scene changes, so its frames and clip are stale
                for later in ("frames", "clips"):
                    st["shots"][sid][later]["status"] = "review"
            if action == "approve" and stage == st["stage"] and all(
                    sh[stage]["status"] == "approved" for sh in st["shots"].values()):
                advance(st, stage)  # the last card approved: move on without a separate click
                action = "approve-stage"
        elif action == "approve-stage":
            for sh in st["shots"].values():  # "Approve all" approves every card that is not being reworked
                if sh[stage]["status"] != "pending":
                    sh[stage]["status"] = "approved"
            advance(st, stage)
        elif action == "brief-request":  # explain the concept before the presenter writes anything
            st["script"] = {**st.get("script", {}), "briefStatus": "pending", "topic": (body.get("topic") or "").strip(),
                            "note": note}
        elif action == "raw-save":
            (HERE / "raw.md").write_text((body.get("text") or "").strip() + "\n")
        elif action in ("script-draft", "script-regen"):
            if action == "script-regen" and body.get("text"):  # rework the presenter's edited version, not the old one
                (HERE / "script.md").write_text(body["text"].strip() + "\n")
            st["script"] = {**st.get("script", {}), "status": "pending", "note": note, "error": ""}
            if action == "script-draft":  # the raw inputs live in raw.md; the concept topic stays as it was
                (HERE / "raw.md").write_text((body.get("topic") or "").strip() + "\n")
        elif action == "script-save":
            (HERE / "script.md").write_text((body.get("text") or "").strip() + "\n")
        elif action == "script-analyse":  # badge the saved script again (category, emotions, share, save)
            if body.get("text"):
                (HERE / "script.md").write_text(body["text"].strip() + "\n")
            st["script"] = {**st.get("script", {}), "analysisStatus": "pending", "error": ""}
        elif action == "script-approve":
            if body.get("text"):
                (HERE / "script.md").write_text(body["text"].strip() + "\n")
            st["script"] = {**st.get("script", {}), "status": "approved", "error": ""}
            if STAGES.index(st["stage"]) < STAGES.index("record"):
                st["stage"] = "record"
        elif action in ("recording-uploaded", "recording-path"):
            st["record"] = {**st.get("record", {}), "status": "pending", "note": note, "error": ""}
        elif action == "avatar-use-last":  # copy the last avatar photo into this project
            import shutil
            last = next(iter(sorted(LAST_AVATAR_DIR.glob("avatar.*"))), None)
            if last:
                (HERE / "recording").mkdir(exist_ok=True)
                for old in (HERE / "recording").glob("avatar.*"):
                    old.unlink()
                shutil.copy(last, HERE / "recording" / last.name)
                action, note = "avatar-image", "last avatar image"
            st["avatar"] = {"phase": "image", "image": {"status": "pending", "note": note, "error": ""}}
        elif action == "avatar-image":  # photo uploaded, or "use last avatar image"
            st["avatar"] = {"phase": "image", "image": {"status": "pending", "note": note, "error": ""}}
        elif action in ("avatar-regen", "avatar-approve") and sid in AVATAR_ITEMS:
            av = st.setdefault("avatar", {})
            kind = "frame" if av.get("phase") == "frames" else "clip"
            card = avatar_card(st, sid, kind)
            card.update({"note": note, "error": "", "status": "pending" if action == "avatar-regen" else "approved"})
            if action == "avatar-approve" and all(avatar_card(st, k, kind)["status"] == "approved" for k in AVATAR_ITEMS):
                if kind == "frame":  # both frames approved: the agent starts the pod and renders the clips
                    av["phase"] = "clips"
                    for k in AVATAR_ITEMS:
                        avatar_card(st, k, "clip")["status"] = "pending"
                    action = "avatar-clips"
                else:  # both clips approved: on to the scenes; the agent terminates the avatar pod
                    av["phase"] = "done"
                    st["stage"] = "scenes"
                    action = "avatar-approve-all"
        elif action == "avatar-reject":  # "I'll record myself": back to the upload, the avatar work is dropped
            st["avatar"] = {"phase": "rejected"}
            st["record"] = {**st.get("record", {}), "status": "review", "note": "", "error": ""}
            st["stage"] = "record"
        elif action == "final-note":
            st["final"] = {"status": "pending", "note": note}
        elif action == "final-approve":
            st["final"] = {"status": "approved", "note": note}
            st["stage"] = "publish"
            st["publish"] = {**st.get("publish", {}), "status": "pending", "note": "", "error": ""}
        elif action == "pick":  # chosen thumbnail; no agent work needed
            st["publish"] = {**st.get("publish", {}), "choice": sid}
        elif action == "publish-text":  # the presenter edited title / caption / keywords / hashtags directly
            PUBLISH.mkdir(exist_ok=True)
            meta = json.loads((PUBLISH / "meta.json").read_text()) if (PUBLISH / "meta.json").exists() else {}
            meta.update(body.get("meta") or {})
            (PUBLISH / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
        elif action == "thumb-regen":  # one thumbnail, with the presenter's note
            pub = st.setdefault("publish", {})
            pub.setdefault("thumbPending", {})[sid] = note
        elif action in ("publish-regen", "export"):
            if body.get("meta"):  # unsaved edits in the boxes go into the export too
                PUBLISH.mkdir(exist_ok=True)
                meta = json.loads((PUBLISH / "meta.json").read_text()) if (PUBLISH / "meta.json").exists() else {}
                meta.update(body["meta"])
                (PUBLISH / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
            st["publish"] = {**st.get("publish", {}), "status": "pending" if action == "publish-regen" else "exporting",
                             "note": note, "error": ""}
        elif action == "edit-save":  # the editor's timeline (split, trim, order, speed, volume, mirror)
            ed = load_edit()
            ed["timeline"] = clean_timeline(body.get("timeline"), {p["file"]: p for p in ed["parts"]})
            save_edit(ed)
        elif action == "edit-import":  # put the take already uploaded into the editor
            import shutil
            src = next(iter(sorted((HERE / "recording").glob("source.*"))), None)
            if src:
                dest = next_part_path("take" + src.suffix)
                shutil.copy(src, dest)
                add_part(dest)
        elif action == "edit-render":
            if st.get("edit", {}).get("status") == "rendering":
                return {"ok": False, "error": "already rendering"}
            st["edit"] = {"status": "rendering", "progress": 0, "error": ""}
        elif action == "edit-enhance":  # ✨ Auto: measure and enhance, to compare with the original
            if st.get("enhance", {}).get("status") == "rendering":
                return {"ok": False, "error": "already enhancing"}
            st["enhance"] = {**st.get("enhance", {}), "status": "rendering", "progress": 0, "error": "", "step": "Starting"}
            ed = load_edit()
            ed["enhance"] = {**ed.get("enhance", {}), "on": True}
            save_edit(ed)
        elif action == "edit-enhance-use":  # use the enhancement in the take, or not
            ed = load_edit()
            ed["enhance"] = {**ed.get("enhance", {}), "on": bool(body.get("on"))}
            save_edit(ed)
        elif action == "edit-preview":  # merge everything into one preview video to watch in one go
            if st.get("preview", {}).get("status") == "rendering":
                return {"ok": False, "error": "already merging"}
            st["preview"] = {**st.get("preview", {}), "status": "rendering", "progress": 0, "error": ""}
        elif action in ("insta-request", "insta-use"):  # 📱 edit the take in the Edits app (agent builds / exports it)
            st["insta"] = {**st.get("insta", {}), "status": "pending", "error": "",
                           "phase": "build" if action == "insta-request" else "export", "note": note}
        elif action == "goto":
            st["stage"] = stage
        save_status(st)
    if action in ("edit-render", "edit-preview", "edit-enhance"):
        import threading
        threading.Thread(target={"edit-render": render_edit, "edit-preview": render_preview,
                                 "edit-enhance": render_enhance}[action], daemon=True).start()
    if action not in ("goto", "pick", "publish-text", "script-save", "raw-save", "edit-save", "edit-import",
                      "edit-render", "edit-preview", "edit-enhance", "edit-enhance-use"):
        ev = {"stage": stage, "id": sid, "action": action, "note": note}
        if action in ("script-draft", "brief-request"):
            ev["topic"] = (body.get("topic") or "").strip()
        enqueue(ev)
    return {"ok": True}


def mark(stage: str, ids: list, status: str, error: str = "") -> None:
    with locked():
        st = load_status()
        if stage == "thumb":  # studio.py done thumb thumb_a.png
            pend = st.setdefault("publish", {}).setdefault("thumbPending", {})
            for i in ids:
                pend.pop(i, None)
            ids = []
        elif stage == "avatar-image":  # studio.py done avatar-image  (photo checked, frames are being made)
            av = st.setdefault("avatar", {})
            av["image"] = {**av.get("image", {}), "status": "approved" if status == "review" and not error else "review",
                           "error": error}
            if not error:
                av["phase"] = "frames"
                for k in AVATAR_ITEMS:
                    avatar_card(st, k, "frame")["status"] = "pending"
            ids = []
        elif stage in ("avatar-frame", "avatar-clip"):  # studio.py done avatar-frame hook cta
            for i in ids:
                avatar_card(st, i, stage.split("-")[1]).update({"status": status, "error": error})
            ids = []
        elif stage == "analysis":  # studio.py analysis file.json (or fail analysis "reason")
            st.setdefault("script", {}).update({"analysisStatus": status, "error": error})
        elif stage == "brief":  # studio.py done brief
            st.setdefault("script", {}).update({"briefStatus": status, "error": error})
        elif stage == "insta":  # studio.py done insta "Edits project name"
            st["insta"] = {**st.get("insta", {}), "status": status, "error": error,
                           **({"project": ids[0]} if ids else {})}
            ids = []
        elif stage in ("final", "publish", "script", "record"):
            st[stage] = {**st.get(stage, {}), "status": status, "error": error}
        for i in ids:
            st["shots"][i][stage].update({"status": status, "error": error})
        save_status(st)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            b = PAGE.replace("__PAGE_V__", PAGE_V).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if path == "/api/state":
            return self._json(state())
        if path in FONTS:  # the brand fonts; without them the page falls back to the system font
            f = FONT_DIR / FONTS[path]
            if not f.is_file():
                return self._json({"error": "not found"}, 404)
            b = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "font/ttf")
            self.send_header("Cache-Control", "max-age=86400")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        f = (HERE / path.lstrip("/")).resolve()
        ok = (re.match(r"^/(frames|clips|out|publish|exports|avatar)/[\w.\-/]+$", path)
              or re.match(r"^/recording/(avatar|source|preview|preview_enhanced)\.\w+$", path) or re.match(r"^/recording/parts/[\w.\-]+$", path))
        if not ok or ".." in path or not f.is_file():
            return self._json({"error": "not found"}, 404)
        size = f.stat().st_size
        rng = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        a, b = 0, size - 1
        if rng:  # Safari needs ranges to play video
            a = int(rng.group(1) or 0)
            b = int(rng.group(2)) if rng.group(2) else size - 1
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(a)
            left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_POST(self):
        if self.path == "/api/upload-part":  # one piece of the take, for the editor (several may follow)
            dest = next_part_path(os.path.basename(self.headers.get("X-Filename", "take.mp4")))
            left = int(self.headers.get("Content-Length", 0))
            with open(dest, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            try:
                with locked():
                    add_part(dest)
            except ValueError as e:
                dest.unlink(missing_ok=True)
                return self._json({"ok": False, "error": f"{dest.name}: {e}"}, 400)
            return self._json({"ok": True})
        if self.path in ("/api/upload", "/api/upload-avatar"):  # the take (video or audio), or the avatar photo
            is_photo = self.path == "/api/upload-avatar"
            name = os.path.basename(self.headers.get("X-Filename", "avatar.png" if is_photo else "take.mp4"))
            ext = (Path(name).suffix or (".png" if is_photo else ".mp4")).lower()
            stem = "avatar" if is_photo else "source"
            (HERE / "recording").mkdir(exist_ok=True)
            for old in (HERE / "recording").glob(f"{stem}.*"):
                old.unlink()
            left = int(self.headers.get("Content-Length", 0))
            with open(HERE / "recording" / f"{stem}{ext}", "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            if is_photo:  # keep a copy for the next audio-only video ("use last avatar image")
                import shutil
                LAST_AVATAR_DIR.mkdir(exist_ok=True)
                for old in LAST_AVATAR_DIR.glob("avatar.*"):
                    old.unlink()
                shutil.copy(HERE / "recording" / f"avatar{ext}", LAST_AVATAR_DIR / f"avatar{ext}")
                return self._json(act({"stage": "avatar", "action": "avatar-image", "note": name}))
            return self._json(act({"stage": "record", "action": "recording-uploaded", "note": name}))
        if self.path != "/api/action":
            return self._json({"error": "not found"}, 404)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        return self._json(act(body))


PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Studio</title><style>
@font-face{font-family:Archivo;src:url(/fonts/archivo.ttf);font-weight:100 900;font-display:swap}
@font-face{font-family:"JetBrains Mono";src:url(/fonts/mono.ttf);font-weight:100 800;font-display:swap}
/* Brand black, cream and orange. Orange (--acc) marks two things only: the current step and the page's main button.
   Text sizes 12 13 14 16 20; corners 4 8 12; spacing on a 4px grid. */
:root{color-scheme:dark;--bg:#141414;--card:#1B1A18;--raise:#262522;--field:#121211;--line:#33312D;--ink:#F3F0E8;--dim:#A8A39A;--acc:#FF5A1F;--on:#141414;--ok:#4CC38A;--warn:#E3B341;--err:#F0716B;
 --sans:Archivo,system-ui,sans-serif;--mono:"JetBrains Mono",ui-monospace,Menlo,monospace;--ease:cubic-bezier(.22,1,.36,1)}
*{box-sizing:border-box} body{background:var(--bg);color:var(--ink);font:400 14px/20px var(--sans);margin:0}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:12px 24px 0;z-index:7}
.bar{display:flex;gap:12px;align-items:center;min-height:36px} h1{font-size:20px;line-height:28px;font-weight:600;margin:0;flex:1}
h3{font-size:16px;line-height:24px;font-weight:600} h4{font-size:14px;font-weight:600} b{font-weight:600}
.i{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;vertical-align:-3px}
button,a.dl{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:36px;background:var(--ink);color:var(--on);border:1px solid transparent;border-radius:8px;padding:7px 12px;font:600 14px/20px var(--sans);cursor:pointer;text-decoration:none;white-space:nowrap;
 transition:background-color .15s var(--ease),border-color .15s var(--ease),color .15s var(--ease)}
button:hover{background:#fff} button.go{background:var(--acc)} button.go:hover{background:#FF7440}
button.ghost,a.dl{background:transparent;color:var(--ink);border-color:var(--line);font-weight:500} button.ghost:hover,a.dl:hover{background:var(--raise);border-color:#45423C}
button.sm{min-height:28px;padding:3px 12px;font-size:13px}
button:disabled,button:disabled:hover{opacity:.4;cursor:default}
:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.steps{display:flex;gap:4px;margin-top:4px}
.step,.step:hover{background:none;color:var(--dim);border:0;border-bottom:2px solid transparent;border-radius:0;padding:8px 12px;font-weight:500;gap:4px} .step:hover{color:var(--ink)}
.step:first-child{margin-left:-12px} .step.on,.step.on:hover{color:var(--ink);border-bottom-color:var(--acc)} .step.done{color:var(--dim)} .step.done .i{color:var(--ok)} .step.done:hover{color:var(--ink)} .step:focus-visible{outline-offset:-2px}
main{max-width:980px;margin:0 auto;padding:12px 24px 80px} .info{color:var(--dim);font-size:14px}
.part{color:var(--ink);font-size:16px;line-height:24px;font-weight:600;margin:28px 0 8px} .part span{color:var(--dim);font-weight:400;font-size:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:12px 0;position:relative}
.card .card{background:var(--field);border-radius:8px} .card.error{border-color:var(--err)}
.meta{display:flex;gap:12px;align-items:center;font-size:13px;color:var(--dim);min-height:24px} .id{color:var(--ink);font-weight:600;font-size:14px}
.tc{font-family:var(--mono);font-size:12px;font-variant-numeric:tabular-nums}
.say{color:var(--dim);margin:4px 0;font-size:16px;line-height:24px} .see{margin:4px 0 12px;font-size:16px;line-height:24px}
.media{display:flex;gap:12px;margin:8px 0 12px} .media figure{margin:0;flex:1;max-width:300px} .media img,.media video{width:100%;border-radius:8px;display:block;background:#000}
figcaption{color:var(--dim);font-size:12px;line-height:16px;text-align:center;padding:4px 0}
.pick{cursor:pointer;border-radius:8px;outline:1px solid var(--line)} .pick:hover{outline-color:var(--dim)} .pick.on{outline:2px solid var(--ink)} .pick.on figcaption{color:var(--ink)}
.ph-box{position:relative;border-radius:8px;overflow:hidden;background:#000;min-height:120px}
.ph-box img{width:100%;display:block;filter:blur(14px) brightness(.55);transform:scale(1.1)}
.ph-over{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;color:#fff;font-size:13px;text-align:center}
.ph-play{opacity:.35;cursor:not-allowed} .ph-play .i{width:32px;height:32px}
.row{display:flex;gap:8px;align-items:flex-start} textarea{flex:1;background:var(--field);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:7px 12px;font:inherit;font-size:14px;min-height:36px;resize:vertical}
textarea::placeholder{color:#8A857C} textarea:focus{outline:none;border-color:var(--dim)}
.badge{display:inline-flex;align-items:center;gap:4px;font-size:13px;margin-left:auto;color:var(--dim)} .b-approved .i{color:var(--ok)} .b-error{color:var(--err)}
.tag{display:inline-block;font-size:13px;color:var(--ink);background:var(--raise);border-radius:4px;padding:2px 8px}
.emos{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px;margin:12px 0;font-size:13px} .emos dt{color:var(--ink);font-weight:500} .emos dd{margin:0;color:var(--dim)}
.sug{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin:4px 0 12px} .sug.done{opacity:.45}
.sug .old{font-size:13px;color:var(--dim);text-decoration:line-through} .sug .new{margin:4px 0} .sug .row{align-items:center}
.spin{display:inline-block;width:12px;height:12px;border:2px solid currentColor;border-top-color:transparent;border-radius:50%;animation:r 1s linear infinite;vertical-align:-2px;margin-right:4px}
@keyframes r{to{transform:rotate(360deg)}} .err{color:var(--err);font-size:13px} .hold{color:var(--dim);font-size:14px;padding:20px 0}
.final video{max-width:360px;width:100%;border-radius:8px}
.dls{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
#ov{position:fixed;inset:0;background:#141414e6;display:none;align-items:center;justify-content:center;z-index:9}
#ov div{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:24px 32px;font-size:16px;display:flex;gap:12px;align-items:center}
#ov .spin{width:20px;height:20px;border-width:2px}
.edx{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:12px 0;padding:12px 0 0;user-select:none;-webkit-user-select:none}
.edx-top{display:flex;align-items:center;gap:8px;padding:0 16px 12px} .edx-top h3{margin:0;flex:1}
.edx-pv{display:grid;justify-content:center;padding:0 0 8px} .edx-pv video{grid-area:1/1} .edx-pv video.on{z-index:1}  /* the next player sits under the shown one: covered, not hidden, so Chrome keeps drawing it */
.edx-pv video{height:min(58vh,560px);aspect-ratio:9/16;background:#000;border-radius:4px;object-fit:contain;display:block}
.edx-ctl{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding:4px 16px}
.edx-time{font:500 14px var(--mono);color:var(--ink);font-variant-numeric:tabular-nums} .edx-time span{color:var(--dim);font-weight:400}
.edx-ic,.edx-ic:hover{background:none;color:var(--ink);padding:8px} .edx-ic:hover{background:var(--raise)} .edx-ic:disabled,.edx-ic:disabled:hover{opacity:.3;background:none}
.edx-play{width:52px} .edx-play .i{width:24px;height:24px}
.edx-merge{margin:0 16px 12px;padding:12px;border:1px solid var(--line);border-radius:8px;display:flex;flex-direction:column;align-items:center;gap:8px;background:var(--field)}
.edx-merge video{height:min(58vh,560px);aspect-ratio:9/16;background:#000;border-radius:4px;display:block}
.edx-merge .row{width:100%;align-items:center}
.edx-cmp{display:grid} .edx-cmp video{grid-area:1/1} .edx-cmp video.on{z-index:1}
.edx-ab{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden} .edx-ab button{background:none;color:var(--ink);border:0;border-radius:0;padding:8px 16px} .edx-ab button:hover{background:var(--raise)}
.edx-ab button.on,.edx-ab button.on:hover{background:var(--ink);color:var(--on)}
.edx-rep{width:100%;font-size:13px;color:var(--dim);margin:0;padding-left:20px} .edx-rep li{margin:4px 0}
.edx-tl{position:relative;margin-top:4px}
.edx-sc{overflow-x:auto;overflow-y:hidden;cursor:grab;scrollbar-width:thin;scrollbar-color:#57534B transparent;padding-bottom:4px}
.edx-sc.pan{cursor:grabbing;user-select:none} .edx-sc::-webkit-scrollbar{height:8px} .edx-sc::-webkit-scrollbar-thumb{background:#57534B;border-radius:4px}
.edx-in{width:max-content}
.edx-ruler{height:24px;position:relative;color:var(--dim);font:12px var(--mono)}
.edx-ruler i{position:absolute;bottom:3px;width:1px;height:5px;background:#57534B} .edx-ruler i.l{height:9px;background:var(--dim)}
.edx-ruler b{position:absolute;top:0;transform:translateX(-50%);font-weight:400;line-height:14px}
.edx-track{display:flex;align-items:center;height:64px;margin:8px 0 16px}
.edx-seg{position:relative;flex:none;height:60px;cursor:pointer;background:var(--raise)}
.edx-seg .film{position:absolute;inset:0;overflow:hidden;display:flex;border-radius:4px;background:var(--raise) center/cover}
.edx-seg::after{content:"";position:absolute;right:0;top:0;bottom:0;width:2px;background:var(--card);z-index:1}
.edx-seg .tile{flex:none;width:34px;height:60px;background-repeat:no-repeat}
.edx-seg .aud{flex:1;display:flex;align-items:center;justify-content:center;background:var(--raise);color:var(--dim)}
.edx-seg .lab{position:absolute;left:4px;bottom:2px;font:12px/16px var(--mono);color:#fff;text-shadow:0 1px 2px #000,0 0 4px #000;pointer-events:none;white-space:nowrap;z-index:2} .lab .i{width:12px;height:12px;vertical-align:-2px}
.edx-seg.sel{z-index:3} .edx-seg.sel::after{display:none}
.edx-seg.sel .film{box-shadow:inset 0 3px 0 #fff,inset 0 -3px 0 #fff}
.edx-seg.sel.first .film{box-shadow:inset 2px 0 0 #fff,inset 0 3px 0 #fff,inset 0 -3px 0 #fff}
.edx-seg.sel.last .film{box-shadow:inset -2px 0 0 #fff,inset 0 3px 0 #fff,inset 0 -3px 0 #fff}
.edx-seg.sel.first.last .film{box-shadow:inset 0 0 0 2px #fff,inset 0 3px 0 #fff,inset 0 -3px 0 #fff}
.edx-seg.gl .film{border-top-right-radius:0;border-bottom-right-radius:0} .edx-seg.gr .film{border-top-left-radius:0;border-bottom-left-radius:0}
.edx-seg.gl::after{width:1px;background:#ffffff59;display:block}
.edx-seg.pz .film{opacity:.5}
.edx-seg.pz::before{content:"";position:absolute;inset:0;border-radius:4px;z-index:1;pointer-events:none;background:repeating-linear-gradient(135deg,#E3B34166 0 6px,transparent 6px 12px);box-shadow:inset 0 0 0 1px var(--warn)}
.edx-h{position:absolute;top:0;bottom:0;width:16px;background:#fff;display:flex;align-items:center;justify-content:center;color:#000;
 font-size:16px;font-weight:600;cursor:ew-resize;touch-action:none;z-index:4}
.edx-h.l{left:-14px;border-radius:4px 0 0 4px} .edx-h.r{right:-14px;border-radius:0 4px 4px 0}
.edx-add{flex:none;width:44px;height:44px;margin-left:24px;padding:0}
.edx-join,.edx-join:hover{position:absolute;left:50%;top:40px;transform:translateX(-50%);z-index:6;width:32px;height:32px;min-height:0;border-radius:50%;padding:0;box-shadow:0 0 0 3px var(--card);display:none}
.edx-join.on{display:inline-flex}
.edx-ph{position:absolute;left:50%;top:0;bottom:6px;width:2px;margin-left:-1px;background:#fff;pointer-events:none;z-index:5}
.edx-sheet{border-top:1px solid var(--line);padding:12px 16px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:14px;color:var(--dim)}
.edx-sheet:empty{display:none}
.edx-chip,.edx-chip:hover{background:var(--raise);color:var(--ink);border-color:var(--line);font-weight:500} .edx-chip:hover{border-color:var(--dim)}
.edx-chip.on,.edx-chip.on:hover{background:var(--ink);color:var(--on)}
.edx-bar{display:flex;gap:4px;overflow-x:auto;border-top:1px solid var(--line);padding:8px;justify-content:space-around;scrollbar-width:none}
.edx-bar button{background:none;color:var(--ink);flex-direction:column;gap:4px;min-width:64px;font-size:12px;line-height:16px;font-weight:500;padding:8px 4px} .edx-bar button:hover{background:var(--raise)} .edx-bar button:disabled:hover{background:none}
.edx-bar .i{width:20px;height:20px}
.edx-foot{padding:4px 16px 16px} .edx-foot .info{font-size:13px}
input[type=range],input[type=checkbox]{accent-color:var(--ink)}
@media (prefers-reduced-motion:reduce){button,a.dl{transition:none}}
/* phones (the studio served with --lan): one column, steps scroll sideways, bigger tap targets */
@media (max-width:700px){
 header{padding:8px 12px 0} h1{font-size:16px;line-height:24px} .bar{flex-wrap:wrap;gap:8px}
 .steps{overflow-x:auto;flex-wrap:nowrap;scrollbar-width:none;-webkit-overflow-scrolling:touch}
 .steps::-webkit-scrollbar{display:none} .step{flex:none;min-height:40px}
 main{padding:8px 12px 88px} .card{padding:12px;margin:8px 0}
 .meta{flex-wrap:wrap;gap:8px}
 .media{flex-wrap:wrap;gap:8px} .media figure{flex:1 1 calc(50% - 8px);max-width:none;min-width:0}
 .media figure:first-child:nth-last-child(3){flex-basis:100%} /* the clip big, its start and end frames under it */
 .media figure:first-child:nth-last-child(3) video{max-height:62vh;object-fit:contain}
 .row{flex-wrap:wrap} .row textarea{flex:1 1 100%;font-size:16px} /* 16px: iOS doesn't zoom in on focus */
 .row button{flex:1 1 auto;min-height:40px} .emos{grid-template-columns:1fr;gap:0} .emos dd{margin-bottom:8px}
 .final video{max-width:100%}
 .edx-top{flex-wrap:wrap;padding:0 12px 8px;gap:4px} .edx-top h3{flex:1 1 auto;order:0} .edx-top>.go{order:1}
 .edx-top>.info{order:1} .edx-top>.edx-ic,.edx-top>.ghost{order:2}  /* title and Use on one line, the tools on the next */
 .edx-top>.ghost{padding:7px 8px;font-size:12px}
 .edx-pv video,.edx-merge video{height:min(52vh,520px);max-width:100%}
 .edx-merge{margin:0 8px 12px} .edx-ctl{padding:4px 8px}
 .edx-bar{justify-content:flex-start} .edx-bar button{min-width:60px}
 .edx-sheet{padding:12px} .edx-sheet input[type=range]{min-width:0!important;flex:1 1 100%}
 #ov div{margin:0 16px;padding:20px}
}
</style></head><body>
<header><div class="bar"><h1 id="title">Studio</h1><span class="info" id="count"></span><button id="stageBtn" class="go"></button></div>
<div class="steps" id="steps"></div></header><div id="ov"><div><span class="spin"></span><span id="ovt"></span></div></div><main><p class="info" id="help"></p><div id="list"></div></main>
<script>
// line icons (lucide, ISC licence), drawn in the text colour
const IC={check:'<path d="M20 6 9 17l-5-5"/>',redo2:'<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8M21 3v5h-5M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16M8 16H3v5"/>',
 search:'<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',down:'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
 up:'<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',copy:'<rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2"/>',
 cut:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.12 8.12 12 12M20 4 8.12 15.88M14.8 14.8 20 20"/>',plus:'<path d="M5 12h14M12 5v14"/>',minus:'<path d="M5 12h14"/>',
 play:'<path d="m7 4 13 8-13 8z" fill="currentColor"/>',pause:'<path d="M8 5v14M16 5v14" stroke-width="3"/>',undo:'<path d="M9 14 4 9l5-5M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',redo:'<path d="m15 14 5-5-5-5M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
 layers:'<path d="m12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5"/>',sliders:'<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 vol:'<path d="M11 5 6 9H2v6h4l5 4zM15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/>',mute:'<path d="M11 5 6 9H2v6h4l5 4zM22 9l-6 6M16 9l6 6"/>',flip:'<path d="M8 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3M16 3h3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-3M12 3v18"/>',
 left:'<path d="M19 12H5M12 19l-7-7 7-7"/>',right:'<path d="M5 12h14M12 5l7 7-7 7"/>',trash:'<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
 before:'<path d="M4 4v16M20 12H9M13 8l-4 4 4 4"/>',after:'<path d="M20 4v16M4 12h11M11 8l4 4-4 4"/>',folder:'<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z"/>',
 join:'<path d="M9 17H7A5 5 0 0 1 7 7h2M15 7h2a5 5 0 0 1 0 10h-2M8 12h8"/>',mic:'<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M19 10v1a7 7 0 0 1-14 0v-1M12 18v4"/>'};
const ic=n=>`<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${IC[n]}</svg>`;
const NAMES={script:"Script",record:"Recording",avatar:"Avatar",scenes:"Scenes",frames:"Frames",clips:"Clips",final:"Final",publish:"Publish"},
 ORDER=["script","record","avatar","scenes","frames","clips","final","publish"];
const showStep=k=>k!=="avatar"||(S.record&&S.record.kind==="audio")||S.stage==="avatar";
let lastStage=null;
let S=null, view=null, notes={}, sig="";
const esc=s=>(s||"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function ov(t){document.getElementById("ovt").textContent=t;document.getElementById("ov").style.display=t?"flex":"none"}
let moving=false;
async function post(b){const approving=/approve/.test(b.action||"");if(approving)ov("Saving your approval…");
 await fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)});
 await poll(true);if(approving&&!moving)ov("")}
function act(stage,id,action){post({stage,id,action,note:notes[stage+id]||""}); if(action==="regen"){} }
async function poll(force){const r=await fetch("/api/state");S=await r.json();
 if(S.pageV&&S.pageV!=="__PAGE_V__"){location.reload();return}  // the studio was updated: load the new page
 if(S.stage!==lastStage){  // every approval moves the page to the next step, with a short "opening" screen
  const first=lastStage===null;lastStage=S.stage;
  if(first){view=S.stage;force=true}
  else{moving=true;ov(`Approved, opening ${NAMES[S.stage]}…`);
   setTimeout(()=>{view=S.stage;sig="";moving=false;ov("");render();window.scrollTo(0,0)},1200);return}}
 if(edDrag)return;  // a trim in progress: redraw after it
 const s=JSON.stringify([S,view]);if(force||s!==sig){sig=s;render()}}
function help(){return {scenes:"Read each scene. Fine? Press Approve. Not fine? Write a note and press Regenerate: Claude rewrites it here.",
 frames:"Each scene's start and end picture. The clip will move from the first to the second. Approve, or note and Regenerate.",
 clips:"Each scene's clip. Press play. Approve, or note and Regenerate.",final:"The finished videos. Leave a note for changes, or approve.",
 script:"Paste your raw inputs. Claude structures them into Hook, Main and CTA. Edit here, or leave a note and Regenerate. Approve when it's ready to shoot.",
 record:"Upload your 9:16 video of the approved script (one take or several pieces), or just the audio. Join, split and cut it in the editor, then press Use this as my take. With audio only, add a photo of yourself and Claude makes your hook and CTA with an avatar first, so you can decide before anything else is made.",
 avatar:"Your avatar for the hook and CTA. First the two start pictures (free), then the clips on a GPU pod. Approve both, or say you'll record yourself instead.",
 publish:"Pick a thumbnail, check the title, caption, keywords and hashtags (edit them directly or leave a note), then Export."}[view]}
function card(s){const st=s[view], pend=st.status==="pending", err=st.error;
 let m="";const v=`?v=${s.media.start}${s.media.end}${s.media.clip}`;
 if(view==="frames"){m=`<div class="media">${s.media.start?`<figure><img src="/frames/${s.id}_start.png${v}"><figcaption>start</figcaption></figure>`:""}${s.media.end?`<figure><img src="/frames/${s.id}_end.png${v}"><figcaption>end</figcaption></figure>`:""}</div>`}
 if(view==="clips"){  // the clip (or, while it renders, a blurred stand-in where it will play), then its start and end frames
  const busy=s.clips.status==="pending",show=s.media.clip&&!busy;
  const ph=`<figure class="ph"><div class="ph-box">${s.media.start?`<img src="/frames/${s.id}_start.png${v}">`:""}
   <div class="ph-over">${busy?`<span class="spin"></span>${s.media.clip?"Re-rendering clip…":"Rendering clip…"}`:"Waiting to render"}<span class="ph-play">${ic('play')}</span></div></div><figcaption>clip</figcaption></figure>`;
  m=`<div class="media">${show?`<figure><video src="/clips/${s.id}.mp4${v}" controls loop playsinline preload="metadata"></video><figcaption>clip</figcaption></figure>`:ph}
  ${s.media.start?`<figure><img src="/frames/${s.id}_start.png${v}"><figcaption>start</figcaption></figure>`:""}${s.media.end?`<figure><img src="/frames/${s.id}_end.png${v}"><figcaption>end</figcaption></figure>`:""}</div>`}
 const ready=view==="scenes"||(view==="frames"?s.media.start&&s.media.end:s.media.clip);
 const badge=pend?`<span class="badge b-pending"><span class="spin"></span>${st.note?"regenerating":"generating"}</span>`:err?`<span class="badge b-error">error</span>`:st.status==="approved"?`<span class="badge b-approved">${ic('check')}approved</span>`:"";
 return `<section class="card ${pend?"pending":err?"error":st.status}"><div class="meta"><span class="id">${s.id}</span><span class="tc">${fmt(s.start)} to ${fmt(s.end)}</span>${badge}</div>
 <p class="say">“${esc(s.text)}”</p><p class="see">${esc(s.see)}</p>${m}${err?`<p class="err">${esc(err)}</p>`:""}
 ${pend?"":`<div class="row"><textarea data-k="${view+s.id}" placeholder="What should change? (optional)" oninput="notes[this.dataset.k]=this.value">${esc(notes[view+s.id]??"")}</textarea>
 <button class="ghost" onclick="act('${view}','${s.id}','regen')">${ic('redo2')}Regenerate</button><button class="${st.status==="approved"?"ghost":""}" ${ready?"":"disabled"} onclick="act('${view}','${s.id}','approve')">${ic('check')}Approve</button></div>`}</section>`}
function render(){document.getElementById("title").textContent=S.title;
 const cur=ORDER.indexOf(S.stage);
 document.getElementById("steps").innerHTML=ORDER.map((k,i)=>showStep(k)?`<button class="step ${k===view?"on":i<cur?"done":""}" ${k===view?'aria-current="step"':""} onclick="view='${k}';sig='';render()">${i<cur&&k!==view?ic("check"):""}${NAMES[k]}</button>`:"").join("");
 document.getElementById("help").textContent=help();
 const btn=document.getElementById("stageBtn");
 if(ORDER.indexOf(view)>cur){document.getElementById("list").innerHTML=`<p class="hold">This stage opens after ${NAMES[S.stage]} is approved.</p>`;btn.style.display="none";return}
 if(view==="script"){renderScript();btn.style.display="none";document.getElementById("count").textContent="";return}
 if(view==="record"){renderRecord();btn.style.display="none";document.getElementById("count").textContent="";return}
 if(view==="avatar"){renderAvatar();btn.style.display="none";document.getElementById("count").textContent="";return}
 if(view==="final"){renderFinal();btn.style.display="none";document.getElementById("count").textContent="";return}
 if(view==="publish"){renderPublish();btn.style.display="none";document.getElementById("count").textContent="";return}
 if(ORDER.indexOf(view)>cur){document.getElementById("list").innerHTML=`<p class="hold">This stage opens after ${NAMES[S.stage]} is approved.</p>`;btn.style.display="none";return}
 const a=S.shots.filter(s=>s[view].status==="approved").length,p=S.shots.filter(s=>s[view].status==="pending").length;
 document.getElementById("count").textContent=`${a}/${S.shots.length} approved${p?` · ${p} working`:""}`;
 btn.style.display=view===S.stage?"":"none";
 const nxt=ORDER[cur+1], cost=view==="frames"?` · clips ${S.clipEstimate}`:"";
 btn.textContent=p?`Wait: ${p} working`:`Approve all → ${NAMES[nxt]}${cost}`; btn.disabled=p>0;
 btn.onclick=()=>post({stage:view,action:"approve-stage"});
 const ta=document.activeElement&&document.activeElement.dataset?document.activeElement.dataset.k:null;
 let h="",part="";for(const s of S.shots){if(s.part!==part){part=s.part;h+=`<div class="part">${part==="hook"?"Hook <span>top half, you below</span>":"Main <span>full screen</span>"}</div>`}h+=card(s)}
 document.getElementById("list").innerHTML=h;
 if(ta){const t=document.querySelector(`textarea[data-k="${ta}"]`);if(t){t.focus();t.selectionStart=t.selectionEnd=t.value.length}}}
function renderFinal(){const f=S.final||{},v=(k,l)=>S.out[k]?`<figure><video src="/out/${k}.mp4?v=${S.out[k]}" controls playsinline></video><figcaption>${l||k+".mp4"}</figcaption></figure>`:"";
 const pend=f.status==="pending";
 document.getElementById("list").innerHTML=`<div class="card final ${pend?"pending":f.status||""}">${pend?`<p><span class="spin"></span>Building…</p>`:""}
 <div class="media">${v("final.sfx.loudnorm","with sound effects")}${S.out["final.loudnorm"]?v("final.loudnorm",S.out["final.sfx.loudnorm"]?"without sound effects":"final.loudnorm.mp4"):v("final")}${v("hook")}${v("main")}</div>
 ${(S.out.final||S.out["final.loudnorm"])?"":`<p class="hold">The videos appear here once the clips are approved and built.</p>`}
 ${(()=>{const best=["final.sfx.loudnorm","final.loudnorm","final"].find(k=>S.out[k]),dl=(k,l)=>S.out[k]?`<a class="dl" href="/out/${k}.mp4?v=${S.out[k]}" download="${S.slug}_${/^final/.test(k)?"final":k}.mp4">${ic('down')}${l}</a>`:"";
  return best?`<div class="dls">${dl(best,"Download the final video")}${dl("recording","Download my recording (enhanced)")}${dl("hook","Download hook (no sound)")}${dl("main","Download main (no sound)")}</div>
  <p class="info" style="margin:4px 0 12px">Saves to this device: on a phone it goes to Downloads (Android) or Files › Downloads (iPhone). Hook and main are the picture only (the sound is in the final and in your recording). The cover and caption come with Publish › Export.</p>`:""})()}
 <div class="row"><textarea data-k="final" placeholder="Changes to the finished video?" oninput="notes.final=this.value">${esc(notes.final||"")}</textarea>
 <button class="ghost" onclick="post({stage:'final',action:'final-note',note:notes.final||''})">${ic('redo2')}Send note</button><button class="${f.status==="approved"?"ghost":"go"}" onclick="post({stage:'final',action:'final-approve',note:notes.final||''})">${ic('check')}Approve</button></div></div>`}
function renderPublish(){const P=S.publish||{},m=P.meta||{},busy=P.status==="pending"||P.status==="exporting";
 const fld=(k,label,rows)=>`<div style="margin:8px 0"><div class="info" style="display:flex;align-items:center;gap:8px">${label}<button class="ghost sm" style="margin-left:auto" onclick="copyField('${k}',this)">${ic('copy')}Copy</button></div><textarea data-k="pub-${k}" rows="${rows}" style="width:100%" oninput="notes['pub-${k}']=this.value;autosave('publish')">${esc(notes['pub-'+k]??(Array.isArray(m[k])?m[k].join(k==="hashtags"?" ":", "):(m[k]||"")))}</textarea></div>`;
 const tp=P.thumbPending||{};
 const th=(P.thumbs||[]).map(t=>{const k="thumb-"+t.name,busy1=t.name in tp;return `<div style="flex:1;max-width:300px">
  <figure class="pick ${P.choice===t.name?"on":""}" onclick="post({stage:'publish',id:'${t.name}',action:'pick'})">
  <img src="/publish/${t.name}?v=${t.v}" style="${busy1?"opacity:.35":""}"><figcaption>${busy1?'<span class="spin"></span>regenerating':P.choice===t.name?ic("check")+" chosen":"click to choose"}</figcaption></figure>
  ${busy1?"":`<a class="dl" style="width:100%;margin-top:8px" href="/publish/${t.name}?v=${t.v}" download="${S.slug}_${t.name.replace(/^thumb_/,"cover_")}">${ic('down')}Download</a><textarea data-k="${k}" rows="2" style="width:100%;margin-top:8px" placeholder="Note for this thumbnail" oninput="notes['${k}']=this.value">${esc(notes[k]||"")}</textarea>
  <button class="ghost" style="width:100%;margin-top:4px" onclick="post({stage:'publish',id:'${t.name}',action:'thumb-regen',note:notes['${k}']||''});notes['${k}']=''">${ic('redo2')}Regenerate</button>`}</div>`}).join("");
 document.getElementById("list").innerHTML=`<div class="card ${busy?"pending":P.status||""}">
 ${busy?`<p><span class="spin"></span>${P.status==="exporting"?"Exporting…":"Preparing thumbnails and text…"}</p>`:""}${P.error?`<p class="err">${esc(P.error)}</p>`:""}
 <h3 style="margin:4px 0">Thumbnail</h3><div class="media">${th||'<p class="hold">Thumbnails appear here.</p>'}</div>
 <h3 style="margin:16px 0 0">Text</h3>${fld("title","Title (English)",2)}${fld("post","Caption · SEO keywords · hashtags (one blank line between them)",12)}
 <div class="row" style="margin:8px 0 16px"><button class="ghost" onclick="saveText()">Save my text edits</button><span class="info" id="saved-publish"></span></div>
 <div class="row"><textarea data-k="pub-note" placeholder="Note for Claude (new thumbnail idea, different title tone…)" oninput="notes['pub-note']=this.value">${esc(notes['pub-note']||"")}</textarea>
 <button class="ghost" ${busy?"disabled":""} onclick="post({stage:'publish',action:'publish-regen',note:notes['pub-note']||'',meta:pubMeta()})">${ic('redo2')}Regenerate</button>
 <button class="go" ${busy||!P.choice?"disabled":""} onclick="post({stage:'publish',action:'export',meta:pubMeta()})">${ic('down')}Export</button></div>
 ${(P.exports||[]).length?`<h3 style="margin:16px 0 4px">Exported</h3><div class="dls">${P.exports.filter(f=>/\.(mp4|png|txt)$/.test(f)).map(f=>`<a class="dl" href="/${f}" download="${esc(f.split("/").pop())}">${ic('down')}${esc(f.split("/").pop())}</a>`).join("")}</div><p class="info">Each saves to this device (on a phone: Downloads, or Files › Downloads on iPhone).</p>`:""}</div>`}
function copyField(k,b){const t=document.querySelector(`textarea[data-k="pub-${k}"]`);const v=t?t.value:"";
 const done=()=>{b.innerHTML=ic("check")+"Copied";setTimeout(()=>b.innerHTML=ic("copy")+"Copy",1500)};
 if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(v).then(done)}else{t.select();document.execCommand("copy");done()}}
function pubMeta(){const g=k=>notes['pub-'+k];const meta={};
 if(g("title")!==undefined)meta.title=g("title");if(g("post")!==undefined)meta.post=g("post");return meta}
function saveText(){post({stage:"publish",action:"publish-text",meta:pubMeta()})}
let saveTimers={};
function rawSave(){clearTimeout(saveTimers.raw);saveTimers.raw=setTimeout(()=>fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},
 body:JSON.stringify({stage:"script",action:"raw-save",text:notes.topic||""})}),1200)}
function autosave(which){clearTimeout(saveTimers[which]);const tag=document.getElementById("saved-"+which);if(tag)tag.textContent="editing…";
 saveTimers[which]=setTimeout(async()=>{
  const body=which==="script"?{stage:"script",action:"script-save",text:notes['script-text']}:{stage:"publish",action:"publish-text",meta:pubMeta()};
  await fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const t=document.getElementById("saved-"+which);if(t)t.textContent="Saved "+new Date().toLocaleTimeString()},1200)}
function md(t){return esc(t).replace(/^### (.*)$/gm,'<h4 style="margin:12px 0 4px;color:var(--ink)">$1</h4>').replace(/^## (.*)$/gm,'<h3 style="margin:16px 0 8px">$1</h3>')
 .replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/^- (.*)$/gm,'<div style="margin:2px 0 2px 16px">• $1</div>').replace(/\n\n/g,'<br>')}
const EMO={curiosity:"Curiosity",fear:"Fear",protective:"Worry for family",smarter:"Now I'm smarter",surprise:"Surprise",relief:"Relief",
 anger:"Anger",relatable:"Relatable",nostalgia:"Nostalgia",humour:"Humour",pride:"Pride"},
 CAT={educational:"Educational",infotainment:"Infotainment",entertainment:"Entertainment"};
function badges(P){const A=P.analysis||{},busy=P.analysisStatus==="pending",has=!!A.category;
 const btn=`<button class="ghost sm" onclick="post({stage:'script',action:'script-analyse',text:notes['script-text']??S.script.text})">${ic('search')}${has?"Analyse again":"Analyse"}</button>`;
 if(busy)return`<div class="card" style="margin:8px 0 12px"><span class="spin"></span>Claude is reading the category and emotions…</div>`;
 if(!has)return`<div class="card" style="margin:8px 0 12px;display:flex;align-items:center;gap:12px"><span class="info" style="flex:1">No category or emotion badges yet.</span>${btn}</div>`;
 const ems=A.emotions||[];
 const line=(lab,v)=>`<div style="font-size:14px;margin:2px 0">${lab} ${v?esc(v):`<span class="err">missing: add one</span>`}</div>`;
 return`<div class="card" style="margin:8px 0 12px">
  <div style="display:flex;align-items:center;gap:8px"><div style="flex:1"><span class="tag" title="Content bucket">${esc(CAT[A.category]||A.category)}</span>${ems.length?"":` <span class="err">No emotion</span>`}</div>${btn}</div>
  ${ems.length?`<dl class="emos">${ems.map(e=>`<dt>${esc(EMO[e.name]||e.name)}</dt><dd>${e.line?`“${esc(e.line)}”`:""}</dd>`).join("")}</dl>`:""}
  ${line("<b>Share:</b>",A.share)}${line("<b>Save:</b>",A.save)}
  ${A.verdict?`<div class="info" style="margin-top:4px">${esc(A.verdict)}</div>`:""}
  ${review(A)}
  ${A.stale?`<div style="color:var(--warn);font-size:13px;margin-top:4px">The script changed after this review. Analyse again for fresh scores.</div>`:""}</div>`}
const SEC={hook:"Hook",main:"Main",cta:"CTA"},applied=new Set(),missing=new Set();
function review(A){const sc=A.scores||{},sg=(A.suggestions||[]).map((x,i)=>({...x,i}));if(!Object.keys(sc).length&&!sg.length)return"";
 const col=n=>n>=8?"var(--ok)":n>=5?"var(--warn)":"var(--err)";
 return`<div style="border-top:1px solid var(--line);margin-top:8px;padding-top:8px">`+["hook","main","cta"].map(k=>{const s=sc[k],items=sg.filter(x=>x.section===k);if(!s&&!items.length)return"";
  return`<div style="margin:8px 0 4px"><b>${SEC[k]}</b>${s?` <span style="color:${col(s.score)};font-weight:600">${s.score}/10</span> <span class="info">${esc(s.note||"")}</span>`:""}</div>`+
  items.map(x=>{const done=applied.has(x.line);return`<div class="sug ${done?"done":""}">
   <div class="old">${esc(x.line)}</div>
   <div class="new">${esc(x.rewrite)}</div>
   <div class="row" style="align-items:center"><span class="info" style="flex:1;font-size:13px">${x.emotion?(EMO[x.emotion]||x.emotion)+" · ":""}${esc(x.issue)}</span>
   ${missing.has(x.line)?`<span class="err">This line changed in the script: edit it by hand</span>`:done?`<span class="info" style="font-size:13px">Applied</span>`:`<button class="ghost sm" onclick="applySg(${x.i})">Apply</button>`}</div></div>`}).join("")}).join("")+`</div>`}
function applySg(i){const x=(S.script.analysis.suggestions||[])[i],cur=notes['script-text']??S.script.text;
 if(!cur.includes(x.line)){missing.add(x.line);sig="";render();return}
 notes['script-text']=cur.replace(x.line,x.rewrite);applied.add(x.line);
 const ta=document.querySelector('[data-k="script-text"]');if(ta)ta.value=notes['script-text'];
 fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({stage:"script",action:"script-save",text:notes['script-text']})});
 sig="";render()}
function renderScript(){const P=S.script||{},busy=P.status==="pending",has=(P.text||"").trim().length>0;
 const bBusy=P.briefStatus==="pending",hasBrief=(P.brief||"").trim().length>0;
 const briefCard=`<div class="card ${bBusy?"pending":""}"><h3 style="margin:4px 0">1. Understand the concept</h3>
  ${hasBrief?`<div style="max-height:520px;overflow:auto;padding-right:8px">${md(P.brief)}</div>`:""}
  ${bBusy?`<p><span class="spin"></span>Claude is writing the explanation${P.topic?` of “${esc(P.topic)}”`:""}…</p>`:`
  <div class="row" style="margin-top:8px"><textarea data-k="brief-topic" rows="1" placeholder="Topic, e.g. How does a mouse work?" oninput="notes['brief-topic']=this.value">${esc(notes['brief-topic']??(P.topic||""))}</textarea>
  <button class="ghost" onclick="post({stage:'script',action:'brief-request',topic:notes['brief-topic']??(S.script.topic||''),note:notes['brief-note']||''})">${hasBrief?"Explain again":"Explain the concept"}</button></div>
  ${hasBrief?`<div class="row" style="margin-top:8px"><textarea data-k="brief-note" rows="1" placeholder="Question or what to go deeper on (optional)" oninput="notes['brief-note']=this.value">${esc(notes['brief-note']||"")}</textarea></div>`:""}`}</div>`;
 if(!has&&!busy){document.getElementById("list").innerHTML=briefCard+`<div class="card ${P.error?"error":""}"><h3 style="margin:4px 0">2. Your raw inputs</h3>${P.error?`<p class="err">${esc(P.error)}</p>`:""}
  <p class="info">Topic, rough notes, facts, the points you want to make, an example you like, even a rough draft in any order. Claude structures it into Hook, Main and CTA.</p>
  <textarea data-k="topic" rows="14" style="width:100%" placeholder="e.g. Wi-Fi kaise kaam karta hai. Router radio waves bhejta hai, 2.4 vs 5 GHz, deewar ke peeche signal kyun weak hota hai…" oninput="notes.topic=this.value;rawSave()">${esc(notes.topic??(S.script.raw||""))}</textarea>
  <div class="row" style="margin-top:8px"><button class="go" onclick="post({stage:'script',action:'script-draft',topic:notes.topic||''})">Structure into a script</button></div></div>`;return}
 document.getElementById("list").innerHTML=(hasBrief?`<details class="card"><summary class="info" style="cursor:pointer">The concept explanation</summary>${md(P.brief)}</details>`:"")+"<div id='scriptCard'></div>";
 document.getElementById("scriptCard").innerHTML=`<div class="card ${busy?"pending":P.status||""}">
  ${busy?`<p><span class="spin"></span>Claude is structuring your inputs into Hook, Main and CTA…</p>`:""}${P.error?`<p class="err">${esc(P.error)}</p>`:""}
  ${has?badges(P)+`<div class="info">The script, in [Hook] [Main] [CTA]. Edit it freely</div><textarea data-k="script-text" rows="24" style="width:100%" ${busy?"disabled":""} oninput="notes['script-text']=this.value;autosave('script')">${esc(notes['script-text']??P.text)}</textarea>
  ${P.status==="approved"&&!busy?`<div class="row" style="margin:8px 0;align-items:center"><span class="badge b-approved" style="margin:0">${ic('check')}approved</span>
   <span class="info">You can still edit or regenerate it${S.record&&S.record.file?" (you have already uploaded a take, so re-shoot if the words change)":""}.</span>
   <button style="margin-left:auto" onclick="view='record';sig='';render()">Go to Recording${ic('right')}</button></div>`:""}
  ${busy?"":`<div class="row" style="margin:8px 0"><button class="ghost" onclick="post({stage:'script',action:'script-save',text:notes['script-text']??S.script.text})">Save my edits</button><span class="info" id="saved-script"></span></div>
  <div class="row"><textarea data-k="script-note" placeholder="Note for Claude (shorter hook, simpler words, add an example…)" oninput="notes['script-note']=this.value">${esc(notes['script-note']||"")}</textarea>
  <button class="ghost" onclick="post({stage:'script',action:'script-regen',note:notes['script-note']||'',text:notes['script-text']??S.script.text});notes['script-note']='';delete notes['script-text']">${ic('redo2')}Regenerate</button>
  ${P.status==="approved"&&notes['script-text']===undefined?"":`<button class="go" onclick="post({stage:'script',action:'script-approve',text:notes['script-text']??S.script.text})">${ic('check')}${P.status==="approved"?"Approve changes":"Approve script"}</button>`}</div>`}`:""}</div>`}
// 📱 Insta Edits: Claude builds an Edits-app project from the uploaded pieces (cuts, pauses, clean-up); the presenter
// reviews it in Edits on the Mac or phone, then "Use my Edits cut" has Claude export it once as the take.
function instaCard(){const I=S.insta||{},busy=I.status==="pending",R=S.record||{};
 return `<div class="card ${busy?"pending":I.error?"error":I.status||""}"><h3 style="margin:4px 0">Edit in Insta Edits</h3>
  <p class="info">Instead of the editor above: Claude puts your pieces into an Edits app project, cuts the pauses and repeats and cleans the sound and picture. You review it in Edits (Mac or phone), then use it as your take.</p>
  ${busy?`<p><span class="spin"></span>${I.phase==="export"?"Exporting your Edits cut and checking the take…":"Claude is building your Edits project…"}</p>`:""}
  ${I.error?`<p class="err">${esc(I.error)}</p>`:""}
  ${I.status==="review"&&I.project&&!busy?`<p>Ready in Edits: <b>${esc(I.project)}</b>. Open it in the Edits app, check it, then press Use my Edits cut, or leave a note for changes.</p>`:""}
  <textarea id="instaNote" placeholder="Anything Claude should know for the edit (optional)" ${busy?"disabled":""} style="width:100%;min-height:44px">${esc(notes['insta']??"")}</textarea>
  <div class="row" style="margin-top:8px">
  <button ${busy||R.status==="pending"?"disabled":""} onclick="notes['insta']=document.getElementById('instaNote').value;post({stage:'record',action:'insta-request',note:notes['insta']})">${I.project?"Redo in Insta Edits":"Edit in Insta Edits"}</button>
  ${I.status==="review"&&I.project&&!busy?`<button onclick="post({stage:'record',action:'insta-use',note:document.getElementById('instaNote').value})">Use my Edits cut ›</button>`:""}</div></div>`}
function renderRecord(){const R=S.record||{},busy=R.status==="pending",A=S.avatar||{},audio=R.kind==="audio";
 const img=A.image||{},imgBusy=img.status==="pending";
 document.getElementById("list").innerHTML=`<div class="card ${busy?"pending":R.status||""}">
  ${busy?`<p><span class="spin"></span>${audio?"Checking the audio, transcribing it and splitting it into hook, main and CTA…":"Checking the take, transcribing it and writing the scenes…"}</p>`:""}${R.error?`<p class="err">${esc(R.error)}</p>`:""}
  ${R.file?`<p>Uploaded: <b>${esc(R.file)}</b> (${R.mb} MB) · ${audio?"audio only: your hook and CTA will use your avatar":"video"}</p>`:""}
  <h3 style="margin:8px 0">Upload your take</h3><p class="info">One or more 9:16 videos (pick several at once, or add more later), face in the upper middle of the frame. Or only the audio of the script: then add a photo of yourself below. Every upload opens in the editor below, where you join, split and cut it before Claude uses it.</p>
  <div class="row"><input type="file" id="take" multiple accept="video/*,audio/*" style="display:none" onchange="uploadParts(this.files)">
  <button class="${(S.edit.parts||[]).length?"ghost":"go"}" ${busy||edBusy()||upBusy?"disabled":""} onclick="document.getElementById('take').click()">${ic('plus')}${(S.edit.parts||[]).length?"Add more videos":"Choose videos to upload"}</button></div>
  <div id="prog" class="info" style="margin-top:8px">${esc(upMsg)}</div>
  ${R.file&&!(S.edit.parts||[]).length&&!busy?`<div class="row" style="margin-top:8px"><button class="ghost" onclick="post({stage:'record',action:'edit-import'})">${ic('cut')}Edit this take</button></div>`:""}</div>
  <div id="edHost"></div>
  ${(S.edit.parts||[]).length&&!audio?instaCard():""}
  ${audio?`<div class="card ${imgBusy?"pending":img.error?"error":img.status||""}"><h3 style="margin:4px 0">Your avatar photo</h3>
  <p class="info">A photo of you facing the camera, mouth closed, good light, face and shoulders in frame (a phone photo or a frame from an old video). Claude animates it into your hook and CTA.</p>
  ${A.photo?`<div class="media"><figure><img src="/recording/${A.photo}"><figcaption>current photo</figcaption></figure></div>`:""}
  ${imgBusy?`<p><span class="spin"></span>Checking the photo and making the avatar pictures…</p>`:""}${img.error?`<p class="err">${esc(img.error)}</p>`:""}
  <div class="row"><input type="file" id="avatarFile" accept="image/*" ${imgBusy?"disabled":""} style="flex:1;color:var(--ink)">
  <button ${imgBusy?"disabled":""} onclick="upload('avatarFile','/api/upload-avatar','prog2')">${ic('up')}Upload photo</button>
  ${A.last?`<button class="ghost" ${imgBusy?"disabled":""} onclick="post({stage:'avatar',action:'avatar-use-last'})">${ic('undo')}Use last avatar image</button>`:""}</div>
  <div id="prog2" class="info" style="margin-top:8px"></div>
  ${A.phase&&A.phase!=="image"&&A.phase!=="rejected"?`<div class="row" style="margin-top:8px"><button onclick="view='avatar';sig='';render()">Go to Avatar${ic('right')}</button></div>`:""}</div>`:""}
  <div class="card">
  <details style="margin-top:16px"><summary class="info" style="cursor:pointer">Read the approved script</summary>
  <pre style="white-space:pre-wrap;font:inherit;color:var(--ink)">${esc(S.script.text||"")}</pre></details></div>`;edMount()}
// ── Take editor, laid out like Instagram's Edits: preview, play bar, a timeline that scrolls under a fixed
// playhead (ruler, filmstrip, white trim handles on the selected piece, ＋ at the end) and a tool bar below ──
let ED=null,EDP={},edPartsSig="",edSel=-1,edT=0,edPlaying=false,edCur=-1,edHist=[],edRedo=[],edSaveT=null,edSwitch=false,
 edPPS=40,edSheet="",edDrag=null,edDragEndAt=0,edProgAt=null,edScrubRaf=0;
const TW=34;
// two stacked players: the hidden one loads the next piece, already at its first frame, so a cut is a swap, not a seek
const edMkVid=()=>{const v=document.createElement("video");v.playsInline=true;v.preload="auto";return v};
let edVid=edMkVid(),edNext=edMkVid(),edWarm=true;const ED_LEAD=1.0,ED_HUSH=0.001;  // -60 dB, not 0: Chrome turns a silent player's audio off and needs ~190 ms to turn it back on
edVid.className="on";edNext.volume=ED_HUSH;
function edApply(v,s){if(v.playbackRate!==s.speed)v.playbackRate=s.speed;v.volume=Math.min(1,s.vol);if(v.muted!==(s.vol===0))v.muted=s.vol===0;
 v.style.transform=s.flip?"scaleX(-1)":""}
function edPrep(){const n=ED[edCur+1];if(!n)return;const key=`${n.file}|${n.in}`;if(edNext.dataset.key===key)return;
 edNext.dataset.key=key;edNext.muted=false;edNext.volume=ED_HUSH;edNext.pause();const go=()=>{edNext.currentTime=Math.max(0,n.in-ED_LEAD*n.speed)};
 if(edNext.dataset.src!==`/recording/parts/${n.file}`){edNext.dataset.src=`/recording/parts/${n.file}`;edNext.onloadedmetadata=go;edNext.src=edNext.dataset.src}else go()}
function edSwap(){const n=ED[edCur+1];if(!n||edNext.dataset.key!==`${n.file}|${n.in}`||edNext.seeking||edNext.readyState<2)return false;
 if(edNext.paused||Math.abs(edNext.currentTime-n.in)>0.15)edNext.currentTime=n.in;  // not warmed up in time: jump (the old way)
 const old=edVid;edVid=edNext;edNext=old;edApply(edVid,n);edVid.className="on";old.className="";if(edVid.paused)edVid.play();old.pause();old.volume=0;
 old.dataset.key="";edCur++;edT=edStart(edCur);return true}
const edDur=s=>(s.out-s.in)/s.speed, edTotal=()=>ED.reduce((a,s)=>a+edDur(s),0);
const edStart=i=>ED.slice(0,i).reduce((a,s)=>a+edDur(s),0);
const fmt=t=>{t=Math.max(0,t);const m=Math.floor(t/60),s=(t%60).toFixed(1);return `${m}:${s.padStart(4,"0")}`};
const fmtR=t=>t<60?`${Math.round(t)}s`:`${Math.floor(t/60)}:${String(Math.round(t%60)).padStart(2,"0")}`;
function edBusy(){const r=(S.edit||{}).render||{};return r.status==="rendering"}
function edLocked(){return edBusy()||(S.record||{}).status==="pending"}
function edSync(){const E=S.edit||{},sig=JSON.stringify((E.parts||[]).map(p=>p.file));
 EDP=Object.fromEntries((E.parts||[]).map(p=>[p.file,p]));
 if(ED===null||sig!==edPartsSig){edPartsSig=sig;ED=JSON.parse(JSON.stringify(E.timeline||[]));edHist=[];edRedo=[];edSel=Math.min(edSel,ED.length-1)}}
function edLocate(t){let a=0;for(let i=0;i<ED.length;i++){const d=edDur(ED[i]);if(t<a+d-1e-3||i===ED.length-1)return{i,local:ED[i].in+Math.min(d,Math.max(0,t-a))*ED[i].speed};a+=d}return{i:0,local:0}}
function edLoad(src){return new Promise(r=>{if(edVid.dataset.src===src&&edVid.readyState>=1)return r();edVid.dataset.src=src;edVid.onloadedmetadata=()=>r();edVid.src=src})}
async function edShow(t){if(!ED.length)return;edT=Math.max(0,Math.min(t,edTotal()));const {i,local}=edLocate(edT),s=ED[i];edCur=i;
 await edLoad(`/recording/parts/${s.file}`);edVid.currentTime=local;edVid.playbackRate=s.speed;
 edVid.volume=Math.min(1,s.vol);edVid.muted=s.vol===0;edVid.style.transform=s.flip?"scaleX(-1)":"";edHead()}
async function edPlay(){if(!ED.length)return;edPrevVid.pause();edEnhVid.pause();if(edT>=edTotal()-0.05)edT=0;edPlaying=true;edBtn();await edShow(edT);edVid.play();requestAnimationFrame(edTick)}
function edPause(){edPlaying=false;edVid.pause();edNext.pause();edBtn();edBarDraw()}
async function edTick(){if(!edPlaying)return;if(!edSwitch&&edCur>=0&&ED[edCur]){const s=ED[edCur];edT=edStart(edCur)+(edVid.currentTime-s.in)/s.speed;
  const left=(s.out-edVid.currentTime)/s.speed;
  if(left<2)edPrep();  // start loading the next piece 2 s before the cut
  // Chrome needs ~250 ms to start a paused player, so the hidden one runs (muted, in the cut-out footage just
  // before the next piece) from ~1 s before the cut, its speed steered each frame to reach the piece's first
  // frame exactly when this piece ends; the cut then only swaps players and unmutes
  const n=ED[edCur+1];
  if(edWarm&&n&&left<ED_LEAD&&edNext.dataset.key===`${n.file}|${n.in}`&&!edNext.seeking&&edNext.readyState>=2){
   if(edNext.paused){edNext.muted=false;edNext.volume=ED_HUSH;edNext.playbackRate=n.speed;edNext.play().catch(()=>{})}
   else{const want=left<0.3?n.speed:Math.max(0.25,Math.min(4,(n.in-edNext.currentTime)/left));  // steady for the last 0.3 s
    if(Math.abs(edNext.playbackRate-want)>0.02)edNext.playbackRate=want}}
  if(edVid.currentTime>=s.out-0.03||edVid.ended){if(edCur+1<ED.length){if(!edSwap()){edSwitch=true;await edShow(edStart(edCur+1)+0.001);edSwitch=false;if(edPlaying)edVid.play()}}
   else{edT=edTotal();edPause()}}edHead()}requestAnimationFrame(edTick)}
function edBtn(){const b=document.getElementById("edPlayBtn");if(b)b.innerHTML=ic(edPlaying?"pause":"play")}
function edTimeTxt(){const tm=document.getElementById("edTime");if(tm)tm.innerHTML=`${fmt(edT)} <span>/ ${fmt(edTotal())}</span>`}
function edHead(){edTimeTxt();const sc=document.getElementById("edSc");
 if(sc&&!edDrag){const x=Math.round(edT*edPPS);if(Math.abs(sc.scrollLeft-x)>=1){edProgAt=x;sc.scrollLeft=x}}}
function edOnScroll(){const sc=document.getElementById("edSc");if(!sc||edDrag)return;clearTimeout(edSnapT);edSnapT=setTimeout(edSettle,140);
 if(edProgAt!==null&&Math.abs(sc.scrollLeft-edProgAt)<2){edProgAt=null;return}edProgAt=null;
 if(edPlaying)edPause();edT=Math.max(0,Math.min(edTotal(),sc.scrollLeft/edPPS));edTimeTxt();
 cancelAnimationFrame(edScrubRaf);edScrubRaf=requestAnimationFrame(async()=>{if(!ED.length)return;const {i,local}=edLocate(edT),s=ED[i];edCur=i;
  await edLoad(`/recording/parts/${s.file}`);edVid.currentTime=local;edVid.style.transform=s.flip?"scaleX(-1)":""})}
function edWheel(e){const sc=e.currentTarget;
 if(e.ctrlKey){e.preventDefault();edZoom(Math.exp(-e.deltaY*0.01));return}  // trackpad pinch arrives as ctrl+wheel
 if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){e.preventDefault();sc.scrollLeft+=e.deltaY}}
// drag the timeline with the mouse to scroll it (touch scrolls natively); a drag never counts as a click on a piece
let edPan=null;
function edPanStart(e){if(e.pointerType==="touch"||e.button!==0||edDrag||e.target.closest("button,.edx-h"))return;
 const sc=e.currentTarget;edPan={sc,x0:e.clientX,s0:sc.scrollLeft,moved:false};
 window.addEventListener("pointermove",edPanMove);window.addEventListener("pointerup",edPanEnd,{once:true})}
function edPanMove(e){if(!edPan)return;const dx=e.clientX-edPan.x0;
 if(!edPan.moved&&Math.abs(dx)<4)return;if(!edPan.moved){edPan.moved=true;edPan.sc.classList.add("pan")}
 edPan.sc.scrollLeft=edPan.s0-dx}
function edPanEnd(){window.removeEventListener("pointermove",edPanMove);if(!edPan)return;
 if(edPan.moved){edDragEndAt=Date.now();edPan.sc.classList.remove("pan")}edPan=null}
function edZoom(f){edPPS=Math.max(3,Math.min(240,edPPS*f));edTrack();edHead()}
function edQueueSave(){clearTimeout(edSaveT);edSaveT=setTimeout(edSaveNow,400)}
function edChange(fn){edHist.push(JSON.stringify(ED));if(edHist.length>60)edHist.shift();edRedo=[];fn();edFixGroups();edSel=Math.min(edSel,ED.length-1);
 edT=Math.min(edT,edTotal());edTrack();edShow(edT);edQueueSave()}
function edAfterHist(){edSel=Math.min(edSel,ED.length-1);edT=Math.min(edT,edTotal());edTrack();edShow(edT);edQueueSave()}
async function edSaveNow(){clearTimeout(edSaveT);if(ED===null)return;await fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},
 body:JSON.stringify({stage:"record",action:"edit-save",timeline:ED})})}
let edMsgTxt="",edMsgUntil=0;  // kept here too, so a redraw of the editor (status refresh) doesn't wipe it
function edMsg(t,ms){edMsgTxt=t;edMsgUntil=Date.now()+(ms||3500);const m=document.getElementById("edMsg");if(m){m.textContent=t;clearTimeout(m._t);m._t=setTimeout(()=>m.textContent="",ms||3500)}}
const edNewId=()=>"s"+Date.now().toString(36)+Math.random().toString(36).slice(2,6);
const edTarget=()=>edSel>=0?edSel:edLocate(edT).i;  // the selected piece, else the one under the playhead
// Joined pieces share a group id g: one block on the timeline (selected, moved, sped up, muted, mirrored or deleted
// together) while every cut inside it stays, so nothing deleted comes back. Two halves of a split that still
// touch are merged back into one piece instead.
const edSameG=(i,j)=>!!(ED[i]&&ED[j]&&ED[i].g&&ED[i].g===ED[j].g);
function edRange(i){if(i<0||!ED[i])return[i,i];let a=i,b=i;while(a>0&&edSameG(a-1,i))a--;while(b<ED.length-1&&edSameG(b+1,i))b++;return[a,b]}
const edTouch=(a,b)=>!a.pause&&!b.pause&&a.file===b.file&&Math.abs(b.in-a.out)<0.02&&a.speed===b.speed&&a.vol===b.vol&&a.flip===b.flip;
function edFixGroups(){  // a group of one is just a piece
 for(let i=0;i<ED.length;i++){if(ED[i].g&&!edSameG(i-1,i)&&!edSameG(i,i+1)){const {g,...rest}=ED[i];ED[i]=rest}}}
// the cut under the playhead (i = the piece before it); within 6 px or a frame. edJoinAt: between two separate
// pieces; edSeamAt: a cut inside a joined piece
function edCutAt(){const tol=Math.max(1/30,6/edPPS);for(let i=0;i<ED.length-1;i++){if(Math.abs(edT-edStart(i+1))<=tol)return i}return -1}
function edJoinAt(){const i=edCutAt();return i>=0&&!edSameG(i,i+1)?i:-1}
function edSeamAt(){const i=edCutAt();return i>=0&&edSameG(i,i+1)?i:-1}
let edSnapT=null;
function edSettle(){if(edPlaying||edPan||edDrag||!ED.length)return;const sc=document.getElementById("edSc");if(!sc)return;
 for(let i=1;i<ED.length;i++){const b=edStart(i);if(Math.abs(edT-b)*edPPS<=8&&Math.abs(edT-b)>1e-6){  // snap onto a cut
  edT=b;const x=Math.round(b*edPPS);if(Math.abs(sc.scrollLeft-x)>=1){edProgAt=x;sc.scrollLeft=x}edShow(edT);break}}
 edBarDraw()}
const ED_OPS={
 join(){const i=edJoinAt();if(i<0)return edMsg("Stop the playhead on a cut between two pieces to join them.");
  const a=ED[i],b=ED[i+1];
  const [a0]=edRange(i),[,b1]=edRange(i+1),g=a.g||b.g||edNewId(),touch=edTouch(a,b);
  edChange(()=>{for(let k=a0;k<=b1;k++)ED[k]={...ED[k],g};
   if(touch)ED.splice(i,2,{...ED[i],out:ED[i+1].out});  // two halves of a split: one piece again, no cut left
   edSel=-1});
  if(touch)return edMsg("Joined back into one piece.");
  edMsg("Joined into one piece. The cut inside stays as it is: nothing you deleted comes back.")},
 split(){if(!ED.length)return;
  const sm=edSeamAt();if(sm>=0){const [,b1]=edRange(sm),g=edNewId();edChange(()=>{for(let k=sm+1;k<=b1;k++)ED[k]={...ED[k],g};edSel=-1});
   return edMsg("Unjoined: they are two pieces again.")}
  const {i,local}=edLocate(edT),s=ED[i];if(local-s.in<0.1||s.out-local<0.1)return edMsg("Move the playhead inside a piece to split it.");
  edChange(()=>{const [,b1]=edRange(i);ED.splice(i,1,{...s,out:local},{...s,in:local,id:edNewId()});
   if(s.g){const g=edNewId();for(let k=i+1;k<=b1+1;k++)ED[k]={...ED[k],g}}  // splitting a joined piece makes two pieces
   edSel=-1})},
 trimStart(){if(!ED.length)return;const {i,local}=edLocate(edT),s=ED[i];if(s.out-local<0.1)return edMsg("Too close to the end of the piece.");
  edChange(()=>{ED[i]={...s,in:local};edT=edStart(i)})},
 trimEnd(){if(!ED.length)return;const {i,local}=edLocate(edT),s=ED[i];if(local-s.in<0.1)return edMsg("Too close to the start of the piece.");
  edChange(()=>{ED[i]={...s,out:local}})},
 del(){if(!ED.length)return;const [a,b]=edRange(edTarget());edChange(()=>{ED.splice(a,b-a+1);edSel=-1;edSheet=""})},
 dup(){if(!ED.length)return;const [a,b]=edRange(edTarget()),g=ED[a].g?edNewId():null;
  edChange(()=>{const blk=ED.slice(a,b+1).map(x=>{const y={...x,id:edNewId()};if(g)y.g=g;return y});ED.splice(b+1,0,...blk);edSel=b+1})},
 left(){const [a,b]=edRange(edTarget());if(a<1)return;const [pa]=edRange(a-1);
  edChange(()=>{const blk=ED.splice(a,b-a+1);ED.splice(pa,0,...blk);edSel=pa;edT=edStart(pa)})},
 right(){const [a,b]=edRange(edTarget());if(b>=ED.length-1)return;const [na,nb]=edRange(b+1),at=a+(nb-na)+1;
  edChange(()=>{const blk=ED.splice(a,b-a+1);ED.splice(at,0,...blk);edSel=at;edT=edStart(at)})},
 flip(){if(!ED.length)return;const [a,b]=edRange(edTarget()),f=!ED[a].flip;edChange(()=>{for(let k=a;k<=b;k++)ED[k]={...ED[k],flip:f}})},
 mute(){if(!ED.length)return;const [a,b]=edRange(edTarget()),v=ED[a].vol===0?1:0;edChange(()=>{for(let k=a;k<=b;k++)ED[k]={...ED[k],vol:v}})},
 keep(){const i=edTarget();if(!ED[i]||!ED[i].pause)return;edChange(()=>{const {pause,...r}=ED[i];ED[i]=r;edSel=-1});edMsg("Kept: this pause stays in the video.")},
 delPauses(){const n=ED.filter(x=>x.pause).length;if(!n)return;edChange(()=>{ED=ED.filter(x=>!x.pause);edSel=-1;edSheet=""});
  edMsg(`Deleted ${n} pause${n>1?"s":""}. Undo (⌘Z) brings them back.`)},
 undo(){if(!edHist.length)return edMsg("Nothing to undo.");edRedo.push(JSON.stringify(ED));ED=JSON.parse(edHist.pop());edAfterHist()},
 redo(){if(!edRedo.length)return edMsg("Nothing to redo.");edHist.push(JSON.stringify(ED));ED=JSON.parse(edRedo.pop());edAfterHist()}};
function edSpeedLive(v){v=Math.round(+v*20)/20;const b=document.getElementById("edSpd");if(b)b.textContent=v+"×";
 const [a,c]=edRange(edTarget());if(edCur>=a&&edCur<=c)edVid.playbackRate=v}  // hear it while dragging; the change is saved on release
function edSet(k,v){if(!ED.length)return;const [a,b]=edRange(edTarget());edChange(()=>{for(let i=a;i<=b;i++){const s={...ED[i]};
 if(k==="speed")s.speed=Math.round(Math.min(3,Math.max(0.5,+v))*20)/20;else if(k==="vol")s.vol=+v/100;ED[i]=s}})}
function edPick(i,e){if(e)e.stopPropagation();if(Date.now()-edDragEndAt<300||edLocked())return;i=edRange(i)[0];edSel=edSel===i?-1:i;if(edSel<0)edSheet="";edTrack()}
function edOpen(k){edSheet=edSheet===k?"":k;edTrack()}
// trimming: drag the white handles of the selected piece
function edGrab(e,i,side){e.stopPropagation();e.preventDefault();if(edLocked())return;edPause();
 edDrag={i,side,x0:e.clientX,s0:{...ED[i]},hist:JSON.stringify(ED)};
 window.addEventListener("pointermove",edDragMove);window.addEventListener("pointerup",edDragEnd,{once:true})}
function edDragMove(e){if(!edDrag)return;const {i,side,x0,s0}=edDrag,p=EDP[s0.file]||{dur:s0.out},ds=(e.clientX-x0)/edPPS*s0.speed,s={...s0};
 if(side==="l")s.in=Math.max(0,Math.min(s0.in+ds,s0.out-0.1));else s.out=Math.min(p.dur,Math.max(s0.out+ds,s0.in+0.1));
 ED[i]=s;edTrack();edTimeTxt();cancelAnimationFrame(edScrubRaf);
 edScrubRaf=requestAnimationFrame(async()=>{await edLoad(`/recording/parts/${s.file}`);edVid.currentTime=side==="l"?s.in:Math.max(s.in,s.out-0.04)})}
function edDragEnd(){const d=edDrag;window.removeEventListener("pointermove",edDragMove);if(!d)return;edDrag=null;edDragEndAt=Date.now();
 if(JSON.stringify(ED)!==d.hist){edHist.push(d.hist);edRedo=[]}
 edT=Math.max(0,d.side==="l"?edStart(d.i):edStart(d.i)+edDur(ED[d.i])-0.05);edTrack();edShow(edT);edQueueSave()}
function edMount(){const host=document.getElementById("edHost");if(!host)return;edSync();
 if(!(S.edit.parts||[]).length){host.innerHTML="";return}edDraw()}
// Merge & play: the whole timeline joined into one small video (sound blended at the joins), watched in one go.
// ✨ Auto: the same, measured and enhanced; Original and Enhanced switch at the same moment to compare.
const edMkPrev=()=>{const v=document.createElement("video");v.playsInline=true;v.preload="auto";
 v.addEventListener("play",()=>{if(edPlaying)edPause()});return v};
const edPrevVid=edMkPrev(),edEnhVid=edMkPrev();
let edPrevOpen=false,edPrevWant=false,edCmp="orig";
function edMerge(){edSaveNow().then(()=>{edPause();edPrevOpen=true;edPrevWant=true;edCmp="orig";post({stage:'record',action:'edit-preview'})})}
function edAuto(){edSaveNow().then(()=>{edPause();edPrevOpen=true;edPrevWant=true;edCmp="enh";post({stage:'record',action:'edit-enhance'})})}
function edEnhFresh(E){const J=E.enhanceJob||{};return J.status==="done"&&J.sig===E.sig&&J.v}
function edCompare(which){if(which===edCmp)return;const from=edCmp==="enh"?edEnhVid:edPrevVid,to=which==="enh"?edEnhVid:edPrevVid;
 const playing=!from.paused;to.currentTime=from.currentTime;from.pause();from.muted=true;to.muted=false;edCmp=which;
 from.classList.remove("on");to.classList.add("on");from.controls=false;to.controls=true;if(playing)to.play().catch(()=>{});
 document.querySelectorAll(".edx-ab button").forEach(b=>b.classList.toggle("on",b.dataset.k===which))}
function edMergePanel(E){if(!edPrevOpen)return "";const P=E.preview||{},J=E.enhanceJob||{},EN=E.enhance||{},fresh=P.status==="done"&&P.sig===E.sig;
 const busy=J.status==="rendering"?`${esc(J.step||"Enhancing")}… ${J.progress||0}%`:P.status==="rendering"?`Merging the whole take… ${P.progress||0}%`:"";
 const enh=edEnhFresh(E);if(!busy&&!enh&&edCmp==="enh")edCmp="orig";  // only once nothing is being made
 return `<div class="edx-merge">${busy?`<p style="margin:8px 0"><span class="spin"></span>${busy}</p>`
  :J.status==="error"?`<p class="err">${esc(J.error)}</p>`:P.status==="error"?`<p class="err">${esc(P.error)}</p>`:""}
  ${!busy&&P.v?`${enh?`<div class="edx-ab"><button data-k="orig" class="${edCmp==="orig"?"on":""}" onclick="edCompare('orig')">Original</button><button data-k="enh" class="${edCmp==="enh"?"on":""}" onclick="edCompare('enh')">Enhanced</button></div>`:""}
   <div class="edx-cmp" id="edPrevBox"></div>`:""}
  ${!busy&&enh&&(EN.report||[]).length?`<ul class="edx-rep">${EN.report.map(l=>`<li>${esc(l)}</li>`).join("")}</ul>
   <label class="row" style="gap:8px;font-size:14px;cursor:pointer"><input type="checkbox" ${EN.on?"checked":""} onchange="post({stage:'record',action:'edit-enhance-use',on:this.checked})">
   Use the enhancement in my take (Use as my take applies it at full quality)</label>`:""}
  <div class="row"><span class="info" style="flex:1">${busy?"":P.v?(fresh?(enh?"Switch Original ↔ Enhanced while it plays: it carries on from the same moment."
   :"The whole take in one go, as it will sound: the sound is blended at every join. Press Auto to enhance it and compare.")
   :"The timeline changed since this merge: press Merge or Auto again to hear the changes."):""}</span>
   <button class="ghost" onclick="edPrevOpen=false;edPrevVid.pause();edEnhVid.pause();edDraw()">Close</button></div></div>`}
function edMountPrev(E){const box=document.getElementById("edPrevBox"),P=E.preview||{},J=E.enhanceJob||{};if(!box)return;
 const enh=edEnhFresh(E);box.appendChild(edPrevVid);if(enh)box.appendChild(edEnhVid);
 const a=`/recording/preview.mp4?v=${P.v}`;if(edPrevVid.dataset.src!==a){edPrevVid.dataset.src=a;edPrevVid.src=a}
 if(enh){const b=`/recording/preview_enhanced.mp4?v=${J.v}`;if(edEnhVid.dataset.src!==b){edEnhVid.dataset.src=b;edEnhVid.src=b}}
 const cur=edCmp==="enh"&&enh?edEnhVid:edPrevVid,other=cur===edPrevVid?edEnhVid:edPrevVid;
 cur.classList.add("on");cur.controls=true;cur.muted=false;other.classList.remove("on");other.controls=false;other.muted=true;
 const ready=edCmp==="enh"?enh:P.status==="done";
 if(edPrevWant&&ready&&!((E.enhanceJob||{}).status==="rendering")){edPrevWant=false;cur.currentTime=0;cur.play().catch(()=>{})}}
// ⏸ Pauses: the server finds the silences in each upload (once a file); every one inside a piece is split out as
// its own piece, marked in yellow, with 0.1 s of quiet left on the speech side so no word is clipped. Nothing is
// deleted: tap one to watch it and delete it, keep it, or delete them all at once.
let edPzBusy=false;
async function edPauses(){if(edPzBusy||edLocked()||!ED.length)return;edPzBusy=true;edPause();edDraw();let msg="";
 try{await edSaveNow();
  const r=await fetch("/api/action",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({stage:"record",action:"edit-pauses"})}).then(r=>r.json());
  const P=r.pauses||{},PAD=0.1,MIN=0.2,out=[];let n=0,secs=0,lastG=null,runG=null;
  for(const s of ED){
   if(s.pause){const {g,...r0}=s;out.push(r0);runG=null;continue}
   const cuts=[];
   for(const [a,b] of (P[s.file]||[])){let x=Math.max(a,s.in),y=Math.min(b,s.out);if(y<=x)continue;
    if(x>s.in+1e-3)x+=PAD;if(y<s.out-1e-3)y-=PAD;
    if(x-s.in<0.1)x=s.in;if(s.out-y<0.1)y=s.out;  // no slivers of speech left at the ends of a piece
    if(y-x>=MIN)cuts.push([x,y])}
   let t=s.in,first=true;const pieces=[];
   const add=(a,b,pz)=>{const {g,pause,...r0}=s;const x={...r0,in:+a.toFixed(3),out:+b.toFixed(3),id:first?s.id:edNewId()};first=false;
    if(pz){x.pause=true;n++;secs+=(b-a)/s.speed}pieces.push(x)};
   for(const [x,y] of cuts){if(x>t)add(t,x,false);add(x,y,true);t=y}
   if(s.out>t)add(t,s.out,false);
   for(const x of pieces){  // joined pieces stay joined between the pauses
    if(x.pause||!s.g){runG=null;lastG=null;out.push(x);continue}
    if(s.g!==lastG||!runG){runG=edNewId();lastG=s.g}x.g=runG;out.push(x)}}
  if(!n)msg="No pauses found: the speech runs on without gaps of more than half a second.";
  else{edChange(()=>{ED=out;edSel=-1;edSheet=""});
   msg=`Found ${n} pause${n>1?"s":""} (${secs.toFixed(1)} s), marked in yellow. Tap one to watch it, then delete or keep it.`}
 }catch(e){msg="Could not look for pauses: "+e}
 edPzBusy=false;edDraw();edMsg(msg,9000)}
function edUse(){edSaveNow().then(()=>{edPause();edSel=-1;edSheet="";post({stage:'record',action:'edit-render'})})}
function edDraw(){const host=document.getElementById("edHost");if(!host)return;const E=S.edit||{},Rn=E.render||{},R=S.record||{};
 const busy=Rn.status==="rendering",lk=edLocked(),later=ORDER.indexOf(S.stage)>ORDER.indexOf("record");
 host.innerHTML=`<div class="edx">
 <div class="edx-top"><h3>Editor</h3>
  <button class="edx-ic" title="Zoom out (or pinch the timeline)" onclick="edZoom(1/1.6)">${ic('minus')}</button><button class="edx-ic" title="Zoom in" onclick="edZoom(1.6)">${ic('plus')}</button>
  <button class="ghost" title="Join every piece into one video, sound blended at the joins, and play it in one go" ${!ED.length||lk||(E.preview||{}).status==="rendering"||(E.enhanceJob||{}).status==="rendering"?"disabled":""} onclick="edMerge()">${ic('layers')}Merge &amp; play</button>
  <button class="ghost" title="Measure loudness, brightness and colour, fix them, and compare Original with Enhanced" ${!ED.length||lk||(E.preview||{}).status==="rendering"||(E.enhanceJob||{}).status==="rendering"?"disabled":""} onclick="edAuto()">${ic('sliders')}Auto</button>
  <button class="ghost" title="Find the pauses in your speech and split each one out, marked in yellow, to review and delete" ${!ED.length||lk||edPzBusy?"disabled":""} onclick="edPauses()">${edPzBusy?'<span class="spin"></span>Finding pauses…':ic("pause")+"Pauses"}</button>
  ${busy?`<span class="info"><span class="spin"></span>Putting your take together… ${Rn.progress||0}%</span>`
   :R.status==="pending"?`<span class="info"><span class="spin"></span>Claude is checking the take</span>`
   :`<button class="go" ${ED.length?"":"disabled"} onclick="edUse()">Use as my take ›</button>`}</div>
 ${edMergePanel(E)}
 <div class="edx-pv" id="edVidBox"></div>
 <div class="edx-ctl"><div class="edx-time" id="edTime"></div>
  <button class="edx-ic edx-play" id="edPlayBtn" onclick="edPlaying?edPause():edPlay()" ${ED.length?"":"disabled"}>${ic('play')}</button>
  <div style="text-align:right"><button class="edx-ic" title="Undo (⌘Z)" onclick="ED_OPS.undo()" ${lk?"disabled":""}>${ic('undo')}</button><button class="edx-ic" title="Redo (⇧⌘Z)" onclick="ED_OPS.redo()" ${lk?"disabled":""}>${ic('redo')}</button></div></div>
 <div class="edx-tl"><div class="edx-sc" id="edSc" onscroll="edOnScroll()" onpointerdown="edPanStart(event)"><div class="edx-in" id="edIn"></div></div><div class="edx-ph"></div><button class="edx-join" id="edJoinDot" title="Join these two pieces" onclick="ED_OPS.join()">${ic('join')}</button></div>
 <div class="edx-sheet" id="edSheet"></div>
 <div class="edx-bar" id="edBar"></div>
 <div class="edx-foot"><div id="edMsg" style="min-height:18px;color:var(--warn)">${Date.now()<edMsgUntil?esc(edMsgTxt):""}</div>
  ${Rn.status==="error"?`<p class="err">${esc(Rn.error)}</p>`:""}
  ${later&&!busy?`<p class="info">The scenes are already written from your last take: using a new edit rewrites them from this one.</p>`:""}
  <span class="info">Scroll the timeline to move the playhead. Tap a piece to select it, then drag its white edges to trim. Stop on a cut (it snaps) to join two pieces. Keys: Space play, S split, J join, ⌫ delete, ⌘Z undo, ← → step a frame.</span></div></div>`;
 {const box=document.getElementById("edVidBox");box.appendChild(edNext);box.appendChild(edVid)}edMountPrev(E);
 document.getElementById("edSc").addEventListener("wheel",edWheel,{passive:false});
 edTrack();if(ED.length&&edCur<0)edShow(0);else edHead();edBtn();if(edPlaying)edVid.play()}
function edTrack(){const inn=document.getElementById("edIn"),sc=document.getElementById("edSc");if(!inn||!sc)return;
 const pps=edPPS,tot=edTotal(),lk=edLocked(),half=Math.round(sc.clientWidth/2);inn.style.padding=`0 ${half}px`;
 const step=[1,2,5,10,15,30,60,120,300,600].find(s=>s*pps>=56)||600,minor=step%5===0?step/5:step/2;let ticks="";
 for(let k=0;k*minor<=tot+1e-6;k++){const t=k*minor,maj=Math.abs(t/step-Math.round(t/step))<1e-6;
  ticks+=`<i class="${maj?"l":""}" style="left:${(t*pps).toFixed(1)}px"></i>`+(maj?`<b style="left:${(t*pps).toFixed(1)}px">${fmtR(t)}</b>`:"")}
 const [sa,sb]=edSel>=0?edRange(edSel):[-1,-2];
 const segs=ED.map((x,i)=>{const w=Math.max(4,edDur(x)*pps),p=EDP[x.file]||{},st=p.strip,cover=x.file.replace(/\.[^.]+$/,".jpg");let film="";
  if(p.kind==="audio")film=`<div class="aud">${ic('mic')}</div>`;
  else if(st){const n=Math.ceil(w/TW);for(let k=0;k<n;k++){const ts=x.in+((k*TW+TW/2)/pps)*x.speed,idx=Math.max(0,Math.min(st.n-1,Math.round(ts/st.every)));
   film+=`<div class="tile" style="background-image:url('/recording/parts/${st.file}');background-size:${st.n*TW}px 60px;background-position:-${idx*TW}px 0${x.flip?";transform:scaleX(-1)":""}"></div>`}}
  const fx=[x.speed!==1?(+x.speed.toFixed(2))+"×":"",x.vol===0?ic("mute"):x.vol!==1?Math.round(x.vol*100)+"%":"",x.flip?ic("flip"):""].filter(Boolean).join(" ");
  const gl=edSameG(i,i+1),gr=edSameG(i-1,i),insel=i>=sa&&i<=sb,[ga,gb]=edRange(i);
  return `<div class="edx-seg ${x.pause?"pz":""} ${insel?"sel":""} ${i===sa?"first":""} ${i===sb?"last":""} ${gl?"gl":""} ${gr?"gr":""}" style="width:${w.toFixed(1)}px" onclick="edPick(${i},event)">
   <div class="film" style="${!st&&p.kind!=="audio"?`background-image:url('/recording/parts/${cover}')`:""}">${film}</div>
   <span class="lab">${x.pause?(w>26?ic("pause")+(w>60?" "+edDur(x).toFixed(1)+"s":""):""):gr?"":(()=>{const d=ED.slice(ga,gb+1).reduce((t,y)=>t+edDur(y),0),ww=d*pps;return (ww>70?fmt(d):"")+(gb>ga&&ww>110?" · joined":"")})()}${fx&&w>40&&!gr?" "+fx:""}</span>
   ${insel&&!lk&&i===sa?`<div class="edx-h l" onpointerdown="edGrab(event,${i},'l')">‹</div>`:""}${insel&&!lk&&i===sb?`<div class="edx-h r" onpointerdown="edGrab(event,${i},'r')">›</div>`:""}</div>`}).join("");
 inn.innerHTML=`<div class="edx-ruler" style="width:${(tot*pps).toFixed(1)}px">${ticks}</div>
  <div class="edx-track" onclick="if(event.target===this&&edSel>=0&&Date.now()-edDragEndAt>300){edSel=-1;edSheet='';edTrack()}">${segs||'<span class="info" style="white-space:nowrap">Empty: add a video with +, or undo.</span>'}
  <button class="edx-add" title="Add videos" ${lk||upBusy?"disabled":""} onclick="event.stopPropagation();document.getElementById('take').click()">${ic('plus')}</button></div>`;
 edBarDraw()}
function edBarDraw(){const bar=document.getElementById("edBar");if(!bar||!ED)return;const lk=edLocked();
 const B=(icn,l,fn,dis)=>`<button ${lk||dis?"disabled":""} onclick="${fn}">${ic(icn)}${l}</button>`,s=edSel>=0?ED[edSel]:null;
 const j=edPlaying?-1:edJoinAt(),sm=edPlaying?-1:edSeamAt(),dot=document.getElementById("edJoinDot");
 if(dot)dot.classList.toggle("on",j>=0&&!lk);
 const [ra,rb]=s?edRange(edSel):[0,0];
 bar.innerHTML=s
  ?B("cut","Split","ED_OPS.split()")+B("clock","Speed","edOpen('speed')")+B(s.vol===0?"mute":"vol","Volume","edOpen('volume')")+B("flip","Mirror","ED_OPS.flip()")
   +B("copy","Duplicate","ED_OPS.dup()")+B("left","Move left","ED_OPS.left()",ra<1)+B("right","Move right","ED_OPS.right()",rb>=ED.length-1)
   +B("trash",s.pause?"Delete pause":"Delete","ED_OPS.del()")+(s.pause?B("pause","Keep pause","ED_OPS.keep()"):"")+B("check","Done","edSel=-1;edSheet='';edTrack()")
  :B("plus","Add video","document.getElementById('take').click()",upBusy)
   +(j>=0?B("join","Join","ED_OPS.join()"):sm>=0?B("cut","Unjoin","ED_OPS.split()"):B("cut","Split","ED_OPS.split()",!ED.length))
   +B("before","Cut before","ED_OPS.trimStart()",!ED.length)+B("after","Cut after","ED_OPS.trimEnd()",!ED.length)+B("folder","Uploads","edOpen('library')")
   +(ED.some(x=>x.pause)?B("trash",`Delete ${ED.filter(x=>x.pause).length} pauses`,"ED_OPS.delPauses()"):"");
 const E=S.edit||{},thumbs=new Set(E.thumbs||[]);let sh="";
 if(edSheet==="speed"&&s)sh=`Speed <span style="font-size:12px">0.5×</span><input type="range" min="0.5" max="3" step="0.05" value="${s.speed}" ${lk?"disabled":""} style="flex:1;min-width:160px;max-width:420px"
  oninput="edSpeedLive(this.value)" onchange="edSet('speed',this.value)"><span style="font-size:12px">3×</span><b id="edSpd" style="min-width:52px;color:var(--ink)">${(+s.speed.toFixed(2))}×</b>
  <button class="edx-chip ${s.speed===1?"on":""}" ${lk?"disabled":""} onclick="edSet('speed',1)">1×</button>`;
 else if(edSheet==="volume"&&s)sh=`Volume <input type="range" min="0" max="200" step="5" value="${Math.round(s.vol*100)}" ${lk?"disabled":""}
  oninput="this.nextElementSibling.textContent=this.value+'%'" onchange="edSet('vol',this.value)"><span>${Math.round(s.vol*100)}%</span>
  <button class="edx-chip ${s.vol===0?"on":""}" ${lk?"disabled":""} onclick="ED_OPS.mute()">Mute</button>`;
 else if(edSheet==="library")sh=`<span>Your uploads · tap one to add it to the end:</span>`+(E.parts||[]).map(p=>{const th=p.file.replace(/\.[^.]+$/,".jpg"),used=ED.some(x=>x.file===p.file);
  return `<button class="edx-chip" style="display:flex;align-items:center;gap:8px;padding:3px 12px 3px 3px" ${lk?"disabled":""} onclick="edAddPart('${p.file}')">
  ${thumbs.has(th)?`<img src="/recording/parts/${th}" style="width:24px;height:42px;object-fit:cover;border-radius:4px">`:`<span style="width:24px;text-align:center">${ic('mic')}</span>`}
  <span style="text-align:left">${esc(p.file.replace(/^\d+_/,""))}<br><span style="font-size:12px;color:var(--dim)">${fmt(p.dur)}${used?" · in the timeline":""}</span></span></button>`}).join("");
 document.getElementById("edSheet").innerHTML=sh}
document.addEventListener("keydown",e=>{if(view!=="record"||!ED||!document.getElementById("edSc"))return;
 const a=document.activeElement;if(a&&/^(TEXTAREA|INPUT|SELECT)$/.test(a.tagName))return;const k=e.key;
 if(k===" "){e.preventDefault();edPlaying?edPause():edPlay();return}
 if((e.metaKey||e.ctrlKey)&&k.toLowerCase()==="z"){e.preventDefault();if(!edLocked())e.shiftKey?ED_OPS.redo():ED_OPS.undo();return}
 if(e.metaKey||e.ctrlKey||e.altKey||edLocked())return;
 if(k==="s"||k==="S")ED_OPS.split();
 else if(k==="j"||k==="J")ED_OPS.join();
 else if((k==="Delete"||k==="Backspace")&&edSel>=0){e.preventDefault();ED_OPS.del()}
 else if(k==="ArrowLeft"||k==="ArrowRight"){e.preventDefault();edPause();edShow(edT+(k==="ArrowLeft"?-1:1)*(e.shiftKey?1:1/30)).then(edBarDraw)}
 else if(k==="Escape"){edSel=-1;edSheet="";edTrack()}});
window.addEventListener("resize",()=>{if(document.getElementById("edSc")){edTrack();edHead()}});
// Uploads start as soon as files are picked: a page refresh between picking and a separate button press
// used to drop the selection. The message lives in upMsg so a refresh mid-upload keeps showing progress.
let upMsg="",upBusy=false;
function setUp(t){upMsg=t;const p=document.getElementById("prog");if(p)p.textContent=t}
async function uploadParts(files){const fs=[...(files||[])];const inp=document.getElementById("take");if(inp)inp.value="";if(!fs.length||upBusy)return;
 upBusy=true;sig="";render();await edSaveNow();
 try{for(let k=0;k<fs.length;k++){const f=fs[k];const res=await new Promise(done=>{const x=new XMLHttpRequest();x.open("POST","/api/upload-part");x.setRequestHeader("X-Filename",f.name);
   x.upload.onprogress=e=>{if(e.lengthComputable)setUp(`Uploading ${fs.length>1?`${k+1} of ${fs.length} · `:""}${esc(f.name)} · ${Math.round(e.loaded/e.total*100)}%`)};
   x.onload=()=>{try{done(JSON.parse(x.responseText))}catch(e){done({ok:false,error:"upload failed"})}};x.onerror=()=>done({ok:false,error:"upload failed"});x.send(f)});
   if(!res.ok){setUp(res.error);return}}
  setUp(fs.length>1?`Uploaded ${fs.length} files: they're at the end of the timeline, in the order you picked them.`:"Uploaded: it's at the end of the timeline.")}
 finally{upBusy=false;sig="";await poll(true)}}
function edAddPart(file){const p=EDP[file];if(!p)return;edChange(()=>{ED.push({id:edNewId(),file,in:0,out:p.dur,speed:1,vol:1,flip:false});edSel=ED.length-1})}
function upload(input="take",url="/api/upload",prog="prog"){const f=document.getElementById(input).files[0];if(!f)return;const x=new XMLHttpRequest();
 x.open("POST",url);x.setRequestHeader("X-Filename",f.name);
 x.upload.onprogress=e=>{if(e.lengthComputable)document.getElementById(prog).textContent=`Uploading ${Math.round(e.loaded/e.total*100)}%`};
 x.onload=()=>{document.getElementById(prog).textContent="Uploaded";poll(true)};x.send(f)}
function renderAvatar(){const A=S.avatar||{},ph=A.phase||"image",kind=ph==="frames"?"frame":"clip";
 if(ph==="image"||ph==="rejected"){document.getElementById("list").innerHTML=`<p class="hold">${ph==="rejected"?"You chose to record yourself: upload your video in Recording.":"Upload your avatar photo in Recording first."}</p>`;return}
 const label={hook:"Hook, you on the bottom half",cta:"CTA, you full screen"};
 const cards=["hook","cta"].map(k=>{const it=A.items[k]||{},c=it[kind]||{},pend=c.status==="pending",err=c.error;
  const v=`?v=${it.frameV}${it.clipV}`;
  const media=kind==="frame"?(it.frameV?`<figure><img src="/avatar/${k}_start.png${v}"><figcaption>start picture</figcaption></figure>`:"")
   :(it.clipV?`<figure><video src="/avatar/${k}.mp4${v}" controls playsinline preload="metadata"></video><figcaption>avatar clip</figcaption></figure>`:"")
    +(it.frameV?`<figure><img src="/avatar/${k}_start.png${v}"><figcaption>start picture</figcaption></figure>`:"");
  const ready=kind==="frame"?it.frameV:it.clipV;
  const badge=pend?`<span class="badge b-pending"><span class="spin"></span>${c.note?"regenerating":"generating"}</span>`:err?`<span class="badge b-error">error</span>`:c.status==="approved"?`<span class="badge b-approved">${ic('check')}approved</span>`:"";
  return `<section class="card ${pend?"pending":err?"error":c.status||""}"><div class="meta"><span class="id">${label[k]}</span>${badge}</div>
   <p class="say">“${esc(it.line)}”</p><div class="media">${media}</div>${err?`<p class="err">${esc(err)}</p>`:""}
   ${pend?"":`<div class="row"><textarea data-k="av-${k}" placeholder="What should change? (optional)" oninput="notes['av-${k}']=this.value">${esc(notes['av-'+k]??"")}</textarea>
   <button class="ghost" onclick="post({stage:'avatar',id:'${k}',action:'avatar-regen',note:notes['av-${k}']||''});notes['av-${k}']=''">${ic('redo2')}Regenerate</button>
   <button class="${c.status==="approved"?"ghost":""}" ${ready?"":"disabled"} onclick="post({stage:'avatar',id:'${k}',action:'avatar-approve',note:notes['av-${k}']||''})">${ic('check')}Approve</button></div>`}</section>`}).join("");
 const head=ph==="frames"?`<p class="info">Step 1 of 2 · the start pictures (free). When both are approved, Claude starts a GPU pod and animates them on your audio (about 25 min, ≈ $0.45).</p>`
  :ph==="clips"?`<p class="info">Step 2 of 2 · your avatar speaking your hook and CTA. Approve both to go on to the scenes.</p>`
  :`<p class="info">Avatar approved. It goes into the hook and CTA of the final video.</p>`;
 document.getElementById("list").innerHTML=head+cards+(ph==="done"?"":`<div class="card"><div class="row" style="align-items:center"><span class="info" style="flex:1">Not happy with the avatar? Record the script on camera instead: the avatar is dropped and the video path takes over.</span>
  <button class="ghost" onclick="post({stage:'avatar',action:'avatar-reject'})">I'll record myself</button></div></div>`)}
poll(true);setInterval(()=>{const a=document.activeElement;if(!a||(a.tagName!=="TEXTAREA"&&a.tagName!=="INPUT"))poll()},2000);
</script></body></html>"""

import hashlib  # noqa: E402
PAGE_V = hashlib.sha1(PAGE.encode()).hexdigest()[:10]


def main() -> None:
    args = sys.argv[1:]
    cmd = args[0] if args else "serve"
    if cmd == "serve":
        port = int(args[args.index("--port") + 1]) if "--port" in args else 8765
        with locked():
            save_status(load_status())
        QUEUE.touch()
        import threading
        threading.Thread(target=backfill_strips, daemon=True).start()  # uploads from before the filmstrip
        # --lan: listen on the Wi-Fi too, to review from a phone. Anyone on that network can then use the page
        # (no login), so only on a home network.
        lan = "--lan" in args
        srv = ThreadingHTTPServer(("0.0.0.0" if lan else "127.0.0.1", port), Handler)
        url = f"http://127.0.0.1:{port}/"
        print(f"Studio: {url}  (queue: {QUEUE})", flush=True)
        if lan:
            ip = subprocess.run(["ipconfig", "getifaddr", "en0"], capture_output=True, text=True).stdout.strip()
            print(f"On your phone (same Wi-Fi): http://{ip or '<this Mac IP>'}:{port}/", flush=True)
        if "--no-open" not in args and sys.platform == "darwin":
            subprocess.run(["open", url])
        srv.serve_forever()
    elif cmd == "list":  # every talking-explainer project and where it is
        tpl = Path(__file__).resolve().parent
        root = tpl.parents[1] if (tpl.parents[1] / "projects").exists() else Path.cwd().parents[0].parent
        rows = []
        for d in sorted((root / "projects").iterdir()):
            if not (d / "studio.py").exists():
                continue
            stf = d / "review" / "status.json"
            st = json.loads(stf.read_text()) if stf.exists() else {"stage": "script"}
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime((stf if stf.exists() else d).stat().st_mtime))
            done = "exported" if (d / "exports").exists() else ""
            rows.append(f"{d.name:<28} {st.get('stage', '?'):<9} {when}  {done}")
        print(f"{'project':<28} {'stage':<9} last change")
        print("\n".join(rows) or "(none yet)")
    elif cmd == "new":  # a fresh project from this template
        import shutil
        tpl = Path(__file__).resolve().parent
        root = tpl.parents[1] if (tpl.parents[1] / "projects").exists() else Path.cwd()
        dest = root / "projects" / args[1]
        if dest.exists():
            sys.exit(f"{dest} already exists")
        dest.mkdir(parents=True)
        for f in list(tpl.glob("*.py")) + list(tpl.glob("*.sh")):
            shutil.copy(f, dest)
        # frames on the API (Seedream + Qwen Edit, the presenter's choice), clips on the GPU pod (Wan)
        (dest / "config.json").write_text(json.dumps({"cloud": "runpod", "startModel": "codex", "endModel": "codex",
                                                      "clipEngine": "wan", "clipSize": "auto"}, indent=2) + "\n")
        print(dest)
    elif cmd == "working":  # the agent is redoing these cards on its own: spinner, no buttons, until `done`
        stage, ids = args[1], args[2:]
        note = ids.pop() if ids and not re.match(r"^[A-Z]+\d*[a-z]?$", ids[-1]) else "redrawing"
        with locked():
            st = load_status()
            for i in ids:
                st["shots"][i][stage].update({"status": "pending", "error": "", "note": note})
            save_status(st)
    elif cmd in ("done", "fail", "review"):
        stage, ids = args[1], args[2:]
        err = ""
        if cmd == "fail":
            ids, err = ids[:-1], ids[-1]
        mark(stage, ids, {"done": "review", "review": "review", "fail": "review"}[cmd], err)
    elif cmd == "analysis":  # studio.py analysis analysis.json  (or - for stdin)
        src = sys.stdin.read() if len(args) < 2 or args[1] == "-" else Path(args[1]).read_text()
        write_analysis(json.loads(src))
        mark("analysis", [], "review")
        print(HERE / "analysis.json")
    elif cmd == "stage":
        with locked():
            st = load_status()
            st["stage"] = args[1]
            save_status(st)
    elif cmd == "show":
        with locked():
            st = load_status()
        print("stage:", st["stage"])
        for i, sh in st["shots"].items():
            print(i, {k: (v["status"] + (f" '{v['note']}'" if v.get("note") else "")) for k, v in sh.items()})
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
