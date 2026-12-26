"""Exercise the Pod transport against a local amd64 Docker image on loopback. No Runpod account needed."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from blender_session import Local, Worker, assets, checkpoint, scene_revision, validate
import blender_pod


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=30).strip()


class LocalContainer(blender_pod.Pod):
    """Same SSH transport and worker. Only the device flag differs."""

    def command(self, scene):
        cmd = super().command(scene)
        if not cmd[-1].endswith(" optix"):
            raise RuntimeError("Unexpected device flag")
        cmd[-1] = cmd[-1].removesuffix(" optix") + " cpu"
        return cmd


def run_container(scene, image, folder, files, job):
    folder.mkdir()
    started = time.monotonic()
    key = folder / "identity"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
    public = key.with_suffix(".pub").read_text().strip()
    container = docker(
        "run",
        "--rm",
        "--pull=never",
        "-d",
        "--platform",
        "linux/amd64",
        "-p",
        "127.0.0.1::22",
        "-e",
        "PUBLIC_KEY=" + public,
        image,
    )
    try:
        port = docker("port", container, "22/tcp").split(":")[-1]
        provision = time.monotonic() - started
        deadline = time.monotonic() + 180
        remote = LocalContainer("mock", folder, files, deadline, 0)

        def local_key(method, path, body):
            if (method, path) != ("POST", "mock/exec"):
                raise RuntimeError("Unexpected API call")
            return dict(exitCode=0, stdout=docker("exec", container, *body["command"]))

        for _ in range(20):
            if docker("exec", container, "cat", "/proc/1/comm") == "sshd":
                break
            time.sleep(0.25)
        with patch.object(blender_pod, "api", local_key):
            remote.connect({"host": "127.0.0.1", "port": port})
        remote.ssh[1:1] = ["-i", str(key), "-o", "IdentitiesOnly=yes"]
        worker = Worker(remote, scene, folder, deadline)
        worker.manifest = files
        try:
            info = worker.start()
            cold = remote.sync_s
            ready = time.monotonic() - started
            result = worker.render(job)
            warm = worker.render(job)
            worker.start()
            return dict(
                blender=info["blender"],
                build=info["build"],
                device=info["device"],
                launch_s=provision,
                ready_s=ready,
                sync_s=cold,
                cached_sync_s=remote.sync_s,
                startup_s=info["startup_s"],
                first_s=result["latency_s"],
                warm_s=warm["latency_s"],
                path=result["path"],
            )
        except Exception:
            print(
                (folder / "worker.log").read_text()[-1200:]
                if (folder / "worker.log").exists()
                else "Check SSH setup",
                file=sys.stderr,
            )
            raise
        finally:
            worker.close()
    finally:
        docker("stop", "-t", "2", container)


def check(scene, image, folder, frame, edits):
    validate(edits)
    local = Worker(Local(), scene, folder, time.monotonic() + 180)
    try:
        dependencies = local.start()["dependencies"]
        files = assets(scene, dependencies, True)
    finally:
        local.close()
    revision = scene_revision(files)
    job = dict(frame=frame, seed=24, mode="inspect", edits=checkpoint(folder, revision, "pose", edits))
    first = run_container(scene, image, folder / "first", files, job)
    current = assets(scene, dependencies, True)
    revision = scene_revision(current)
    job["edits"] = checkpoint(folder, revision, "pose")
    restored = run_container(scene, image, folder / "second", current, job)
    with Image.open(first.pop("path")) as a, Image.open(restored.pop("path")) as b:
        if a.size != b.size or ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox():
            raise RuntimeError("Restored frame differs")
    print(json.dumps(dict(first=first, restored=restored, identical_rgb=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Checked scene.blend (defaults use the kitchen)")
    parser.add_argument("--image", default="toolkit-blender-studio:5.3.0-test")
    parser.add_argument("--frame", type=int, default=495)
    parser.add_argument("--edits", type=json.loads, default={"mara_neck.turn": -18})
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.scene.resolve(), args.image, Path(tmp), args.frame, args.edits)
