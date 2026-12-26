"""Step 5. Cut the talk to the given source intervals with a 0.167 s dissolve + audio crossfade at every cut,
so it plays as one shot. Video from the original, audio from main_clean.wav. Loudness -16 LUFS.
Writes <out>.map.json = [[timeline_t, src_start, src_end], ...].
usage: python3 build_aroll.py haul.json '<intervals json>' out.mp4 [--hard-audio]
--hard-audio: audio joins are hard cuts with 15 ms fades (video still dissolves), for a cut between two words
  with almost no pause, where the 0.167 s crossfade smears a word (learned on "welcome, wel-, welcome back").
Give every new version a NEW filename: Edits caches media by name."""
import json, subprocess, sys, os
from cfg import load
c = load(); iv = [x for x in json.loads(sys.argv[2]) if x[1] - x[0] > 0.45]; out = os.path.expanduser(sys.argv[3])
XF = 0.167; n = len(iv); HARD = "--hard-audio" in sys.argv
base = max(0, min(a for a, _ in iv) - 1); end = max(b for _, b in iv) + 1 + XF
fc = [f"[0:v]split={n}" + "".join(f"[sv{i}]" for i in range(n)), f"[1:a]asplit={n}" + "".join(f"[sa{i}]" for i in range(n))]
mp = []; t = 0
for i, (s, e) in enumerate(iv):
    ve = e + (XF if HARD and i < n - 1 else 0)
    fc.append(f"[sv{i}]trim={s-base:.3f}:{ve-base:.3f},setpts=PTS-STARTPTS,fps=30,format=yuv420p[v{i}]")
    fd = f",afade=t=in:d=0.015,afade=t=out:st={e-s-0.015:.3f}:d=0.015" if HARD else ""
    fc.append(f"[sa{i}]atrim={s-base:.3f}:{e-base:.3f},asetpts=PTS-STARTPTS{fd}[a{i}]")
    mp.append((round(t, 2), round(s, 2), round(e, 2))); t += (e - s) - (XF if i < n - 1 and not HARD else 0)
lv, la = "v0", "a0"; acc = iv[0][1] - iv[0][0]
for i in range(1, n):
    off = acc if HARD else acc - XF
    fc.append(f"[{lv}][v{i}]xfade=transition=fade:duration={XF}:offset={off:.3f}[xv{i}]")
    fc.append(f"[{la}][a{i}]concat=n=2:v=0:a=1[xa{i}]" if HARD else f"[{la}][a{i}]acrossfade=d={XF}:c1=tri:c2=tri[xa{i}]")
    lv, la = f"xv{i}", f"xa{i}"; acc = off + (iv[i][1] - iv[i][0])
fc.append(f"[{lv}]null[v]"); fc.append(f"[{la}]anull[a]")
FC = out + ".fc.txt"; open(FC, "w").write(";\n".join(fc))
tmp = out + ".tmp.mov"
tags = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
subprocess.run(["nice", "-n", "10", "ffmpeg", "-v", "error", "-y", "-ss", f"{base:.3f}", "-t", f"{end-base:.3f}", "-i", c["main"],
                "-ss", f"{base:.3f}", "-t", f"{end-base:.3f}", "-i", c["clean"], "-/filter_complex", FC, "-map", "[v]", "-map", "[a]",
                "-threads", "4", "-c:v", "libx264", "-crf", "16", "-preset", "fast", *tags, "-c:a", "pcm_s16le", tmp], check=True)
o = subprocess.run(["ffmpeg", "-nostats", "-i", tmp, "-af", "loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"],
                   capture_output=True, text=True).stderr
j = json.loads(o[o.rindex("{"):o.rindex("}") + 1])
ln = (f"loudnorm=I=-16:TP=-1.5:LRA=7:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
      f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-c:v", "copy", "-af", ln, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
os.remove(tmp); os.remove(FC)
json.dump(mp, open(out + ".map.json", "w"))
print("pieces", n, "duration", round(t, 2))
