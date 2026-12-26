"""Offline U11 Rain Check payload check and price sensitivity. No cloud calls."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import tarfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from studio_storage import inventory

ENGINE_BYTES = 24_813_023_176
SECURE_HOURLY = .89 + 160 * .1 / (28 * 24)
ORDER = [0, 2, 3, 4, 1, 5]
LABELS = {f"HD{i}" for i in ORDER} | {"UHD1"}


def estimate(seconds, upload, download, hourly, ingress, egress):
    """USD using decimal GB. The active time is held constant across hosts."""
    if not all(math.isfinite(x) and x >= 0 for x in
               (seconds, upload, download, hourly, ingress, egress)) or not seconds or not hourly:
        raise ValueError("Invalid cost input")
    cached = seconds * hourly / 3600 + (upload * ingress + download * egress) / 1e9
    fill = ENGINE_BYTES * ingress / 1e9
    saving = seconds * SECURE_HOURLY / 3600 - cached
    return dict(cached_usd=cached, first_fill_usd=cached + fill,
                runs_to_beat_secure=math.floor(fill / saving) + 1 if saving > 0 else None)


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or linked private input")
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()


def inspect_native(path, mapping):
    if (set(mapping) != LABELS or
            not all(re.fullmatch(r"Content/Arc_[a-f0-9]{10}\.uasset", v)
                    for v in mapping.values()) or len(set(mapping.values())) != 7):
        raise ValueError("Need seven distinct camera sequences")
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        names = {m.name for m in members}
        if (len(members) != 122 or len(names) != 122
                or any(not m.isfile() or not re.fullmatch(
                    r"Stage\.uproject|Config/Default(Engine|Input)\.ini|Content/\w+\.(umap|uasset)",
                    m.name) for m in members)
                or not {"Content/StudioStage.umap", "Stage.uproject", "Config/DefaultEngine.ini",
                        "Config/DefaultInput.ini", *mapping.values()} <= names):
            raise ValueError("Unexpected project contents")
        if archive.extractfile("Stage.uproject").read() != Path(__file__).with_name(
                "Stage.uproject").read_bytes():
            raise ValueError("Stage plugin configuration changed")
        times = [archive.getmember(mapping[k]).mtime
                 for k in ("HD1", "HD0", "HD2", "HD3", "HD4", "HD5", "UHD1")]
        if sorted(set(times)) != times:
            raise ValueError("Camera creation order changed")
        return sum(m.size for m in members)


def measure(root, archive, *, show_digest=False):
    files = inventory(archive)["files"]

    def checked(path):
        actual = digest(path)
        if actual != files.get("projects/unreal-studio/u10/" + path.name):
            raise ValueError("File differs from the original studio archive")
        return actual

    checked(root / "project.json")
    checked(root / "sequences.json")
    meta = json.loads((root / "project.json").read_text())
    if meta["delivery_order"] != ORDER or meta["fps"] != 30:
        raise ValueError("Unexpected edit")
    for name in ("Rain-Check-native.tar.gz", "Rain-Check.mp4",
                 "Rain-Check-HD.mp4", "Rain-Check-4K.mp4"):
        if checked(root / name) != meta["outputs"][name]["sha256"]:
            raise ValueError("Private delivery digest mismatch")
    native = root / "Rain-Check-native.tar.gz"
    mapping = json.loads((root / "sequences.json").read_text())
    expanded = inspect_native(native, mapping)
    totals = {"hd": 0, "uhd": 0}
    identity = hashlib.sha256()
    for name in ("Rain-Check-native.tar.gz", "sequences.json", "alley.py",
                 "work.py", "lease.py", "finish.py", "shelter.wav"):
        identity.update(bytes.fromhex(checked(root / name)))
    for i, width in [(i, 1920) for i in ORDER] + [(1, 3840)]:
        path = root / f"{i}-0-{width}.mp4"
        identity.update(bytes.fromhex(checked(path)))
        stream, = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v", "-count_frames",
            "-show_entries", "stream=codec_name,width,height,avg_frame_rate,nb_read_frames",
            "-of", "json", str(path)], timeout=120))["streams"]
        if (stream["codec_name"], stream["width"], stream["height"],
                stream["avg_frame_rate"], stream["nb_read_frames"]) != (
                "h264", width, width * 9 // 16, "30/1", "150"):
            raise ValueError("Unexpected camera clip")
        totals["hd" if width == 1920 else "uhd"] += path.stat().st_size
    result = dict(native_bytes=native.stat().st_size, expanded_bytes=expanded, clip_bytes=totals)
    if show_digest:
        result["private_digest"] = identity.hexdigest()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--vast", nargs=3, type=float, metavar=("HOURLY", "DOWN", "UP"))
    parser.add_argument("--show-digest", action="store_true", help="Private use only")
    parser.add_argument("--seconds", type=float, default=2443.39)
    args = parser.parse_args()
    result = measure(args.project, args.archive, show_digest=args.show_digest)
    if args.vast:
        result["sensitivity"] = estimate(
            args.seconds, result["native_bytes"], sum(result["clip_bytes"].values()), *args.vast)
    print(json.dumps(result, indent=2, allow_nan=False))
