"""Compare the two locked Beacon step movies with reviewed local references."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from unreal_benchmark import compare_arc

LABELS = ("prompt", "pause")


def decode(path):
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-i",
            str(path.resolve()),
            "-map",
            "0:v:0",
            "-vf",
            "scale=480:270",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=60,
    )
    return np.frombuffer(raw, dtype=np.uint8).reshape((150, 270, 480))


def motion(frames):
    """Frame-to-frame changes in fixed regions, indexed by the later frame."""
    return {
        "feet": np.diff(frames[:, 185:255, 70:290].astype(np.float32), axis=0),
        "hand": np.diff(frames[:, 96:183, 275:369].astype(np.float32), axis=0),
    }


def similarity(a, b):
    denom = (
        float(np.sum(a * a, dtype=np.float64) * np.sum(b * b, dtype=np.float64)) ** 0.5
    )
    return float(np.sum(a * b, dtype=np.float64)) / denom if denom else 0.0


def alignment(reference, candidate, start, stop):
    # Compare identical candidate frames with each possible reference offset.
    a = candidate[start - 1 : stop - 1]
    scores = {
        shift: similarity(a, reference[start - 1 + shift : stop - 1 + shift])
        for shift in range(-4, 5)
    }
    margin = scores[0] - max(v for k, v in scores.items() if k)
    return dict(scores=scores, margin=margin, aligned=scores[0] > 0.5 and margin > 0)


def assess(references, candidate, label):
    ref = references[label]
    feet = alignment(ref["feet"], candidate["feet"], 6, 74)
    hand = alignment(ref["hand"], candidate["hand"], 75, 140)
    other = "pause" if label == "prompt" else "prompt"
    alternative = alignment(references[other]["hand"], candidate["hand"], 75, 140)
    margin = hand["scores"][0] - max(alternative["scores"].values())
    return dict(
        feet=feet,
        hand=hand,
        other_hand=alternative["scores"],
        reading_margin=margin,
        passed=feet["aligned"] and hand["aligned"] and margin > 0,
    )


def compare(reference, replay):
    pictures = {}
    for label in LABELS:
        name = label + ".mp4"
        if (reference / name).samefile(replay / name):
            raise ValueError(f"Choose a separate replay file for {label}")
        info = compare_arc(reference / name, replay / name)
        if (info["width"], info["height"]) != (960, 540):
            raise ValueError("Use the locked 960 by 540 step stage")
        pictures[label] = info
    refs = {label: motion(decode(reference / (label + ".mp4"))) for label in LABELS}
    results = {}
    for label in LABELS:
        candidate = motion(decode(replay / (label + ".mp4")))
        results[label] = dict(picture=pictures[label], **assess(refs, candidate, label))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    try:
        report = compare(args.reference, args.replay)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError) as exc:
        print(json.dumps(dict(error=str(exc))), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0 if all(r["passed"] for r in report.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
