"""Step 7. Bake B-roll into a clean section cut (times are section-local seconds):
- panels: side-by-side split, her shot cropped to 1312 px (crop_x picks which part of her frame stays) on the left,
  the try-on 608x1080 with a 6 px white edge on the right. NEVER overlay a panel on her shot: she holds the fabric
  up to the camera and an overlay covers it.
- reveal: 4 s full-frame 3-up of try-on moments, right after she introduces the outfit.
- price: the original screenshot, 540 px wide at (1343,186) for 7 s, "*Price may vary" under it.
Keep panels and the price card apart in time. Audio is copied untouched.
spec.json = {"clean": "...mp4", "out": "...mp4", "tryon": "...mp4", "crop_x": 304,
             "reveal": {"t": 3.4, "src": [16, 48, 112]},
             "price": {"t": 11.6, "png": "price/o1.png", "caption": "price/pricevary.png"},
             "panels": [{"t": 51.6, "dur": 10, "src": 86}, ...]}
A panel may set its own "tryon" path. usage: python3 broll.py spec.json"""
import json, subprocess, sys, os
s = json.load(open(sys.argv[1])); X = lambda p: os.path.expanduser(p)
cx = s.get("crop_x", 304)
ins = ["-i", X(s["clean"])]; fc = []; n = 1
P = s.get("panels", []); R = s.get("reveal"); C = s.get("price")
fc.append(f"[0:v]fps=30,format=yuv420p,split={len(P)+1}[base]" + "".join(f"[m{i}]" for i in range(len(P))))
cur = "base"
if R:
    for k, a in enumerate(R["src"]):
        ins += ["-ss", str(a), "-t", "4.2", "-i", X(R.get("tryon", s["tryon"]))]
        fc.append(f"[{n}:v]fps=30,scale=640:-2,crop=640:1080,setsar=1,setpts=PTS-STARTPTS[r{k}]"); n += 1
    fc.append(f"[r0][r1][r2]hstack=3,format=yuva420p,fade=in:st=0:d=0.2:alpha=1,fade=out:st=3.8:d=0.2:alpha=1,setpts=PTS-STARTPTS+{R['t']}/TB[rv]")
    fc.append(f"[{cur}][rv]overlay=0:0:eof_action=pass:enable='between(t,{R['t']},{R['t']+4})'[v_r]"); cur = "v_r"
for i, p in enumerate(P):
    t, d = p["t"], p["dur"]
    ins += ["-ss", str(p["src"]), "-t", str(d + 0.2), "-i", X(p.get("tryon", s["tryon"]))]
    fc.append(f"[{n}:v]fps=30,scale=-2:1080,crop=602:1080,pad=608:1080:6:0:white,setsar=1,setpts=PTS-STARTPTS[t{i}]"); n += 1
    fc.append(f"[m{i}]trim={t}:{t+d},setpts=PTS-STARTPTS,crop=1312:1080:{p.get('crop_x', cx)}:0,setsar=1[c{i}]")
    fc.append(f"[c{i}][t{i}]hstack=2,setpts=PTS-STARTPTS+{t}/TB[s{i}]")
    fc.append(f"[{cur}][s{i}]overlay=0:0:eof_action=pass:enable='between(t,{t},{t+d})'[v_p{i}]"); cur = f"v_p{i}"
if C:
    ins += ["-loop", "1", "-t", "7", "-i", X(C["png"])]; a = n; n += 1
    ins += ["-loop", "1", "-t", "7", "-i", X(C["caption"])]; b = n; n += 1
    t = C["t"]
    # fit the card in 540x640 so "*Price may vary" (y 842) never sits on a tall screenshot
    iw, ih = map(int, subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                                      X(C["png"])], capture_output=True, text=True).stdout.split(",")[:2])
    cw = 540 if 540 * ih / iw <= 640 else int(640 * iw / ih) // 2 * 2
    cxp = 1343 + (540 - cw) // 2
    fc.append(f"[{a}:v]scale={cw}:-1,format=yuva420p,fade=in:st=0:d=0.25:alpha=1,fade=out:st=6.75:d=0.25:alpha=1,setpts=PTS-STARTPTS+{t}/TB[pc]")
    fc.append(f"[{b}:v]format=yuva420p,fade=in:st=0:d=0.25:alpha=1,fade=out:st=6.75:d=0.25:alpha=1,setpts=PTS-STARTPTS+{t}/TB[pt]")
    fc.append(f"[{cur}][pc]overlay={cxp}:186:eof_action=pass:enable='between(t,{t},{t+7})'[v_c]")
    fc.append(f"[v_c][pt]overlay=1413:842:eof_action=pass:enable='between(t,{t},{t+7})'[v_t]"); cur = "v_t"
fc.append(f"[{cur}]format=yuv420p[vout]")
FC = X(s["out"]) + ".fc.txt"; open(FC, "w").write(";\n".join(fc))
subprocess.run(["nice", "-n", "15", "ffmpeg", "-v", "error", "-y", *ins, "-/filter_complex", FC, "-map", "[vout]", "-map", "0:a",
                "-threads", "4", "-filter_complex_threads", "2", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "copy", "-movflags", "+faststart", X(s["out"])], check=True)
os.remove(FC); print("ok", s["out"])
