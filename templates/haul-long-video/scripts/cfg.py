"""Shared config loader for the haul long-video scripts. Every script takes haul.json as its first argument."""
import json, os, sys

def load(path=None):
    path = path or sys.argv[1]
    c = json.load(open(path))
    ex = lambda p: os.path.expanduser(p) if isinstance(p, str) else p
    c["root"] = ex(c["root"])
    c["main"] = ex(c["main"])
    for o in c.get("outfits", []):
        o["tryons"] = [ex(t) for t in o.get("tryons", [])]
        if o.get("screenshot"): o["screenshot"] = ex(o["screenshot"])
    R = c["root"]
    c["dirs"] = {k: os.path.join(R, k) for k in ("work", "tryons", "aroll", "broll", "price", "hook", "final")}
    for d in c["dirs"].values(): os.makedirs(d, exist_ok=True)
    W = c["dirs"]["work"]
    c["wav48"] = os.path.join(W, "main48k.wav")
    c["clean"] = os.path.join(W, "main_clean.wav")
    c["wav16"] = os.path.join(W, "main16k.wav")
    c["tx"] = os.path.join(W, "main_tx.json")
    c["ph"] = os.path.join(W, "ph_report.json")
    c["_path"] = os.path.abspath(path)
    return c

def outfit(c, key):
    return next(o for o in c["outfits"] if o["key"] == key)

def section_ranges(c, name):
    """Keep ranges of a section in source seconds: keep [a,b] minus each cut [x,y]."""
    s = c["sections"][name]
    a, b = s["keep"]
    out, cur = [], a
    for x, y in sorted(s.get("cut", [])):
        if x > cur: out.append([cur, x])
        cur = max(cur, y)
    if b > cur: out.append([cur, b])
    return out

def tryon_path(c, key, i=0):
    return os.path.join(c["dirs"]["tryons"], f"{key}_{i}.mp4")
