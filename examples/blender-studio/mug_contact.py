"""Measure one kitchen pickup in a checked scene with Blender's Python."""

import argparse
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from contacts import fitted_fingers, grip_samples


def measure(scene, body, side, start, pickup, locked, end, check_faces=False):
    """Use the table copy until the frame when the mug becomes hand held."""
    pads = fitted_fingers(scene.objects[body], side)
    if len(pads) != 5:
        raise ValueError(f"Expected five fingers, found {list(pads)}")
    for prop, frames, limits in (
        ("cup_table", range(start, pickup), {}),
        ("cup_hand", range(pickup, end + 1), dict(contact_start=locked, contact_end=end)),
    ):
        for part in ("handle", "body"):
            target = scene.objects[f"{prop}_{part}"]
            sequence = [(f, "hold" if f >= locked else "pickup" if f >= pickup else "table")
                        for f in frames]
            for row in grip_samples(bpy.context, target, pads, sequence, check_faces=check_faces, **limits):
                yield dict(row, target=target.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("body", help="Fitted body object name")
    parser.add_argument("start", type=int, help="First frame with the mug on the table")
    parser.add_argument("pickup", type=int, help="First frame with the mug in hand")
    parser.add_argument("locked", type=int, help="First frame to anchor drift")
    parser.add_argument("end", type=int, help="Last frame of intended contact")
    parser.add_argument("--check-faces", action="store_true", help="Also test complete finger faces for overlap")
    parser.add_argument("--side", choices=["left", "right"], default="left")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    scene = bpy.context.scene
    if not scene.frame_start <= args.start < args.pickup <= args.locked <= args.end <= scene.frame_end:
        parser.error("Expected start < pickup <= locked <= end within the scene")
    for row in measure(scene, **vars(args)):
        print("CONTACT", json.dumps(row, allow_nan=False))


if __name__ == "__main__":
    main()
