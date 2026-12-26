"""Step 4. Keep-intervals from a drop list. Pads each kept phrase by 0.32 s (or half the gap to its neighbour) and
merges kept neighbours. 0.32 s is longer than the 0.167 s crossfade, so no word start or end is faded.
usage: python3 ivs.py haul.json o1 '[3,8,13]'   -> prints JSON intervals"""
import json, sys
from cfg import load
c = load(); name = sys.argv[2]; drop = set(json.loads(sys.argv[3]) if len(sys.argv) > 3 else [])
P = [p["t"] for p in json.load(open(c["ph"]))[name]]
keep = [k for k in range(len(P)) if k not in drop]
iv = []
for idx, k in enumerate(keep):
    a, b = P[k]
    pe = P[k-1][1] if k > 0 else a - 1; ns = P[k+1][0] if k + 1 < len(P) else b + 1
    a = max(a - 0.32, (a + pe)/2); b = min(b + 0.32, (b + ns)/2)
    if iv and idx > 0 and keep[idx-1] == k - 1 and a - iv[-1][1] < 0.36: iv[-1][1] = round(b, 2)
    else: iv.append([round(a, 2), round(b, 2)])
print(json.dumps(iv))
print(name, "kept", round(sum(b - a for a, b in iv), 1), "s in", len(iv), "pieces", file=sys.stderr)
