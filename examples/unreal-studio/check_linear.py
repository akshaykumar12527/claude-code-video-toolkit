"""Generate a neutral exposure fixture and measure linear EXR patch centres."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/unreal_studio"))
from stage import CHART


def fixture(ev=0):
    scene = {
        "Camera": dict(
            type="camera",
            position=[-500, 0, 0],
            target=[0, 0, 0],
            lens=50,
            exposure_bias=ev,
        )
    }
    for i, label in enumerate(CHART):
        scene[label] = dict(
            type="cube",
            position=[0, (i % 5 - 2) * 56, 30 - 60 * (i // 5)],
            scale=[0.02, 0.50, 0.50],
            surface=label,
        )
    return scene


def read_rgb(path):
    import OpenEXR

    with OpenEXR.File(str(path), separate_channels=True) as image:
        channels = image.channels()
        rgb = np.stack([channels[c].pixels for c in "RGB"], axis=-1)
    if (
        rgb.shape != (1080, 1920, 3)
        or rgb.dtype != np.float16
        or not np.isfinite(rgb).all()
    ):
        raise ValueError("Expected finite 1920 by 1080 half-float RGB")
    return rgb.astype(np.float32)


def measure(rgb, ev):
    result = {}
    for i, (label, target) in enumerate(CHART.items()):
        x, y = 960 + (i % 5 - 2) * 410, 320 + 440 * (i // 5)
        patch = rgb[y - 15 : y + 16, x - 15 : x + 16]
        observed = np.median(patch, axis=(0, 1))
        expected = np.array(target) * 2.0**ev
        result[label] = dict(
            rgb=observed.tolist(),
            expected=expected.tolist(),
            passed=bool(np.allclose(observed, expected, atol=0.002, rtol=0.02)),
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ev", type=float, default=0, choices=(-1, 0, 1))
    parser.add_argument("frame", nargs="?", type=Path)
    args = parser.parse_args()
    if args.frame is None:
        print(json.dumps(fixture(args.ev), indent=2))
    else:
        results = measure(read_rgb(args.frame), args.ev)
        print(json.dumps(results, indent=2))
        sys.exit(0 if all(r["passed"] for r in results.values()) else 1)
