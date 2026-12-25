"""Opt-in disposable Docker controller test. Use only a trusted local Docker context."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from test_blender_recovery_host import PROVIDERS, receive

ROOT = Path(__file__).resolve().parents[2]
PYTHON = "/opt/blender/5.3/python/bin/python3.13"
IMAGE = "toolkit-blender-studio:5.3.0-test"
SOURCE = """
import json, sys, time
from pathlib import Path
sys.path.insert(0, '/fixture/tests/python')
from test_blender_recovery_host import primary
with primary(Path('/tmp'), 35) as hashes:
    print(json.dumps(hashes), flush=True)
    time.sleep(90)
"""


def docker(*args):
    return subprocess.run(["docker", *args], check=True, stdout=subprocess.PIPE, timeout=15).stdout


def engine():
    identity = docker("info", "--format", "{{.ID}}").strip()
    if not identity or identity == b"<no value>":
        raise RuntimeError("Unknown Docker engine")
    return identity


def fenced(container, identity):
    # A failed Docker command must never count as absence.
    for _ in range(20):
        if not docker("ps", "-aq", "--no-trunc", "--filter", f"id={container}").strip():
            if engine() != identity:
                raise RuntimeError("Docker engine changed. Recovery blocked")
            return
        time.sleep(0.25)
    raise RuntimeError("Primary still exists. Recovery blocked")


def exercise():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "source"
        for relative in (
            "tests/python/test_blender_job.py", "tests/python/test_blender_recovery_host.py",
            "tools/blender_job.py", "tools/blender_state.py", "tools/blender_batch.py",
            "tools/blender_session.py", "tools/blender_provider.py", "tools/blender_render.py",
        ):
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
            target.chmod(0o444)
        for directory in (source, source / "tools", source / "tests", source / "tests/python"):
            directory.chmod(0o755)
        identity = engine()
        container = docker(
            "run", "-d", "--rm", "--pull=never", "--platform=linux/amd64", "--network=none",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
            "--tmpfs=/tmp:rw,noexec,nosuid,size=32m,mode=1777",
            "--mount", f"type=bind,src={source.resolve()},dst=/fixture,readonly",
            "--entrypoint", PYTHON, IMAGE, "-IB", "-c", SOURCE,
        ).decode().strip()
        if not re.fullmatch("[a-f0-9]{64}", container):
            raise RuntimeError("Missing disposable container ID")
        try:
            until = time.monotonic() + 15
            while not (output := docker("logs", container)):
                if time.monotonic() >= until:
                    raise RuntimeError("Primary did not publish digests")
                time.sleep(0.5)
            hashes = json.loads(output)
            for provider in PROVIDERS:
                filename = f"{provider}.sqlite"
                data = docker("exec", container, "/bin/cat", "/tmp/" + filename)
                (folder / filename).write_bytes(data)
        finally:
            # Only the full ID returned by this invocation is eligible.
            docker("kill", "--signal=KILL", container)
        fenced(container, identity)
        return dict(primary_removed=True, simulation=True, results=receive(folder, hashes))


if __name__ == "__main__":
    print(json.dumps(exercise(), indent=2))
