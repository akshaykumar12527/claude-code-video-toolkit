"""Save a stopped example stage in a private local store or restore a fresh copy."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

from unreal_controller import DEFAULT, check_save, digest, lock, prepare, read, validate
from unreal_benchmark import manifest

REQUIRED = {"Content/StudioStage.umap", "stage-state.json"}
HASH = re.compile(r"[0-9a-f]{64}")


def included(key):
    return (
        key in REQUIRED
        or key == "Product.fbx"
        or bool(
            re.fullmatch(
                r"Content/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+\.(?:uasset|ubulk|uexp)|checkpoints/[A-Za-z0-9_-]+\.json",
                key,
            )
        )
    )


def check(path, expected):
    if path.is_symlink() or not path.is_file() or digest(path) != expected:
        raise ValueError("Missing or corrupt snapshot object")


def publish(folder, source, expected):
    target = folder / expected
    if target.exists():
        check(target, expected)
        return 0
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        part = Path(temp) / "part"
        if isinstance(source, bytes):
            part.write_bytes(source)
        else:
            shutil.copyfile(source, part)
        check(part, expected)
        try:
            target.hardlink_to(part)
        except FileExistsError:
            check(target, expected)
            return 0
        return target.stat().st_size


def sequences(files):
    return sorted(
        Path(k).stem for k in files if re.fullmatch(r"Content/Arc_[a-z0-9]+\.uasset", k)
    )


def mesh_fields(root):
    """Recognize only the studio setting. Never package machine configuration."""
    config = root / "Config/DefaultEngine.ini"
    if not config.exists():
        return False
    section, value = "", False
    for line in config.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip().lower()
        if line.startswith("["):
            section = line
        elif section == "[/script/engine.renderersettings]":
            key, _, raw = line.partition("=")
            if key.strip() == "r.generatemeshdistancefields":
                if raw.strip() not in ("true", "false", "0", "1"):
                    raise ValueError("Unsupported mesh distance field setting")
                value = raw.strip() in ("true", "1")
    return value


def save(root, store, expected_sequence=None):
    if not (root / ".studio").is_file() or (root / "session.lock").is_symlink():
        raise ValueError("Expected a managed studio")
    if store.resolve().is_relative_to(root.resolve()):
        raise ValueError("Keep the store outside the project")
    with lock(root / "session.lock"):
        if (root / "session.json").exists():
            raise ValueError("Stop the studio and verify editor exit first")
        return _publish_stage(root, store, expected_sequence)


def _publish_stage(root, store, expected_sequence):
    """Caller owns either the stopped stage or an idle editor's command locks."""
    check_save(root)
    inputs = manifest(root, {})["files"]
    files = {k: v["sha256"] for k, v in inputs.items() if included(k)}
    if not REQUIRED <= files.keys():
        raise ValueError("Save the map and scene before backup")
    if expected_sequence is not None and expected_sequence not in sequences(files):
        raise ValueError("Expected Arc sequence missing. Check the source project")
    validate(read(root / "stage-state.json"))
    for key in inputs:
        if (
            key.startswith(("Content/", "checkpoints/"))
            and not key.startswith("Content/Python/")
            and key not in files
        ):
            raise ValueError("Unsupported stage content")
    store.mkdir(mode=0o700, parents=True, exist_ok=True)
    added = sum(publish(store, root / k, h) for k, h in files.items())
    record = {"format": 1, "files": files}
    if mesh_fields(root):
        record.update(format=2, distance_fields=True)
    data = json.dumps(record, sort_keys=True).encode()
    snapshot = hashlib.sha256(data).hexdigest()
    publish(store, data, snapshot)
    return dict(
        snapshot=snapshot,
        files=len(files),
        sequences=sequences(files),
        new_asset_bytes=added,
    )


def snapshot_record(store, snapshot):
    if not HASH.fullmatch(snapshot):
        raise ValueError("Use a SHA256 snapshot ID")
    index = store / snapshot
    check(index, snapshot)
    data = read(index)
    files = data.get("files") if isinstance(data, dict) else None
    if (
        not isinstance(files, dict)
        or type(data.get("format")) is not int
        or data["format"] not in (1, 2)
        or (data["format"] == 2 and data.get("distance_fields") is not True)
        or not REQUIRED <= files.keys()
    ):
        raise ValueError("Invalid snapshot manifest")
    for key, sha in files.items():
        if not included(key) or not isinstance(sha, str) or not HASH.fullmatch(sha):
            raise ValueError("Invalid snapshot entry")
    return data


def inventory(store, snapshot):
    return snapshot_record(store, snapshot)["files"]


def replicate(store, snapshot, destination):
    """Single writer to an existing private directory. Publish the index last."""
    if (
        not destination.is_dir()
        or destination.is_symlink()
        or destination.samefile(store)
    ):
        raise ValueError("Choose a separate existing private replica directory")
    files = inventory(store, snapshot)
    copied = 0
    added = 0
    objects = sorted(set(files.values())) + [snapshot]
    for sha in objects:
        src, target = store / sha, destination / sha
        check(src, sha)
        if target.exists() or target.is_symlink():
            check(target, sha)
            continue
        with src.open("rb") as source, target.open("xb") as out:
            shutil.copyfileobj(source, out)
        check(target, sha)
        copied += 1
        added += src.stat().st_size
    return dict(
        snapshot=snapshot,
        sequences=sequences(files),
        objects=len(objects),
        copied=copied,
        new_bytes=added,
    )


def restore(root, store, snapshot):
    if root.exists() or root.is_symlink():
        raise ValueError("Use a new destination")
    record = snapshot_record(store, snapshot)
    files = record["files"]
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        stage = Path(temp) / "stage"
        prepare(stage)
        if record["format"] == 2:
            with (stage / "Config/DefaultEngine.ini").open("x") as config:
                config.write("[/Script/Engine.RendererSettings]\nr.GenerateMeshDistanceFields=True\n")
        for key, sha in files.items():
            src = store / sha
            if src.is_symlink() or not src.is_file():
                raise ValueError("Missing snapshot asset")
            target = stage / key
            target.parent.mkdir(parents=True, exist_ok=True)
            with src.open("rb") as source, target.open("xb") as out:
                shutil.copyfileobj(source, out)
            check(target, sha)
        validate(read(stage / "stage-state.json"))
        stage.rename(root)
    return dict(
        snapshot=snapshot,
        files=len(files),
        sequences=sequences(files),
        project=str(root),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    ops = parser.add_subparsers(dest="op", required=True)
    backup = ops.add_parser("save")
    backup.add_argument("--project", type=Path, default=DEFAULT)
    backup.add_argument(
        "--expect-sequence", help="Require the accepted Arc asset before saving"
    )
    copy = ops.add_parser(
        "replicate",
        help="Verify and copy one snapshot into an existing private directory",
    )
    copy.add_argument("snapshot")
    copy.add_argument("--to", type=Path, required=True)
    load = ops.add_parser("restore")
    load.add_argument("snapshot")
    load.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    start = time.monotonic()
    try:
        if args.op == "save":
            result = save(args.project, args.store, args.expect_sequence)
        elif args.op == "replicate":
            result = replicate(args.store, args.snapshot, args.to)
        else:
            result = restore(args.project, args.store, args.snapshot)
    except (ValueError, RuntimeError, TypeError, KeyError, OSError) as exc:
        print(
            json.dumps(
                dict(
                    error=type(exc).__name__,
                    hint=str(exc)
                    if type(exc) is ValueError
                    else "Check studio lock, store and destination",
                )
            )
        )
        return 1
    print(json.dumps(dict(result, elapsed_s=time.monotonic() - start)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
