"""Drive an already authorised private reference lease through RunPod exec, without SSH."""

import argparse
import os
import tempfile
import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_cloud as cloud


def worker(name):
    entries = cloud.read(cloud.HOME / "pod-receipts.json")
    active = [e for e in entries if e["status"] == "ready" and e["name"] == name]
    if (
        len(active) != 1
        or active[0]["take"] is not None
        or not active[0].get("reference")
    ):
        raise ValueError("Select exactly one ready blank reference lease")
    entry = active[0]
    if entry["expires"] - time.time() < 120 or cloud.check(entry) != "RUNNING":
        raise RuntimeError("Reference lease unavailable or nearly expired")
    shell(entry, "test -x reference-env/bin/python")
    return entry


def shell(entry, command):
    if time.time() >= entry["expires"] - 100:
        raise TimeoutError("Reserve time for termination")
    return cloud.remote(
        entry,
        cloud.USER
        + [
            "env",
            "XDG_RUNTIME_DIR=/home/ue4/runtime",
            "/bin/bash",
            "-c",
            "cd /home/ue4 && " + command,
        ],
    )


def launch(entry, phase):
    if phase not in ("prepare", "repeat"):
        raise ValueError("Choose prepare or repeat")
    if phase == "repeat":
        shell(entry, 'if test -e frozen || test -e pilot; then test "$(cat drills.exit)" = 0; fi')
        shell(entry, 'test "$(cat prepare.exit)" = 0')
    return shell(
        entry,
        f"""set -Ce
test ! -e {phase}.log
touch reference-active
nohup bash -c 'reference-env/bin/python -u /opt/toolkit/examples/unreal-studio/reference.py {phase}; echo $? > {phase}.exit' > {phase}.log 2>&1 </dev/null &
echo started""",
    )


def status(entry):
    return shell(
        entry,
        """if test -f reference-active; then touch reference-active; fi
for f in prepare drills repeat; do
    if test -f "$f.exit"; then echo "$f exit $(cat "$f.exit")"
    elif test -f "$f.log"; then echo "$f in progress"; fi
done
if test -s reference/trials.json; then echo results; fi""",
    )


def checked_read(entry, op):
    """Retry only idempotent reads after provider throttling."""
    for delay in (1, 2, 4, 8, None):
        if time.time() >= entry["expires"] - 120:
            raise TimeoutError("Reserve time for termination")
        try:
            return op()
        except cloud.provider.ProviderError as exc:
            if exc.status != 429 or delay is None:
                raise
            time.sleep(delay)


def destination(dest, name):
    """Resume only in our own private directory for this exact lease."""
    marker = dest / ".reference-lease"
    if not dest.exists():
        dest.mkdir(mode=0o700, parents=True)
        with marker.open("x") as stream:
            stream.write(name)
    if (
        dest.is_symlink()
        or marker.is_symlink()
        or not marker.is_file()
        or marker.read_text() != name
        or (os.name == "posix" and dest.stat().st_mode & 0o077)
    ):
        raise ValueError("Choose a private destination for this lease")
    for child in ("cold1", "store"):
        folder = dest / child
        if folder.is_symlink():
            raise ValueError("Unexpected linked directory")
        folder.mkdir(exist_ok=True)


def retrieve(entry, dest, *, preview=False):
    """Retrieve fixed outputs and verify each hash. Never extract a worker archive."""
    phase = "prepare" if preview else "repeat"
    shell(entry, f'test "$(cat {phase}.exit)" = 0 && touch reference-active')
    destination(dest, entry["name"])

    def fetch(relative, expected=None):
        target = dest / relative
        source = "/home/ue4/reference/" + relative
        if expected is None:
            expected = checked_read(
                entry, lambda: cloud.remote(entry, cloud.USER + ["sha256sum", source])
            ).split()[0]
        if not re.fullmatch("[0-9a-f]{64}", expected):
            raise ValueError("Expected SHA256")
        if target.is_symlink():
            raise ValueError("Unexpected linked output")
        if target.exists():
            if cloud.digest(target) != expected:
                raise ValueError("Local copy changed. Choose a new destination")
            return
        data = checked_read(entry, lambda: cloud.download(entry, source, expected))
        with tempfile.TemporaryDirectory(dir=dest) as work:
            part = Path(work) / "part"
            part.write_bytes(data)
            target.hardlink_to(part)

    for name in ("chart.json", "arcs.json", "take.json", "pilot.mp4"):
        fetch(name)
    take = cloud.read(dest / "take.json")["snapshot"]
    if not re.fullmatch("[0-9a-f]{64}", take):
        raise ValueError("Invalid snapshot ID")
    fetch("store/" + take, take)
    files = cloud.snapshot.inventory(dest / "store", take)
    if len(files) > 512:
        raise ValueError("Unexpected snapshot size")
    for sha in sorted(set(files.values()) - {take}):
        fetch("store/" + sha, sha)
    if preview:
        return "Review pilot.mp4 and chart.json before repeat."
    fetch("inputs.json")
    fetch("trials.json")
    for tag in ("cold1", "warm1", "full1", "cold2", "warm2"):
        fetch(tag + ".mp4")
    fetch("cold1/edit.json", cloud.read(dest / "trials.json")[0]["edit"])
    records = cloud.read(dest / "cold1/edit.json")["frames"]
    if len(records) != 300:
        raise ValueError("Incomplete reference")

    for index in range(300):
        if index % 10 == 0:
            shell(entry, "touch reference-active")
        fetch(f"cold1/{index:06}.png", records[index][2])
    return "Downloaded. Run verify_reference.py before stopping the lease."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lease")
    parser.add_argument(
        "phase", choices=["prepare", "preview", "repeat", "status", "retrieve"]
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.phase in ("preview", "retrieve") and not args.out:
        parser.error("Choose a private destination with --out")
    entry = worker(args.lease)
    if args.phase in ("preview", "retrieve"):
        result = retrieve(entry, args.out, preview=args.phase == "preview")
    elif args.phase == "status":
        result = status(entry)
    else:
        with cloud.lock(cloud.HOME / "pod.lock"):
            result = launch(entry, args.phase)
    print(json.dumps({"reference": result}))
