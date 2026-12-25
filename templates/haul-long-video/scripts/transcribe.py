"""Step 2. Full Whisper pass over the talk, for the section map. Writes work/main_tx.json and work/transcript.txt
(one line per segment, mm:ss). About 0.4x real time on CPU; run it alone (parallel heavy jobs hung the Mac).
usage: uv run --extra whisper python transcribe.py haul.json"""
import whisper, json, time, torch
from cfg import load
c = load(); torch.set_num_threads(6)
t = time.time()
m = whisper.load_model("large-v3-turbo", device="cpu")
r = m.transcribe(c["wav16"], language="hi", word_timestamps=True, verbose=False, condition_on_previous_text=False,
                 fp16=False, temperature=0, compression_ratio_threshold=None, logprob_threshold=None,
                 no_speech_threshold=0.5, initial_prompt=c.get("prompt", "Meesho haul, suit, dupatta, fabric, price, size."))
json.dump(r, open(c["tx"], "w"), ensure_ascii=False)
with open(c["tx"].replace("main_tx.json", "transcript.txt"), "w") as f:
    for s in r["segments"]:
        f.write(f"{int(s['start']//60):02d}:{s['start']%60:05.2f}  [{s['start']:.1f}-{s['end']:.1f}]  {s['text'].strip()}\n")
print("done", round(time.time() - t), "s, segments", len(r["segments"]))
