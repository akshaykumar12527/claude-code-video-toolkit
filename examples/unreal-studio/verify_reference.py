"""Verify a private reference download offline and summarise the comparison evidence."""

import argparse
from pathlib import Path
import json
import math
import subprocess
import numpy as np
import reference as ref


def picture_cuts(movie):
    """Check all decoded transitions at review size for this synthetic edit."""
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(movie),
            "-vf",
            "scale=320:180",
            "-an",
            "-frames:v",
            "300",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    images = np.frombuffer(raw, dtype=np.uint8).reshape((300, 180, 320, 3))
    differences = np.abs(np.diff(images.astype(np.int16), axis=0)).mean(axis=(1, 2, 3))
    cuts = sorted((np.argsort(differences)[-3:] + 1).tolist())
    if cuts != ref.CUES:
        raise ValueError("Unexpected decoded cuts")
    return dict(
        cuts=cuts,
        cut_min=float(min(differences[np.array(cuts) - 1])),
        other_max=float(max(np.delete(differences, np.array(cuts) - 1))),
    )


def errors_at_cuts(errors):
    """Apply the U2 same-host envelope to the worker's native RGB comparisons."""
    if len(errors) != 300 or any(
        not (0 <= mean <= 0.001 and mean <= peak <= 128) for mean, peak in errors
    ):
        raise ValueError("Incomplete comparison or outside U2 tolerance")
    return [max(v[0] for v in errors[i - 3 : i + 3]) for i in ref.CUES]


def verify(folder):
    read = ref.studio.read
    inputs = read(folder / "inputs.json")
    if (
        inputs["build"] != 61469031
        or set(inputs["arcs"]) != set(ref.VIEWS)
        or len(set(inputs["arcs"].values())) != 3
        or inputs["arcs"] != read(folder / "arcs.json")
        or inputs["snapshot"] != read(folder / "take.json")["snapshot"]
        or set(inputs["sources"])
        != {
            "examples/unreal-studio/" + file
            for file in (
                "reference.py",
                "Stage.uproject",
                "stage.json",
                "check_linear.py",
            )
        }
        | {
            "lib/unreal_studio/editor.py",
            "lib/unreal_studio/stage.py",
            "tools/unreal_controller.py",
        }
    ):
        raise ValueError("Unexpected source set, engine or take")
    for key, sha in inputs["sources"].items():
        source = (ref.ROOT / key).resolve()
        if not source.is_relative_to(ref.ROOT) or ref.studio.digest(source) != sha:
            raise ValueError("Check out the matching worker revision")
    if inputs["design"] != ref.shot_plan.identity(read(ref.HERE / "shot-plan.json")):
        raise ValueError("Changed source recipe")
    take = inputs["snapshot"]
    store = folder / "store"
    assets = ref.snapshot.inventory(store, take)
    for sha in assets.values():
        ref.snapshot.check(store / sha, sha)
    if not set(inputs["arcs"].values()) <= set(ref.snapshot.sequences(assets)):
        raise ValueError("Incomplete Arc coverage")
    chart = read(folder / "chart.json")
    if [(c["ev"], c["index"]) for c in chart] != [
        (ev, i) for ev in (-1, 0, 1) for i in range(20, 23)
    ]:
        raise ValueError("Unexpected exposure coverage")
    for frame in chart:
        if set(frame["patches"]) != set(ref.check_linear.CHART):
            raise ValueError("Unexpected chart patches")
        for label, colour in ref.check_linear.CHART.items():
            rgb = frame["patches"][label]["rgb"]
            if len(rgb) != 3 or not all(
                math.isfinite(x) and abs(x - y) <= 0.002 + 0.02 * abs(y)
                for x, y in zip(rgb, [c * 2 ** frame["ev"] for c in colour])
            ):
                raise ValueError("Chart outside tolerance")
    rows = read(folder / "trials.json")
    if [r["tag"] for r in rows] != ["cold1", "warm1", "full1", "cold2", "warm2"]:
        raise ValueError("Missing or reordered reference runs")
    identity = ref.shot_plan.identity(inputs)
    frames = ref.edit.verify(folder / "cold1", rows[0]["edit"])
    index = read(folder / "cold1/edit.json")
    if (
        len(frames) != 300
        or index["cuts"] != ref.CUTS
        or index["starts"] != ref.STARTS
        or index["profile"] != "hd"
    ):
        raise ValueError("Unexpected reference edit")
    for row in rows:
        if row["render_id"] != identity or set(row["queue_s"]) != set(ref.VIEWS):
            raise ValueError("Inconsistent settings or setup coverage")
        if row["tag"] != "cold1":
            errors = row.pop("errors")
            row["seams"] = errors_at_cuts(errors)
            row["worst_mae"] = max(v[0] for v in errors)
            row["peak_error"] = max(v[1] for v in errors)
        movie = folder / (row["tag"] + ".mp4")
        row["decoded_cues"] = ref.verify_movie(movie)
        row["picture"] = picture_cuts(movie)
    return dict(
        render_id=identity,
        assets=len(assets),
        frames=len(frames),
        chart_patches=90,
        trials=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(verify(p.parse_args().folder), indent=2))
