"""Step 1. Audio extract + clean, 16 kHz copy for Whisper, try-ons to 1080x1920 SDR 30 fps.
usage: uv run python prep.py haul.json
HDR (HLG) try-ons are tone-mapped with macOS avconvert first: a plain ffmpeg pass washes the colours out."""
import subprocess, os, json, sys
from cfg import load, tryon_path
c = load()
run = lambda *a: subprocess.run(["nice", "-n", "10", *a], check=True)
CLEAN = ("highpass=f=75,afftdn=nr=10:nf=-62:tn=1,equalizer=f=220:t=q:w=1.2:g=-1.5,"
         "equalizer=f=3200:t=q:w=1.4:g=2,deesser=i=0.3,acompressor=threshold=-26dB:ratio=2.5:attack=10:release=150:makeup=3,"
         "dynaudnorm=f=400:g=15:p=0.7:m=6:s=8,alimiter=limit=0.9")
if not os.path.exists(c["clean"]):
    run("ffmpeg", "-v", "error", "-y", "-i", c["main"], "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s24le", c["wav48"])
    run("ffmpeg", "-v", "error", "-y", "-i", c["wav48"], "-af", CLEAN, "-c:a", "pcm_s24le", c["clean"])
    run("ffmpeg", "-v", "error", "-y", "-i", c["wav48"], "-ar", "16000", "-c:a", "pcm_s16le", c["wav16"])
    print("audio done", flush=True)
for o in c["outfits"]:
    for i, src in enumerate(o["tryons"]):
        out = tryon_path(c, o["key"], i)
        if os.path.exists(out): continue
        trc = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                              "-of", "csv=p=0", src], capture_output=True, text=True).stdout.strip()
        if trc in ("arib-std-b67", "smpte2084"):
            sdr = out + ".sdr.mov"
            run("avconvert", "-s", src, "-p", "Preset1920x1080", "-o", sdr, "--replace")
            src2 = sdr
        else:
            src2 = None
        run("ffmpeg", "-v", "error", "-y", "-i", src2 or src, "-vf", "scale=1080:1920:flags=lanczos,fps=30,format=yuv420p",
            "-an", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-threads", "4",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out)
        if src2: os.remove(src2)
        print("tryon", out, flush=True)
print("prep done")
