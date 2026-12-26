"""Rebuild two live pitch edits and compare the results. Run with uv from the toolkit root."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from blender_render import find_blender

# Centre of the three inspected frames and inclusive limits for easing in and out.
WINDOWS = {"desk": (152, 134, 167), "kitchen": (495, 488, 510)}


def read(path):
    return json.loads(path.read_text())


def specs(example):
    kitchen = ROOT / "examples/blender-kitchen"
    if example == "desk":
        source = read(ROOT / "examples/blender-disk-panic/spec.json")
        actor, shot, pitch = "dev", "S3_face", -2
        timing = [("", .5), ("+1.05", .4)]
    else:
        source = read(kitchen / "spec.json")
        source["cast"][0].update({"from": "mara.json", "skin_smooth": 11})
        source["set"]["mug"]["grip"] = read(kitchen / "grips.json")["mara"]
        actor, shot, pitch = "mara", "T6_sip", 7
        timing = [("+1.85", .25), ("+2.55", .3)]

    edited = deepcopy(source)
    beats = edited["beats"]
    for (offset, duration), target in zip(timing, (pitch - 5, pitch)):
        beat = {"at": shot + offset, "do": "look", "target": target, "dur": duration}
        # Preserve the order of the existing actions, including the kitchen's carry sequence.
        if example == "desk":
            before = "S3_face+0.1" if not offset else "S3_face+1.15"
            beats.insert(next(i for i, b in enumerate(beats) if b["at"] == before), beat)
        else:
            beats.append(beat)
    return source, edited, {actor + "_neck.pitch": -5}


def blender(script, *args, scene=None):
    cmd = [find_blender(), "-b", "--factory-startup", "--disable-autoexec"]
    if scene:
        cmd.append(scene)
    subprocess.run([*cmd, "--python-exit-code", "1", "-P", script, "--", *args], check=True)


def build(example, folder):
    folder.mkdir(parents=True, exist_ok=False)
    source, edited, edits = specs(example)
    if example == "kitchen":
        fit = ROOT / "tests/fixtures/blender-fitted"
        shutil.copy(fit / "mara.json", folder)
        blender(ROOT / "lib/blender/fit_model.py", "--model", fit / "mara.glb",
                "--fit", fit / "fit.json", "--out", folder / "mara-fitted.blend")
    for label, spec in [("live", source), ("rebuilt", edited)]:
        path = folder / (label + ".json")
        path.write_text(json.dumps(spec, indent=2))
        out = folder / label
        out.mkdir()
        blender(ROOT / "lib/blender/compile.py", "--spec", path, "--out", out,
                "--mode", "check", "--engine", "cycles", "--res", "96x54")
        if not read(out / "checks.json")["passed"]:
            raise ValueError(f"{label} failed its scene checks")
        blender(Path(__file__).with_name("replay_sample.py").resolve(), out,
                str(WINDOWS[example][0]), next(iter(edits)), json.dumps(edits if label == "live" else {}),
                scene=out / "scene.blend")


def timing(checks):
    return (checks["fps"], checks["frames"], checks["duration"],
            [(s["id"], s["frames"], s["start"], s["dur"]) for s in checks["shots"]])


def difference(a, b, label):
    x, y = np.asarray(a), np.asarray(b)
    if x.shape != y.shape or not x.size:
        raise ValueError(f"{label} sample count changed")
    error = float(np.max(np.abs(x - y)))
    if not error <= 1e-6:
        raise ValueError(f"{label} changed by {error}")
    return error


def compare_frames(example, count, live, rebuilt):
    center, start, end = WINDOWS[example]
    expected = {str(f) for f in range(1, count + 1)}
    if live.keys() != expected or rebuilt.keys() != expected or count <= end:
        raise ValueError("Incomplete frame range")
    peaks = {"camera": 0, "neck": 0}
    held = 0
    for f in range(1, count + 1):
        a, b = live[str(f)], rebuilt[str(f)]
        if (a["cam"], a["lens"]) != (b["cam"], b["lens"]):
            raise ValueError(f"Camera or lens changed at {f}")
        fields = ["camera"]
        # The live offset lasts three frames. The source also eases into and out of it.
        if abs(f - center) <= 1 or not start <= f <= end:
            fields.append("neck")
        if example == "kitchen" and 467 <= f <= 523:
            fields.extend(["handle", "fingers"])
            held += 1
            if not (a["depth"] <= 1e-6 and b["depth"] <= 1e-6):
                raise ValueError(f"Finger inside handle at {f}")
        for key in fields:
            error = difference(a[key], b[key], f"{key} at {f}")
            peaks[key] = max(peaks.get(key, 0), error)
    if example == "kitchen" and held != 57:
        raise ValueError("Incomplete grip interval")
    return {"frames": count, "max_error": peaks, "held_frames": held}


def pixels(first, second):
    with Image.open(first) as a, Image.open(second) as b:
        if a.size != b.size or a.size != (640, 360):
            raise ValueError("Expected two 640 by 360 inspect renders")
        delta = np.abs(np.asarray(a.convert("RGB"), dtype=int) - np.asarray(b.convert("RGB"), dtype=int))
    return {"peak": int(delta.max()), "mean": float(delta.mean()), "pixels_over_one": int((delta > 1).any(axis=2).sum())}


def verify(example, folder):
    live, rebuilt = folder / "live", folder / "rebuilt"
    a, b = [read(d / "checks.json") for d in (live, rebuilt)]
    if not a["passed"] or not b["passed"] or timing(a) != timing(b):
        raise ValueError("Scene checks or shot timing changed")
    if read(live / "events.json") != read(rebuilt / "events.json"):
        raise ValueError("Events changed")
    report = compare_frames(example, a["frames"], read(live / "samples.json"), read(rebuilt / "samples.json"))
    center = WINDOWS[example][0]
    selected = range(center - 1, center + 2)
    report["rgb"] = {f: pixels(live / f"{f}.png", rebuilt / f"{f}.png") for f in selected}
    checks = list(report["rgb"].values())
    if example == "kitchen":
        # Measure the two sources of variation independently. Keep the direct
        # comparison as a separate limit on outliers and the affected area.
        checks = []
        for label, source in [("relative_to_absolute", live), ("absolute_to_rebuilt", rebuilt)]:
            report[label] = {f: pixels(live / f"absolute-{f}.png", source / f"{f}.png") for f in selected}
            checks.extend(report[label].values())
    (folder / "comparison.json").write_text(json.dumps(report, indent=2))
    if (any(row["peak"] > 32 or row["mean"] > .02 for row in checks)
            or any(row["peak"] > 32 or row["pixels_over_one"] > 230 for row in report["rgb"].values())):
        raise ValueError("Inspect the selected images. RGB differences exceeded the example limits")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=WINDOWS)
    parser.add_argument("folder", type=Path, help="new directory for both builds")
    args = parser.parse_args()
    folder = args.folder.resolve()
    build(args.example, folder)
    if args.example == "kitchen":
        probe = ROOT / "tests/fixtures/blender-contacts/fitted_grip.py"
        blender(probe, "--check-skin", "--dense", scene=folder / "rebuilt/scene.blend")
    print(json.dumps(verify(args.example, folder), indent=2))


if __name__ == "__main__":
    main()
