"""Step 3. Split each section into phrases (speech runs separated by >= 0.5 s of quiet on the cleaned audio) and
transcribe each phrase on its own. Writes work/ph_report.json: {section: [{i, t:[a,b], text}]}.
You then read it and pick the phrases to drop by hand (repeats, restarts, fillers, kid/crying, noise).
Never drop suit detailing. usage: uv run --extra whisper python phrases.py haul.json o1 o2 ..."""
import whisper, json, torch, numpy as np, sys, os
from cfg import load, section_ranges
c = load(); names = sys.argv[2:] or list(c["sections"])
torch.set_num_threads(6)
m = whisper.load_model("large-v3-turbo", device="cpu")
SR = 16000
audio = whisper.load_audio(c["wav16"]); clean = whisper.load_audio(c["clean"])
def env_db(a, b):
    x = clean[int(a*SR):int(b*SR)]; n = len(x)//160
    r = np.sqrt((x[:n*160].reshape(n, 160)**2).mean(1) + 1e-12)
    return np.convolve(20*np.log10(r), np.ones(5)/5, mode="same")
report = json.load(open(c["ph"])) if os.path.exists(c["ph"]) else {}
for name in names:
    rng = section_ranges(c, name)
    lo = max(0, min(a for a, _ in rng) - 1); hi = max(b for _, b in rng) + 1
    sp = env_db(lo, hi) > -50
    ph = []; i = 0; n = len(sp)
    while i < n:
        if sp[i]:
            j = i
            while j < n:
                if not sp[j]:
                    k = j
                    while k < n and not sp[k]: k += 1
                    if k - j >= 50 or k == n: break
                    j = k
                else: j += 1
            ph.append([lo + i/100, lo + j/100]); i = j
        else: i += 1
    ph = [p for p in ph if p[1] - p[0] >= 0.12]
    inside = lambda p: sum(max(0, min(p[1], b) - max(p[0], a)) for a, b in rng) >= 0.5*(p[1] - p[0])
    ph = [p for p in ph if inside(p)]
    out = []
    for k, p in enumerate(ph):
        seg = audio[int((p[0]-0.1)*SR):int((p[1]+0.1)*SR)]
        r = m.transcribe(seg, language="hi", condition_on_previous_text=False, fp16=False, temperature=0,
                         initial_prompt=c.get("prompt", "Meesho haul review, dupatta, fabric, size, border."))
        out.append({"i": k, "t": [round(p[0], 2), round(p[1], 2)], "text": r["text"].strip()})
    report[name] = out
    json.dump(report, open(c["ph"], "w"), ensure_ascii=False, indent=0)
    print(name, "phrases", len(out), "speech s", round(sum(p[1]-p[0] for p in ph), 1), flush=True)
