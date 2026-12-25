"""Measure Beacon's two fixations and rigid hand against the local focus set."""

import json
from pathlib import Path
import sys

import numpy as np

from check_step import check


def vectors(values, count):
    a = np.asarray(values, dtype=float)
    if a.shape != (count, 3) or not np.isfinite(a).all():
        raise ValueError("Expected finite 3D points")
    return a


def gaze(origin, tip, target, mask):
    """Report ray miss and angular error for each declared fixation window."""
    ray = (tip - origin) / 10
    if not np.allclose(np.linalg.norm(ray, axis=1), 1, atol=0.001):
        raise ValueError("Check sight marker length")
    delta = target - origin[mask]
    forward = (ray[mask] * delta).sum(axis=1)
    miss = np.linalg.norm(np.cross(ray[mask], delta), axis=1)
    angle = np.degrees(np.arctan2(miss, forward))
    if np.any(forward <= 0) or not np.all(angle <= 0.1):
        raise ValueError("Eye missed its target")
    return dict(
        samples=int(mask.sum()), max_deg=float(angle.max()), miss_cm=float(miss.max())
    )


def contact(wrist, axes, vertices, pad, time):
    # Source points are local offsets from the wrist in Blender centimetres.
    # Three child markers define the imported basis, including the XY swap.
    basis = (axes - wrist[:, None, :]) / 10
    if not np.allclose(
        basis @ basis.transpose(0, 2, 1), np.eye(3), atol=0.001
    ) or not np.all(np.linalg.det(basis) < 0):
        raise ValueError("Invalid wrist frame")
    hand = vertices @ basis + wrist[:, None, :]
    distances = 103.55054 - hand[:, :, 1]
    gap = distances.min(axis=1)
    hold = (time >= 92) & (time <= 111)
    if not np.all(abs(gap[hold]) <= 0.0005) or not np.all(gap[~hold] > 0.0005):
        raise ValueError("Hand penetration, missing hold or early contact")
    # Opposite corners can tie for the deepest vertex on the flat pad.
    nearest = np.linalg.norm(hand[hold] - pad[hold, None, :], axis=2).min(axis=1)
    if not np.all(nearest < 0.001) or not np.all(
        abs(103.55054 - pad[hold, 1]) <= 0.0005
    ):
        raise ValueError("Palm marker mismatch")
    touching = hand[distances <= 0.0005]
    if not np.all(abs(touching[:, [0, 2]] - [0, 49]) <= [8.5, 9]):
        raise ValueError("Outside sensor face")
    return dict(
        hold_samples=int(hold.sum()),
        gap_cm=[float(gap[hold].min()), float(gap[hold].max())],
        nearest_free_cm=float(gap[~hold].min()),
    )


def measure(source, imported, stage):
    sensor = stage["Sensor"]
    if (
        sensor["type"] != "cube"
        or sensor["position"] != [0, 109.05054, 49]
        or sensor["scale"] != [0.17, 0.11, 0.18]
        or sensor.get("rotation", [0, 0, 0]) != [0, 0, 0]
        or stage["Camera"]["position"] != [-264, 100, 64]
    ):
        raise ValueError("Use the focus stage")
    samples = imported["samples"]
    ticks = [i for i in range(2400) if i % 1200 <= 149 * 8]
    if imported["subdivisions"] != 8 or [row["tick"] for row in samples] != ticks:
        raise ValueError("Expected both readings in order at 240 Hz")
    keys = [row for row in samples if row["tick"] % 8 == 0]
    refs = source["samples"]
    report = check(refs, keys, sensor, exact_holds=True)
    data = {}
    for key in (
        "Wrist",
        "Pad",
        "PalmX",
        "PalmY",
        "PalmZ",
        "EyeL",
        "EyeR",
        "SightL",
        "SightR",
    ):
        data[key] = vectors([row[key] for row in samples], len(ticks))
        expected = vectors([row[key] for row in refs[:-1]], 300)[:, [1, 0, 2]]
        actual = data[key][np.array(ticks) % 8 == 0]
        if not np.all(np.linalg.norm(actual - expected, axis=1) < 0.02):
            raise ValueError(f"Check imported {key}")
    vertices = vectors(source["wrist_vertices"], 304)
    t = np.array(ticks) % 1200 / 8
    delayed = np.array(ticks) >= 1200
    beat = t - 12 * delayed
    report["surface"] = contact(
        data["Wrist"],
        np.stack([data["Palm" + k] for k in "XYZ"], axis=1),
        vertices,
        data["Pad"],
        beat,
    )
    tracking = (
        (t >= 19) & (beat <= 113) & ((t <= 63) | (t >= np.where(delayed, 83, 70)))
    )
    audience = (t <= 3) | (beat >= 130) | (delayed & (t >= 74) & (t <= 77))
    for side in "LR":
        origin, tip = data["Eye" + side], data["Sight" + side]
        report[side] = dict(
            sensor=gaze(origin, tip, [-6, 103.55054, 56], tracking),
            lens=gaze(origin, tip, stage["Camera"]["position"], audience),
        )
    return report


if __name__ == "__main__":

    def read(name):
        return json.loads((Path(sys.argv[1]) / name).read_text())

    print(
        json.dumps(
            measure(
                read("source.json"), read("imported.json"), read("stage.json")["scene"]
            ),
            indent=2,
        )
    )
