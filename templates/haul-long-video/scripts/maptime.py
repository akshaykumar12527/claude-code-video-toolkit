"""Map talk (source) seconds to a clean cut's timeline seconds, using the cut's .map.json.
usage: python3 maptime.py <cut.mp4> 299.0 440 ...   (prints source -> cut time, or 'dropped')"""
import json, sys, os
mp = json.load(open(os.path.expanduser(sys.argv[1]) + ".map.json"))
for s in map(float, sys.argv[2:]):
    hit = [t + (s - a) for t, a, b in mp if a <= s <= b]
    print(s, "->", round(hit[0], 2) if hit else "dropped")
