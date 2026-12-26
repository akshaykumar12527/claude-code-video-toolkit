"""Align one short English line locally and emit editable cues for lib/blender/visemes.py."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys

# These codes describe a pose, not a pronunciation. Map to the rig's own keys.
POSES = {
    phoneme: pose
    for pose, phones in {
        "R": "SIL +SPN+ +NSN+",
        "M": "P B M",
        "F": "F V",
        "W": "W UW UH",
        "O": "OW AO OY",
        "A": "AA AE AY AW AH",
        "E": "EH EY",
        "I": "IY IH Y",
        "S": "S Z SH ZH CH JH",
        "D": "D T TH DH N L",
        "U": "G K R ER NG HH",
    }.items()
    for phoneme in phones.split()
}


def cues(phones, trim=0):
    """Emit centres, holding closures and long pauses. Preserve raw spans separately."""
    if not math.isfinite(trim) or trim < 0:
        raise ValueError("Trim must be finite and nonnegative")
    out = []
    glides = {"AW": ("A", "W"), "OW": ("O", "W"), "AY": ("A", "I"), "OY": ("O", "I")}
    for phone in phones:
        start, end = phone["start"] - trim, phone["end"] - trim
        if end <= 0 or end <= start:
            continue
        pose = POSES[phone["phone"]]
        start = max(start, 0)
        # Match the precision of the output cues before testing exact thresholds.
        duration = round(end - start, 6)
        if phone["phone"] in glides and duration >= 0.10:
            first, last = glides[phone["phone"]]
            out.extend([[start + (end - start) * 0.28, first], [end - 0.025, last]])
        elif pose in ("M", "R") and duration >= 0.05:
            out.extend([[start + 0.01, pose], [end - 0.01, pose]])
        else:
            out.append([(start + end) / 2, pose])
    if not any(name != "R" for _, name in out):
        raise ValueError("No speech left after trimming")
    return [[round(t, 6), name] for t, name in out]


def align(audio, text):
    try:
        from pocketsphinx import Decoder
    except ImportError as exc:
        raise ValueError("Run with uv run --with pocketsphinx==5.0.4") from exc
    if not audio.is_file():
        raise ValueError("Give a local recording")
    line = re.sub(r"[.,!?;:()\s-]+", " ", text.lower().replace("’", "'")).strip()
    if not line or re.search("[^a-z' ]", line):
        raise ValueError("Use the spoken English words and spell out numbers")
    decoder = Decoder(lm=None, loglevel="ERROR", frate=100, samprate=16000)
    missing = [w for w in line.split() if not decoder.lookup_word(w)]
    if missing:
        raise ValueError("Supply a phonetic spelling for " + ", ".join(missing))
    data = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(audio.resolve()),
            "-t",
            "31",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "s16le",
            "-",
        ],
        stdout=subprocess.PIPE,
        check=True,
        timeout=60,
    ).stdout
    if not 0 < len(data) <= 30 * 32000:
        raise ValueError("Use a nonempty clip of at most 30 seconds")
    if not any(data):
        raise ValueError("Recording contains only digital silence")
    decoder.set_align_text(line)
    for second_pass in (False, True):
        if second_pass:
            decoder.set_alignment()
        decoder.start_utt()
        decoder.process_raw(data, full_utt=True)
        decoder.end_utt()
    alignment = decoder.get_alignment()
    if alignment is None:
        raise ValueError("No alignment. Check the recording and transcript")
    return [
        dict(
            word=word.name,
            phone=p.name,
            start=p.start / 100,
            end=(p.start + p.duration) / 100,
        )
        for word in alignment
        for p in word
        if p.duration > 0
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--text", required=True, help="Exact spoken words")
    parser.add_argument(
        "--trim",
        type=float,
        default=0,
        help="Seconds removed from the start in the edit",
    )
    args = parser.parse_args()
    try:
        phones = align(args.audio, args.text)
        print(
            json.dumps(
                dict(phones=phones, trim=args.trim, cues=cues(phones, args.trim)),
                indent=2,
            )
        )
    except (
        ValueError,
        RuntimeError,
        KeyError,
        OSError,
        subprocess.SubprocessError,
    ) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
