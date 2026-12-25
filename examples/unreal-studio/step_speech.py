"""Drive Beacon's mechanical mouth with the toolkit's timed speech poses."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/blender"))
from visemes import SpeechTrack

# Width and height of the mouth display relative to neutral.
DISPLAY = {
    "R": (1.0, 1.0),
    "M": (1.05, 0.48),
    "F": (1.1, 0.9),
    "W": (0.52, 1.8),
    "O": (0.76, 3.0),
    "A": (1.15, 3.2),
    "E": (1.35, 1.95),
    "I": (1.48, 1.35),
    "S": (1.05, 1.15),
    "D": (0.98, 1.45),
    "U": (0.93, 1.8),
}


def track(cues, origin):
    if not cues or not any(name != "R" for _, name in cues):
        raise ValueError("Provide a spoken line")
    if any(name not in DISPLAY for _, name in cues):
        raise ValueError("Unknown mouth pose")
    if (
        type(origin) is not int
        or origin < 0
        or cues[0][0] < 0
        or cues[-1][0] * 30 + origin > 149
    ):
        raise ValueError("Fit the cues inside the five second shot")
    keys = list(cues)
    if keys[0][1] != "R":
        keys.insert(0, (keys[0][0] - 0.06, "R"))
    if keys[-1][1] != "R" and keys[-1][0] * 30 + origin < 149:
        keys.append((min((149 - origin) / 30, keys[-1][0] + 0.06), "R"))
    return SpeechTrack(keys, 30, origin=origin)


def scale(speech, frame):
    weights = speech.weights(frame)
    return tuple(
        sum(DISPLAY[name][i] * w for name, w in weights.items()) for i in range(2)
    ) + (1.0,)
