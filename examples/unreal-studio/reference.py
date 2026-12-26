"""Private 300-frame Linux reference. Only operate an already supervised blank worker."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT), str(HERE)]
import unreal_controller as studio
import unreal_snapshot as snapshot
import check_linear
import shot_plan
from lib.unreal_studio import edit

# Bind all three arcs to the same saved camera. Only transform keys differ.
VIEWS = {
    "wide": ([-265, 32, 92], 40),
    "detail": ([-155, -18, 75], -26),
    "next": ([-230, -115, 115], -42),
}
CUTS = [[0, "wide"], [92, "detail"], [100, "wide"], [150, "next"]]
STARTS = {"wide": 0, "detail": 0, "next": 150}
CUES = [92, 100, 150]
RATE = 48000


def cue():
    samples = np.zeros(10 * RATE, dtype="<i2")
    for frame in CUES:
        first = frame * 1600
        samples[first : first + 800] = 10000 * np.sin(
            np.arange(800) * 2 * np.pi * 1200 / RATE
        )
    return samples


def check_sound(samples):
    if abs(len(samples) - RATE * 10) > 1600:
        raise ValueError("Unexpected sound duration")
    hits = np.where(np.abs(samples.astype(float)) > 3000)[0]
    starts = hits[np.r_[True, np.diff(hits) > 1600]] if hits.size else []
    if len(starts) != 3 or max(abs(starts / 1600 - CUES)) > 1:
        raise ValueError("Decoded audio cues miss the edit")
    return (starts / 1600).tolist()


def verify_movie(movie):
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v",
                "-count_frames",
                "-show_entries",
                "stream=width,height,avg_frame_rate,nb_read_frames,start_time",
                "-of",
                "json",
                str(movie),
            ]
        )
    )["streams"]
    if len(info) != 1 or (
        info[0]["width"],
        info[0]["height"],
        info[0]["avg_frame_rate"],
        info[0]["nb_read_frames"],
        float(info[0]["start_time"]),
    ) != (1920, 1080, "30/1", "300", 0):
        raise ValueError("Unexpected reference video")
    sound = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(movie),
            "-map",
            "0:a:0",
            "-af",
            "aresample=48000:async=1:first_pts=0",
            "-ac",
            "1",
            "-f",
            "s16le",
            "-",
        ]
    )
    return check_sound(np.frombuffer(sound, dtype="<i2"))


def encode(folder, target):
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-framerate",
            "30",
            "-i",
            str(folder / "%06d.png"),
            "-f",
            "s16le",
            "-ar",
            "48000",
            "-ac",
            "1",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(target),
        ],
        input=cue().tobytes(),
        check=True,
    )
    return verify_movie(target)


def command(root, op, **args):
    return studio.execute(argparse.Namespace(project=root, op=op, **args))


def sequence(root, scene, degrees):
    studio.request(root, "apply", scene=studio.validate(scene))
    command(root, "save")
    result = command(root, "sequence", degrees=degrees, reading=None)
    return result["sequence"].split(".")[-1]


def render(root, arc, bounds=None, profile="hd"):
    print("MRQ", root.name, arc, bounds, flush=True)
    return command(root, "render", sequence=arc, bounds=bounds, profile=profile)


def chart(root):
    checks = []
    for ev in (-1, 0, 1):
        arc = sequence(root, check_linear.fixture(ev), 0)
        receipt = render(root, arc, [20, 23], "exr")
        for index in range(20, 23):
            path = Path(receipt["directory"]) / f"shot_{index:04}.exr"
            values = check_linear.measure(check_linear.read_rgb(path), ev)
            if not all(v["passed"] for v in values.values()):
                raise ValueError(f"Exposure chart failed at {ev}, {index}")
            checks.append(
                dict(ev=ev, index=index, sha256=studio.digest(path), patches=values)
            )
    return checks


def scene(label):
    data = studio.read(HERE / "stage.json")
    data["Camera"].update(position=VIEWS[label][0], exposure_bias=0)
    return studio.validate(data)


def prepare(root, out):
    out.mkdir(mode=0o700)
    studio.write(out / "chart.json", chart(root))
    arcs = {}
    for label, (_, angle) in VIEWS.items():
        arcs[label] = sequence(root, scene(label), angle)
        if label == "wide":
            first = render(root, arcs[label], [0, 150])
            folder = Path(first["directory"])
            for index in (0, 75, 149):
                with Image.open(folder / f"shot_{index:04}.png") as image:
                    if np.asarray(image.convert("RGB")).std() < 2:
                        raise ValueError("Flat reference")
            shutil.copyfile(folder / "studio.mp4", out / "pilot.mp4")
    studio.write(out / "arcs.json", arcs)
    (root.parent / "reference-active").touch()
    command(root, "stop", wait=True)
    take = snapshot.save(root, out / "store", arcs["wide"])
    if not set(arcs.values()) <= set(take["sequences"]):
        raise ValueError("Missing sequence in saved take")
    studio.write(out / "take.json", take)


@contextmanager
def editor(root):
    with (root.parent / (root.name + ".log")).open("x") as log:
        proc = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "tools/unreal_controller.py"),
                "--project",
                str(root),
                "start",
                "--idle-timeout",
                "600",
                "--max-seconds",
                "2400",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            until = time.monotonic() + 360
            while not (root / "session.json").exists():
                if proc.poll() is not None or time.monotonic() > until:
                    raise RuntimeError("Cold editor startup failed")
                time.sleep(1)
            status = command(root, "status")
            if status["build"] != 61469031:
                raise ValueError("Unexpected engine build")
            yield status["startup_s"]
        finally:
            if (root / "session.json").exists():
                command(root, "stop", wait=True)
            if proc.wait(timeout=45):
                raise RuntimeError("Editor did not exit cleanly")


def match(folder, other):
    """Compare every selected frame. Preserve per-frame errors for cut review."""
    errors = []
    for index in range(300):
        filename = f"{index:06}.png"
        with Image.open(folder / filename) as a, Image.open(other / filename) as b:
            delta = np.abs(
                np.asarray(a.convert("RGB"), dtype=np.int16)
                - np.asarray(b.convert("RGB"), dtype=np.int16)
            )
            errors.append([round(float(delta.mean()), 6), int(delta.max())])
    return errors


def mapped(folder, receipts):
    sha = edit.pack(folder, "hd", CUTS, STARTS, 300, receipts)
    edit.verify(folder, sha)
    frames = studio.read(folder / "edit.json")["frames"]
    for i, (label, index, _) in enumerate(frames):
        expected = "detail" if 92 <= i < 100 else "wide" if i < 150 else "next"
        if label != expected or index != (i if i < 150 else i - 150):
            raise ValueError("Wrong source selection")
    return sha


def repeat(out):
    take = studio.read(out / "take.json")["snapshot"]
    arcs = studio.read(out / "arcs.json")
    design = studio.read(HERE / "shot-plan.json")
    if design["cuts"] != CUTS or design["stop"] != 300:
        raise ValueError("Reference edit changed")
    jobs = shot_plan.layout(design, snapshot.manifest(HERE, {})["files"])["jobs"]
    inputs = dict(
        snapshot=take,
        arcs=arcs,
        build=61469031,
        design=shot_plan.identity(design),
        preset="HD deferred PNG 4 spatial 1 temporal AA off manual EV0",
        sources={
            str(p.relative_to(ROOT)): studio.digest(p)
            for p in [
                HERE / "reference.py",
                HERE / "Stage.uproject",
                HERE / "stage.json",
                HERE / "check_linear.py",
                studio.LIB / "editor.py",
                studio.LIB / "stage.py",
                ROOT / "tools/unreal_controller.py",
            ]
        },
    )
    studio.write(out / "inputs.json", inputs)
    trials = []
    for cycle in (1, 2):
        root = out.parent / f"restore-{cycle}"
        start = time.monotonic()
        restored = snapshot.restore(root, out / "store", take)
        if not set(arcs.values()) <= set(restored["sequences"]):
            raise ValueError("Restore incomplete")
        restore = time.monotonic() - start
        with editor(root) as startup:
            for kind in ("cold", "warm", "full"):
                if kind == "full" and cycle == 2:
                    continue
                tag = kind + str(cycle)
                folder = out / tag
                begin = time.monotonic()
                receipts = {}
                for label, job in jobs.items():
                    bounds = None if kind == "full" else [job["first"], job["stop"]]
                    receipts[label] = render(root, arcs[label], bounds)
                rendered = time.monotonic()
                sha = mapped(folder, receipts)
                checked = time.monotonic()
                sync = encode(folder, out / (tag + ".mp4"))
                finished = time.monotonic()
                row = dict(
                    tag=tag,
                    render_id=shot_plan.identity(inputs),
                    edit=sha,
                    restore_s=restore if kind == "cold" else 0,
                    startup_s=startup if kind == "cold" else 0,
                    queue_s={k: v["elapsed_s"] for k, v in receipts.items()},
                    render_and_preview_s=rendered - begin,
                    validation_s=checked - rendered,
                    encode_qc_s=finished - checked,
                    cues=sync,
                )
                if tag != "cold1":
                    row["errors"] = match(out / "cold1", folder)
                trials.append(row)
                studio.write(out / "trials.json", trials)
                print("Verified", tag, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["prepare", "repeat"])
    args = parser.parse_args()
    base = Path.home()
    if args.phase == "prepare":
        prepare(base / "film", base / "reference")
    else:
        repeat(base / "reference")
