#!/usr/bin/env python3
"""Read the hooks of public Reels and Shorts: spoken opening, first frames, caption and public counts. No login.

  uv run tools/hook_research.py search "how upi works" [--limit 15]
  uv run tools/hook_research.py channel @handle [--limit 15]
  uv run --extra whisper tools/hook_research.py read <link or video file>... [--seconds 10] [--lang hi] [--out DIR]

`search` lists YouTube videos of up to 3 minutes on a topic. `channel` ranks one creator's Shorts by how far each
beats that creator's own median: views alone mostly measure the size of the channel. Instagram has no search without a login: collect its links by hand.
`read` takes Instagram Reel links, YouTube links and local files (a screen recording). It sends no cookies, waits
between Instagram links and stops asking Instagram at the first refusal. The video is deleted after reading; the
opening frames and hooks.json stay in --out. yt-dlp comes from the installed Agent Reach, or from the PATH.
"""
import argparse
import json
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path
from statistics import median
from urllib.parse import urlparse

MAX_LINKS = 10
PAUSE = 5
SHORT = 180  # seconds; YouTube's own "Type: Shorts" search filter returned 0 to 1 results through yt-dlp (2026-12-28)
REFUSED = re.compile(r"login|log in|rate.?limit|429|401|403|not a bot|empty media response|checkpoint", re.I)


class Refused(RuntimeError):
    """The site declined to serve this without a login. Never retried."""


def ytdlp():
    exe = shutil.which("agent-reach")
    if exe:
        py = Path(exe).resolve().parent / "python"
        if py.exists():
            return [str(py), "-m", "yt_dlp"]
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    sys.exit("yt-dlp not found: install Agent Reach or yt-dlp first")


def site(target):
    """instagram, youtube or file; anything else is refused."""
    if Path(target).expanduser().is_file():
        return "file"
    u = urlparse(target)
    host = (u.hostname or "").lower()
    if u.scheme != "https":
        raise ValueError(f"not an https link or a file: {target}")
    if host in ("instagram.com", "www.instagram.com"):
        if not re.match(r"^/(?:[\w.]+/)?(?:reel|reels|p|tv)/[\w-]+/?$", u.path):
            raise ValueError(f"not a link to one Reel: {target}")
        return "instagram"
    if host in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"):
        return "youtube"
    raise ValueError(f"only Instagram, YouTube or a local file: {target}")


