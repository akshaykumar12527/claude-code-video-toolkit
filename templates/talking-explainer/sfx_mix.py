#!/usr/bin/env python3
"""Sound effects under the narration: out/final.mp4 + sfx.json -> out/final.sfx.mp4 (final.mp4 is kept).

sfx.json is a list of cues, times in the final video:
    {"name": "clash", "file": "audio/sfx/clash.mp3", "at": 12.0, "vol": 0.45,
     "dur": 1.3, "fade_in": 0.05, "fade_out": 0.3, "skip": 0.0, "note": "M01: the arrows meet"}
  at        when the sound starts (s); place hits by measurement: tools/sync_check.py, then look at the frames
  vol       gain on the file (keep effects well under the voice: 0.1 to 0.5 for most)
  dur       how much of the file to use (default: all of it, to the end of the video)
  skip      start this far into the file
Sounds come from tools/sfx_search.py (Freesound CC0/CC-BY; a CC-BY sound needs its credit in the description)
or tools/sfx.py (ElevenLabs). After mixing, `tools/qc.py --render out/final.sfx.mp4 --fix` brings it to -14 LUFS.

    uv run sfx_mix.py            # writes out/final.sfx.mp4
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path.cwd()


def main() -> None:
    src = HERE / "out" / "final.mp4"
    cues = json.loads((HERE / "sfx.json").read_text())
    dur_video = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                     capture_output=True, text=True).stdout)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
    fl, mix = [], ["[0:a]"]
    for i, c in enumerate(cues, start=1):
        cmd += ["-i", str(HERE / c["file"])]
        d = min(float(c.get("dur", 999)), dur_video - c["at"])
        fi, fo = float(c.get("fade_in", 0.02)), float(c.get("fade_out", 0.2))
        chain = [f"atrim=start={c.get('skip', 0)}:duration={d:.3f}", "asetpts=PTS-STARTPTS",
                 "aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=stereo",
                 f"afade=t=in:d={fi}", f"afade=t=out:st={max(0.0, d - fo):.3f}:d={fo}",
                 f"volume={c.get('vol', 0.3)}", f"adelay={int(c['at'] * 1000)}:all=1"]
        fl.append(f"[{i}:a]" + ",".join(chain) + f"[s{i}]")
        mix.append(f"[s{i}]")
    # the voice stays at full level; effects are added under it (normalize=0 keeps amix from halving the voice)
    fl.append("".join(mix) + f"amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.79:level=false[a]")
    cmd += ["-filter_complex", ";".join(fl), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(HERE / "out" / "final.sfx.mp4")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("sfx mix failed: " + r.stderr[-400:])
    print(f"wrote out/final.sfx.mp4 with {len(cues)} sound effects")


if __name__ == "__main__":
    main()
