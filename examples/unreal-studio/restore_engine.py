"""Materialise only the pinned Linux editor layers on a disposable host.

Requires GNU tar, a non-root user and a fresh destination on executable disk.
Never launch the editor as part of unpacking.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from stage_image import PIN, report, transfer

# One-based blob numbers including the config at position 1.
# Image history identifies 17 through 24 as the eight editor COPY layers.
EDITOR_LAYERS = range(17, 25)
EDITOR = Path("Engine/Binaries/Linux/UnrealEditor")


def fetch_layer(source, local, descriptor):
    sha = descriptor["digest"].removeprefix("sha256:")
    blob = source / sha
    if blob.is_symlink() or not blob.is_file():
        raise ValueError("Missing or linked layer")
    with blob.open("rb") as stream:
        transfer(stream, local, descriptor["size"], sha)
    return local


def extract(work, local):
    # Only use a locally verified layer from the exact pinned manifest.
    subprocess.run(
        [
            "/usr/bin/tar",
            "--extract",
            "--gzip",
            "--no-same-owner",
            "--no-overwrite-dir",
            "--file",
            str(local),
            "--directory",
            str(work / "engine"),
            "--strip-components=3",
            "home/ue4/UnrealEngine",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    local.unlink()


def unpack(source, work, descriptor):
    extract(work, fetch_layer(source, work / "verified.tar.gz", descriptor))


def restore(source, dest, prefetch=False):
    if dest.exists() or dest.is_symlink():
        raise ValueError("Choose a fresh local engine path")
    index = source / "manifest.json"
    if index.is_symlink() or index.stat().st_size > 1024 * 1024:
        raise ValueError("Invalid cache manifest")
    raw = index.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Unexpected manifest digest")
    layers = json.loads(raw)["layers"]
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)
        root = work / "engine"
        root.mkdir()
        # Concurrent reads are safe. Overlay writes must keep the original order.
        with ThreadPoolExecutor(max_workers=3) as pool:
            reads = {}
            if prefetch:
                for n in EDITOR_LAYERS:
                    reads[n] = pool.submit(
                        fetch_layer, source, work / str(n), layers[n - 2]
                    )
            for number in EDITOR_LAYERS:
                layer = layers[number - 2]
                report(unpacking=number, compressed_bytes=layer["size"])
                if prefetch:
                    extract(work, reads[number].result())
                else:
                    unpack(source, work, layer)
                report(unpacked=number, elapsed_s=round(time.monotonic() - start, 2))
        version = json.loads((root / "Engine/Build/Build.version").read_bytes())
        if [version[k + "Version"] for k in ("Major", "Minor", "Patch")] != [5, 9, 0]:
            raise ValueError("Unexpected editor version")
        if not (root / EDITOR).is_file() or not os.access(root / EDITOR, os.X_OK):
            raise ValueError("Editor missing or not executable")
        root.rename(dest)
    return {
        "editor": str(dest / EDITOR),
        "build": version["Changelist"],
        "elapsed_s": time.monotonic() - start,
        "launched": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--prefetch",
        action="store_true",
        help="Overlap three reads with ordered extraction. Allow space for all compressed layers",
    )
    args = parser.parse_args()
    if sys.platform != "linux" or os.geteuid() == 0:
        report(error="Requires an unprivileged Linux user")
        return 1
    try:
        report(**restore(args.cache, args.out, args.prefetch))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        report(error=type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
