"""Outbound-only Blender process for the pinned Linux marketplace image."""

import base64
import functools
import hashlib
import http.client
import json
import os
import shutil
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import certifi
from frame_upload import upload


def run(*, single_deadline=None):
    context = ssl.create_default_context(cafile=certifi.where())
    connect = functools.partial(http.client.HTTPSConnection, context=context)
    deadline = time.monotonic() + int(os.environ["CR_SECONDS"])

    if single_deadline is not None:
        deadline = min(deadline, single_deadline)

    def read(url):
        for attempt in range(3):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                with urllib.request.urlopen(url, context=context, timeout=min(remaining, 15)) as response:
                    return json.loads(response.read(4 * 1024**2))
            except urllib.error.HTTPError as error:
                if error.code not in (408, 429, 500, 502, 503, 504):
                    raise OSError("Task read rejected") from None
            except (OSError, http.client.HTTPException) as error:
                if isinstance(getattr(error, "reason", error), ssl.SSLCertVerificationError):
                    raise OSError("Task TLS verification failed") from None
            if attempt < 2:
                time.sleep(min(2**attempt, max(0, deadline - time.monotonic())))
        raise TimeoutError("Task read unavailable")

    def wait_for(predicate):
        while time.monotonic() < deadline:
            message = read(os.environ["CR_TASK"])
            if predicate(message):
                return message
            time.sleep(1)
        raise TimeoutError()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        spec = read(os.environ["CR_INPUTS"])
        for name, item in spec["files"].items():
            path = root / name
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Invalid asset path")
            path.parent.mkdir(parents=True, exist_ok=True)
            with (
                urllib.request.urlopen(item["url"], context=context, timeout=20) as response,
                path.open("xb") as target,
            ):
                shutil.copyfileobj(response, target)
            with path.open("rb") as stream:
                checksum = hashlib.sha256()
                for block in iter(lambda: stream.read(1024**2), b""):
                    checksum.update(block)
                if checksum.hexdigest() != item["sha"]:
                    raise ValueError("Asset digest mismatch")
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            in {
                "HOME",
                "PATH",
                "LD_LIBRARY_PATH",
                "CUDA_VISIBLE_DEVICES",
                "NVIDIA_VISIBLE_DEVICES",
                "NVIDIA_DRIVER_CAPABILITIES",
            }
        }
        env["LD_LIBRARY_PATH"] = env.get("LD_LIBRARY_PATH", "") + ":/usr/lib/wsl/lib"
        cmd = [
            "/opt/blender/blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            str(root / spec["blend"]),
            "--python-exit-code",
            "1",
            "-P",
            str(Path(__file__).with_name("session_worker.py").resolve()),
            "--",
            "cuda",
        ]
        with subprocess.Popen(
            cmd,
            cwd=root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process:

            def receive():
                for line in process.stdout:
                    if line.startswith(b"STUDIO "):
                        result = json.loads(line[7:])
                        if "error" in result:
                            raise ValueError("Blender rejected request")
                        return result
                raise RuntimeError("Blender exited")

            try:
                info = receive()
                if (
                    info["device"] != "CUDA configured: NVIDIA GeForce RTX 4090"
                    or info["build"] != spec["build"]
                    or info["blender"] != spec["version"]
                ):
                    raise ValueError("Unexpected device or build")
                previous = None
                while True:
                    task = wait_for(lambda m, sent=previous: m.get("request") and m["token"] != sent)
                    previous = task["token"]
                    process.stdin.write(json.dumps(task["request"]).encode() + b"\n")
                    process.stdin.flush()
                    result = receive()
                    data = base64.b64decode(result["image"], validate=True)
                    meta = {
                        "frame": task["request"]["frame"],
                        "sha": hashlib.sha256(data).hexdigest(),
                        "size": len(data),
                    }
                    upload(
                        task["reply"],
                        json.dumps(meta).encode().ljust(512),
                        deadline,
                        connect=connect,
                    )
                    grant = wait_for(lambda m, sent=previous: m.get("output") and m["token"] == sent)
                    upload(grant["output"], data, deadline, connect=connect)
                    if single_deadline is not None:
                        return
            finally:
                process.kill()
