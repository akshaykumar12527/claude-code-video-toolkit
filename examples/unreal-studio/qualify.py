"""Recovery drills on a disposable Linux reference worker. Never use an authoring project."""

from pathlib import Path
import subprocess
import sys
import time

import reference as ref


def wait_file(path, process, timeout):
    end = time.monotonic() + timeout
    while not path.is_file():
        if process.poll() is not None or time.monotonic() >= end:
            raise RuntimeError(f"No {path.name} before process exit or timeout")
        time.sleep(0.1)


def refused(operation):
    try:
        operation()
    except ValueError as exc:
        if "Incomplete level save" in str(exc):
            return
        raise
    raise RuntimeError("Accepted incomplete save")


def drills(out):
    """Only restore into new paths. Do not write to the source object store."""
    home = out.parent
    take = ref.studio.read(out / "take.json")["snapshot"]
    root = home / "failure-copy"
    ref.snapshot.restore(root, out / "store", take)
    with ref.editor(root):
        # Drop the requesting client with a real render outstanding. Observe the
        # matching reply over a fresh connection instead of resubmitting work.
        box = ref.studio.session(root)
        arc = ref.studio.read(out / "arcs.json")["wide"]
        with subprocess.Popen(
            [
                sys.executable,
                str(ref.ROOT / "tools/unreal_controller.py"),
                "--project",
                str(root),
                "render",
                arc,
                "--profile",
                "hd",
            ]
        ) as client:
            try:
                wait_file(box / "request.json", client, 15)
                token = ref.studio.read(box / "request.json")["id"]
            finally:
                client.terminate()
                client.wait(timeout=10)
        end = time.monotonic() + 180
        while not (box / "reply.json").is_file():
            if time.monotonic() >= end:
                raise TimeoutError("Lost request unresolved")
            time.sleep(0.25)
        reply = ref.studio.read(box / "reply.json")
        if (
            reply.get("id") != token
            or not reply["ok"]
            or reply["result"]["frames"] != 150
        ):
            raise RuntimeError("Unexpected reply")
        ref.command(root, "inspect")
        print("Recovered outstanding render after losing client", flush=True)

        # Fail JSON publication between map persistence and marker removal.
        (root / "stage-state.tmp").mkdir()
        try:
            ref.command(root, "save")
        except RuntimeError as exc:
            if "Editor rejected" not in str(exc):
                raise
        else:
            raise RuntimeError("Save failure was not injected")
    refused(lambda: ref.studio.prepare(root))
    refused(lambda: ref.snapshot.save(root, home / "rejected"))
    print("Interrupted save rejected by prepare and snapshot", flush=True)

    clean = home / "idle-copy"
    ref.snapshot.restore(clean, out / "store", take)
    with (
        (home / "idle.log").open("x") as log,
        subprocess.Popen(
            [
                sys.executable,
                str(ref.ROOT / "tools/unreal_controller.py"),
                "--project",
                str(clean),
                "start",
                "--idle-timeout",
                "60",
                "--max-seconds",
                "600",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        ) as proc,
    ):
        try:
            wait_file(clean / "session.json", proc, 360)
            ref.command(clean, "inspect")
            started = time.monotonic()
            code = proc.wait(timeout=110)
            elapsed = time.monotonic() - started
            if code or (clean / "session.json").exists() or not 59 <= elapsed <= 110:
                raise RuntimeError("Idle shutdown failed")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=30)
    print("Idle editor expired", elapsed, flush=True)
    # Cancel an in-flight job on a fresh restore. No outputs from this copy
    # are eligible for publication, even if some files reached disk.
    cancelled = home / "cancel-copy"
    ref.snapshot.restore(cancelled, out / "store", take)
    with ref.editor(cancelled):
        box = ref.studio.session(cancelled)
        with subprocess.Popen(
            [
                sys.executable,
                str(ref.ROOT / "tools/unreal_controller.py"),
                "--project",
                str(cancelled),
                "render",
                arc,
                "--profile",
                "hd",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as client:
            try:
                wait_file(box / "request.json", client, 15)
                time.sleep(1)
                if not (box / "request.json").exists():
                    raise RuntimeError("Missed cancellation window")
                ref.command(cancelled, "stop", wait=True)
                if client.wait(timeout=10) == 0:
                    raise RuntimeError("Cancelled request succeeded")
            finally:
                if client.poll() is None:
                    client.terminate()
                    client.wait(timeout=10)
    if (cancelled / "session.json").exists():
        raise RuntimeError("Cancelled editor still ready")
    print("Cancelled outstanding request and released session", flush=True)


if __name__ == "__main__":
    drills(Path.cwd() / "reference")