def run(args, timeout=150):
    base = ytdlp() + ["--ignore-config", "--no-warnings", "--no-playlist"]
    if shutil.which("node"):
        base += ["--js-runtimes", "node"]
    p = sp.run(base + args, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        err = (p.stderr.strip().splitlines() or ["unknown error"])[-1][:300]
        raise (Refused if REFUSED.search(err) else RuntimeError)(err)
    return p.stdout


def listing(target, limit):
    out = run(["--flat-playlist", "--dump-json", "--yes-playlist", "--playlist-end", str(limit), target])
    return [json.loads(x) for x in out.splitlines() if x.strip()]


def search(query, limit):
    rows = [r for r in listing(f"ytsearch{limit * 3}:{query}", limit * 3) if 0 < (r.get("duration") or 0) <= SHORT]
    rows.sort(key=lambda r: -(r.get("view_count") or 0))
    return [{"views": r.get("view_count"), "seconds": r["duration"], "title": r.get("title"), "channel": r.get("channel"),
             "url": f"https://www.youtube.com/watch?v={r['id']}"} for r in rows[:limit]]


def outliers(rows):
    """Each row's views over the median of all of them, best first."""
    rows = [r for r in rows if r.get("view_count")]
    if not rows:
        return []
    mid = median(r["view_count"] for r in rows)
    return [{"times_median": round(r["view_count"] / mid, 1), "views": r["view_count"], "title": r.get("title"),
             "url": f"https://www.youtube.com/shorts/{r['id']}"} for r in sorted(rows, key=lambda r: -r["view_count"])]


def channel(handle, limit):
    if not re.fullmatch(r"@[\w.-]+", handle):
        raise ValueError(f"not a YouTube handle such as @name: {handle}")
    # the quick listing has no view counts for Shorts, so each one is opened (2 to 3 s each)
    out = run(["--skip-download", "--ignore-errors", "--yes-playlist", "--playlist-end", str(limit), "--print",
               "%(.{id,title,view_count})j", f"https://www.youtube.com/{handle}/shorts"], timeout=60 + 8 * limit)
    return outliers([json.loads(x) for x in out.splitlines() if x.startswith("{")])


def fetch(target, kind, tmp):
    """(video path, public facts)"""
    if kind == "file":
        return Path(target).expanduser(), {"source": target}
    out = run(["-f", "b[height<=1280]/bv*[height<=1280]+ba/b", "--max-filesize", "200M", "--no-simulate",
               "--print", "after_move:%(.{uploader,channel,upload_date,duration,view_count,like_count,comment_count,"
               "title,description,filepath})j", "-o", str(tmp / "v.%(ext)s"), target])
    lines = [x for x in out.splitlines() if x.startswith("{")]
    if not lines:
        raise RuntimeError("nothing was downloaded")
    d = json.loads(lines[-1])
    return Path(d.pop("filepath")), {"source": target, **d}


def opening(video, seconds, lang, stem, out):
    """Spoken words of the first seconds (cut on word times) and the frames at 0, 1 and 3 s."""
    global MODEL
    frames = []
    for t in (0, 1, 3):
        f = out / f"{stem}_{t}s.jpg"
        sp.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf", "scale=360:-2",
                str(f)], check=False)
        if f.exists():
            frames.append(f.name)
    wav = out / f".{stem}.wav"
    # a few seconds more than asked, so the last word is not cut
    p = sp.run(["ffmpeg", "-v", "error", "-y", "-t", str(seconds + 3), "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                str(wav)], capture_output=True, text=True)
    if p.returncode or not wav.exists():
        return {"spoken": None, "note": "no sound", "frames": frames}
    try:
        if MODEL is None:
            import whisper
            MODEL = whisper.load_model("turbo")
        r = MODEL.transcribe(str(wav), language=lang, condition_on_previous_text=False, word_timestamps=True, fp16=False)
    finally:
        wav.unlink(missing_ok=True)
    words = [w for s in r["segments"] if s["no_speech_prob"] < .6 for w in s["words"] if w["start"] < seconds]
    if not words:
        return {"spoken": None, "note": "no speech found", "frames": frames}
    return {"spoken": "".join(w["word"] for w in words).strip(), "language": r["language"],
            "first_word_s": round(words[0]["start"], 2),
            "words_per_s": round(len(words) / max(.5, words[-1]["end"] - words[0]["start"]), 1), "frames": frames}


MODEL = None


def read(targets, seconds, lang, out):
    if len(targets) > MAX_LINKS:
        sys.exit(f"{len(targets)} links: read at most {MAX_LINKS} at a time")
    kinds = [site(t) for t in targets]  # refuse a bad link before anything is fetched
    out.mkdir(parents=True, exist_ok=True)
    rows, closed, asked = [], set(), False
    for n, (t, k) in enumerate(zip(targets, kinds), 1):
        row = {"n": n, "site": k, "source": t}
        if k in closed:
            rows.append({**row, "error": f"skipped: {k} already refused a link"})
            continue
        if k == "instagram":
            if asked:
                time.sleep(PAUSE)
            asked = True
        with tempfile.TemporaryDirectory() as tmp:
            try:
                video, facts = fetch(t, k, Path(tmp))
                row.update(facts, **opening(video, seconds, lang, f"{n:02d}", out))
            except Refused as e:
                closed.add(k)
                row["error"] = f"refused without a login: {e}"
            except (RuntimeError, sp.TimeoutExpired, OSError) as e:
                row["error"] = str(e)[:300]
        rows.append(row)
    (out / "hooks.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="short YouTube videos on a topic, most viewed first")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=15)
    c = sub.add_parser("channel", help="a creator's Shorts against their own median")
    c.add_argument("handle")
    c.add_argument("--limit", type=int, default=15)
    r = sub.add_parser("read", help="the opening of each Reel, Short or file")
    r.add_argument("targets", nargs="+")
    r.add_argument("--seconds", type=float, default=10)
    r.add_argument("--lang", help="spoken language, e.g. hi (default: detected)")
    r.add_argument("--out", type=Path, default=Path("hook-research"))
    a = ap.parse_args()
    try:
        rows = (search(a.query, a.limit) if a.cmd == "search" else channel(a.handle, a.limit) if a.cmd == "channel"
                else read(a.targets, a.seconds, a.lang, a.out))
    except (ValueError, RuntimeError) as e:
        sys.exit(str(e))
    print(json.dumps(rows, indent=1, ensure_ascii=False))
    return 1 if rows and all("error" in x for x in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
