"""Measure Beacon's source motion against the sampled Unreal clip in centimetres."""

import json
from pathlib import Path
import math
import sys

from step_motion import stride


def preflight(source, sensor):
    """Check the local export against the stage before sending the FBX."""
    if len(source) != 301:
        raise ValueError("Expected 301 step keys")
    poses = []
    for frame in source[:-1]:
        pose = {}
        for key in ("Anchor", "FootL", "FootR", "Pad", "Wrist"):
            x, y, z = frame[key]
            pose[key] = [y, x, z]
        poses.append(pose)
    check(source, poses, sensor, exact_holds=True)


def check(source, imported, sensor, *, exact_holds=False):
    if len(source) != 301 or len(imported) != 300:
        raise ValueError("Check the 10 second action and closing source key")
    extent = [50 * v for v in sensor["scale"]]
    centre = sensor["position"]
    plane = centre[1] - extent[1]
    error = {key: 0.0 for key in ("Anchor", "FootL", "FootR", "Pad", "Wrist")}
    gaps = []
    for i, frame in enumerate(imported):
        ref = source[i]
        for key in error:
            x, y, z = ref[key]
            drift = math.dist(frame[key], (y, x, z))
            if not math.isfinite(drift) or drift > 0.15:
                raise ValueError(f"{key} drift at {i} of {drift:.4f} cm")
            error[key] = max(error[key], drift)
        root, feet = stride(i % 150)
        if abs(frame["Anchor"][1] - root) > 0.1:
            raise ValueError("Check root displacement")
        for side, (x, z) in feet.items():
            if math.dist(frame["Foot" + side], (0, x, z)) > 0.1:
                raise ValueError("Check foot motion")
        if not math.isfinite(plane) or not all(map(math.isfinite, ref["Furthest"])):
            raise ValueError("Invalid contact data")
        if ref["Furthest"][0] > plane + 0.001:
            raise ValueError("Hand passed the sensor plane")
        if min(abs(frame[k][2]) for k in ("FootL", "FootR")) > 0.1:
            raise ValueError("No grounded foot")
        t = i % 150
        start = 92 if i < 150 else 104
        if exact_holds:
            gap = plane - frame["Pad"][1]
            if gap < -0.005:
                raise ValueError(f"Pad penetrated the sensor at frame {i}")
            touching = gap <= 0.005
            if touching != (start <= t < start + 20):
                raise ValueError(f"Unexpected sensor timing at frame {i}")
        if start <= t < start + 20:
            pad = frame["Pad"]
            if math.dist(ref["Furthest"], ref["Pad"]) > 0.001 or any(
                abs(pad[k] - centre[k]) > extent[k] for k in (0, 2)
            ):
                raise ValueError("Pad outside the sensor face")
            gaps.append(plane - pad[1])
            if abs(gaps[-1]) > 0.1:
                raise ValueError("Check the hand contact")
    return dict(
        max_joint_error_cm=error,
        contact_samples=len(gaps),
        gap_cm=[min(gaps), max(gaps)],
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1])

    def read(name):
        return json.loads((folder / name).read_text())

    print(
        json.dumps(
            check(
                read("source.json")["samples"],
                read("imported.json")["samples"],
                read("stage.json")["scene"]["Sensor"],
            ),
            indent=2,
        )
    )
