"""Step 6. Check a cut: flags removed stretches that peak above -35 dB on the cleaned audio (speech may have been
dropped there). Then re-transcribe the cut (retx) and read it for sense: every sentence must follow on.
usage: python3 verify.py haul.json <section> <cut.mp4> [--tx]"""
import json, subprocess, sys, re, os
from cfg import load, section_ranges
c = load(); name = sys.argv[2]; cut = os.path.expanduser(sys.argv[3])
kept = sorted((s, e) for _, s, e in json.load(open(cut + ".map.json")))
bad = []
for a, b in section_ranges(c, name):
    cur = a
    for s, e in kept:
        if e <= a or s >= b: continue
        if s > cur + 0.05: bad.append((cur, s))
        cur = max(cur, e)
    if b > cur + 0.05: bad.append((cur, b))
flag = []
for s, e in bad:
    o = subprocess.run(["ffmpeg", "-nostats", "-ss", f"{s:.3f}", "-t", f"{e-s:.3f}", "-i", c["clean"], "-af", "astats=metadata=0:reset=0",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    pk = re.findall(r"Peak level dB: (-?[\d.inf]+)", o)
    p = float(pk[-1]) if pk and pk[-1] not in ("-inf", "inf") else -200
    if p > -35: flag.append((round(s, 2), round(e, 2), round(p, 1)))
print(f"{name}: {len(bad)} removed stretches, {len(flag)} with speech-level audio (check these were meant):", flag)
if "--tx" in sys.argv:
    import whisper
    m = whisper.load_model("large-v3-turbo", device="cpu")
    r = m.transcribe(cut, language="hi", condition_on_previous_text=False, fp16=False, temperature=0,
                     initial_prompt=c.get("prompt", "Meesho haul review."))
    txt = cut + ".tx.txt"
    open(txt, "w").write("\n".join(f"{s['start']:7.1f}  {s['text'].strip()}" for s in r["segments"]))
    print("transcript ->", txt)
