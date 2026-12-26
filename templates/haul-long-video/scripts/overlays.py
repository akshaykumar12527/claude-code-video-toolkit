"""Step 8 (overlay version). Cut every try-on named in the outfit specs into its own silent 1080x1920 clip with spare
footage on both sides, for use as overlays in Edits. Nothing is baked into her shot, so a try-on can be slipped,
moved or replaced in the app. Panels get a white left edge. Writes work/overlays.json: for each clip the section,
section-local start t, dur, and head (spare seconds before the wanted moment, trimmed off in Edits).
usage: python3 overlays.py <root> <key> [<key> ...]   (reads broll/spec_<key>.json, writes overlays/)"""
import json, os, subprocess, sys
root = os.path.expanduser(sys.argv[1]); H = 5.0
os.makedirs(f"{root}/overlays", exist_ok=True)
J = f"{root}/work/overlays.json"; plan = json.load(open(J)) if os.path.exists(J) else {}
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True, check=True).stdout)
for key in sys.argv[2:]:
    s = json.load(open(f"{root}/broll/spec_{key}.json")); items = []
    R = s.get("reveal")
    jobs = [("reveal", k, R["t"], 4.0, a, R.get("tryon", s["tryon"])) for k, a in enumerate(R["src"])] if R else []
    jobs += [("panel", i, p["t"], p["dur"], p["src"], p.get("tryon", s["tryon"])) for i, p in enumerate(s.get("panels", []))]
    for kind, i, t, d, src, tr in jobs:
        tr = os.path.expanduser(tr); a = max(0, src - H); b = min(dur(tr), src + d + H)
        out = f"{root}/overlays/{key}_{kind}{i+1}.mp4"
        vf = "fps=30,setsar=1" + (",drawbox=x=0:y=0:w=10:h=ih:color=white:t=fill" if kind == "panel" else "")
        if not os.path.exists(out):
            subprocess.run(["nice", "-n", "15", "ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", tr, "-an", "-vf", vf,
                "-threads", "4", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-g", "3", "-keyint_min", "1", "-sc_threshold", "0", "-bf", "0", "-refs", "1", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", out + ".part.mp4"], check=True)
            os.rename(out + ".part.mp4", out)
        items.append(dict(kind=kind, i=i + 1, t=t, dur=d, head=round(src - a, 3), len=round(dur(out), 3), file=out))
    plan[key] = dict(items=items, price=s.get("price"), crop_x=s.get("crop_x", 304))
    json.dump(plan, open(J, "w"), indent=1); print(key, "done", len(items), flush=True)
