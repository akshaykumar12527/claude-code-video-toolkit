"""Hook line: one 4-8 s moment from the talk, audio levelled and normalised to -16 LUFS so every line is as loud
as the next. usage: python3 hookline.py haul.json <start> <end> out.mp4"""
import json, subprocess, sys, os
from cfg import load
c = load(); a, b = float(sys.argv[2]), float(sys.argv[3]); out = os.path.expanduser(sys.argv[4])
tmp = out + ".tmp.mov"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", c["main"], "-ss", str(a), "-t", str(b - a), "-i", c["clean"],
                "-map", "0:v", "-map", "1:a", "-vf", "fps=30,format=yuv420p", "-af",
                "dynaudnorm=f=250:g=11:p=0.8:m=12,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=120:makeup=2,afade=t=in:d=0.04,areverse,afade=t=in:d=0.06,areverse",
                "-c:v", "libx264", "-crf", "15", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "pcm_s16le", tmp], check=True)
o = subprocess.run(["ffmpeg", "-nostats", "-i", tmp, "-af", "loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
j = json.loads(o[o.rindex("{"):o.rindex("}") + 1])
ln = (f"loudnorm=I=-16:TP=-1.5:LRA=7:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
      f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-c:v", "copy", "-af", ln, "-c:a", "aac", "-b:a", "192k", out], check=True)
os.remove(tmp); print("ok", out)
