"""Check an Unreal linear EXR chart through two pinned OpenColorIO views."""

import argparse
import json
from pathlib import Path

import numpy as np

from check_linear import measure, read_rgb

CONFIG = "cg-config-v5.0.0_aces-v2.1_ocio-v2.6"
SOURCE = "Linear Rec.709 (sRGB)"
DISPLAY = "sRGB - Display"
VIEW = "ACES 2.0 - SDR 100 nits (Rec.709)"


def transform(rgb, view=VIEW):
    import PyOpenColorIO as ocio

    if ocio.__version__ != "2.6.0":
        raise RuntimeError("Use opencolorio==2.6.0 for this reference")
    config = ocio.Config.CreateFromBuiltinConfig(CONFIG)
    processor = config.getProcessor(
        SOURCE, DISPLAY, view, ocio.TRANSFORM_DIR_FORWARD
    ).getDefaultCPUProcessor()
    values = np.array(rgb, dtype=np.float32, order="C", copy=True)
    if values.shape[-1] != 3 or not np.isfinite(values).all():
        raise ValueError("Expected finite RGB samples")
    processor.applyRGB(values.reshape(-1, 3))
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite display result")
    return values


def check(rgb, ev):
    patches = measure(rgb, ev)
    expected = np.array([p["expected"] for p in patches.values()])
    observed = np.array([p["rgb"] for p in patches.values()])
    reference = np.where(
        expected <= 0.0031308, 12.92 * expected, 1.055 * expected ** (1 / 2.4) - 0.055
    )
    control_error = float(
        np.max(np.abs(transform(expected, "Un-tone-mapped") - reference))
    )
    target = transform(expected)
    actual = transform(observed)
    for i, patch in enumerate(patches.values()):
        patch["display"] = actual[i].tolist()
        patch["display_error"] = float(np.max(np.abs(target[i] - actual[i])))
        patch["passed"] = patch["passed"] and patch["display_error"] <= 1 / 255
    return dict(
        config=CONFIG,
        source=SOURCE,
        display=DISPLAY,
        view=VIEW,
        ev=ev,
        control_error=control_error,
        patches=patches,
        passed=control_error <= 0.00005 and all(p["passed"] for p in patches.values()),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame", type=Path)
    parser.add_argument("--ev", type=int, required=True, choices=(-1, 0, 1))
    args = parser.parse_args()
    result = check(read_rgb(args.frame), args.ev)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
