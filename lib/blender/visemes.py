"""Frame sampling for authored speech poses. No Blender imports or audio service required."""

from bisect import bisect_right
from math import cos, floor, isfinite, pi


def _number(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("Expected a finite number")
    return value


class SpeechTrack:
    """Cues are (seconds, pose name) relative to the trimmed audio.

    origin is the frame position of audio time zero. It can be fractional.
    Anchor each requested closure to a real frame even if it falls between
    samples. Duplicate cues at different times can hold a pose.
    """

    def __init__(self, cues, fps, *, origin=1, seals=("M",)):
        self.fps = _number(fps)
        self.origin = _number(origin)
        if fps <= 0:
            raise ValueError("Expected positive fps")
        self.times = []
        self.names = []
        self.anchors = {}
        for seconds, name in cues:
            frame = self.origin + _number(seconds) * fps
            if not isfinite(frame) or (self.times and frame <= self.times[-1]):
                raise ValueError("Cues must be strictly increasing")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Expected a pose name")
            if name in seals:
                nearest = floor(frame + 0.5)
                if self.anchors.setdefault(nearest, name) != name:
                    raise ValueError("Conflicting seals on a single frame")
            self.times.append(frame)
            self.names.append(name)
        if not self.times:
            raise ValueError("Provide at least one cue")

    def weights(self, frame):
        """Blend the two neighbouring shapes. Hold the endpoint outside the cue range."""
        _number(frame)
        if frame in self.anchors:
            return {self.anchors[frame]: 1.0}
        i = bisect_right(self.times, frame)
        if not i or i == len(self.times):
            return {self.names[-1 if i else 0]: 1.0}
        left, right = self.names[i - 1 : i + 1]
        if left == right:
            return {left: 1.0}
        u = (frame - self.times[i - 1]) / (self.times[i] - self.times[i - 1])
        mix = (1 - cos(pi * u)) / 2
        return {left: 1 - mix, right: mix}

    def jaw(self, frame, amounts):
        """Smooth jaw travel separately so the lips can seal while the jaw settles."""

        def value(f):
            return sum(
                _number(amounts[name]) * w for name, w in self.weights(f).items()
            )

        return 0.25 * value(frame - 1) + 0.5 * value(frame) + 0.25 * value(frame + 1)

    def key_shapes(self, frame, shapes, *, rest="R"):
        """Bake one Blender frame. Map each pose to an iterable of KeyBlocks across meshes."""
        weights = self.weights(frame)
        for name in weights:
            if name != rest and name not in shapes:
                raise ValueError(f"No shape keys for pose {name}")
        for name, blocks in shapes.items():
            for block in blocks:
                block.value = weights.get(name, 0.0)
                block.keyframe_insert("value", frame=frame)
