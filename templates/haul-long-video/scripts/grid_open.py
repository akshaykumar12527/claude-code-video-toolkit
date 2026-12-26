"""Hook opener (0-4 s): every outfit's try-on appears one after another as a column on a dark ground (#1a1414),
then all of them hold together. Replaces blurred-background flashes, which were rejected.
usage: python3 grid_open.py haul.json out.mp4 '[["o1",20],["o2",77],...]'  (outfit key, try-on second), 3-7 entries"""
import json, subprocess, sys, os
from cfg import load, tryon_path
c = load(); out = os.path.expanduser(sys.argv[2]); picks = json.loads(sys.argv[3])
n = len(picks); gap = 8; w = (1920 - gap*(n - 1))//n; w -= w % 2
x0 = (1920 - (n*w + gap*(n - 1)))//2; step = min(0.45, 2.4/n)
ins = []; fc = ["color=c=0x1a1414:s=1920x1080:r=30:d=4[bg]"]; cur = "bg"
for i, (key, src) in enumerate(picks):
    ins += ["-ss", str(src), "-t", "4", "-i", tryon_path(c, key)]
    ts = round(i*step, 2)
    fc.append(f"[{i}:v]fps=30,scale={w}:1080:force_original_aspect_ratio=increase,crop={w}:1080,setsar=1,format=yuva420p,fade=in:st=0:d=0.15:alpha=1,setpts=PTS-STARTPTS+{ts}/TB[p{i}]")
    fc.append(f"[{cur}][p{i}]overlay={x0 + i*(w + gap)}:0:eof_action=pass:enable='gte(t,{ts})'[o{i}]"); cur = f"o{i}"
fc.append(f"[{cur}]trim=0:4,format=yuv420p[v]")
FC = out + ".fc.txt"; open(FC, "w").write(";\n".join(fc))
subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-/filter_complex", FC, "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "15",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], check=True)
os.remove(FC); print("ok", out)
