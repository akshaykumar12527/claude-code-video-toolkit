"""Relay a bounded request to an already supervised private Linux studio over SSH."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

from unreal_controller import DEFAULT, execute, name, validate, read

REMOTE = (
    "cd ~/agent-video-toolkit && exec .venv/bin/python tools/unreal_remote.py serve"
)
MAX_BYTES = 16 * 1024 * 1024


def dispatch(msg):
    if not isinstance(msg, dict) or not isinstance(msg.get("op"), str):
        raise ValueError("Expected operation")
    op = msg["op"]
    args = argparse.Namespace(op=op, project=DEFAULT)
    if op == "load":
        from unreal_controller import session, lock, request

        with lock(session(DEFAULT) / "experiment.lock"):
            return request(DEFAULT, "apply", scene=validate(msg["scene"]))
    if op in ("restore", "checkpoint"):
        args.label = name(msg["label"])
    elif op == "capture":
        args.camera = name(msg["camera"])
        args.mode = msg["mode"]
        if args.mode not in ("inspect", "draft"):
            raise ValueError("Unknown mode")
    elif op not in ("inspect", "save", "stop", "status"):
        raise ValueError("Unknown operation")
    result = execute(args)
    if op == "capture":
        path = Path(result.pop("png"))
        result["image"] = base64.b64encode(path.read_bytes()).decode("ascii")
    result.pop("editor", None)
    return result


def exchange(host, msg):
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,100}", host):
        raise ValueError("Use a trusted SSH config alias")
    start = time.monotonic()
    proc = subprocess.run(
        [
            "ssh",
            "-T",
            "-oBatchMode=yes",
            "-oStrictHostKeyChecking=yes",
            "-oClearAllForwardings=yes",
            "-oForwardAgent=no",
            "-oConnectTimeout=10",
            host,
            REMOTE,
        ],
        input=json.dumps(msg, allow_nan=False).encode(),
        capture_output=True,
        timeout=120,
    )
    if proc.returncode or len(proc.stdout) > MAX_BYTES:
        raise RuntimeError("SSH or remote request failed. Check host and supervisor")
    data = json.loads(proc.stdout)
    if msg["op"] == "capture":
        from PIL import Image

        raw = base64.b64decode(data.pop("image"), validate=True)
        if hashlib.sha256(raw).hexdigest() != data["sha256"]:
            raise RuntimeError("Image digest mismatch")
        with Image.open(io.BytesIO(raw)) as im:
            if (
                im.format != "PNG"
                or im.size != {"draft": (960, 540), "inspect": (640, 360)}[msg["mode"]]
            ):
                raise RuntimeError("Unexpected image")
            im.verify()
        out = DEFAULT.parent / "unreal-inbox" / (uuid.uuid4().hex + ".png")
        out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        out.write_bytes(raw)
        data["png"] = str(out)
    return dict(data, round_trip_s=time.monotonic() - start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "op",
        choices=[
            "serve",
            "status",
            "inspect",
            "capture",
            "load",
            "checkpoint",
            "restore",
            "save",
            "stop",
        ],
    )
    parser.add_argument("--host")
    parser.add_argument("--file", type=Path)
    parser.add_argument("--label")
    parser.add_argument("--camera", default="Camera")
    parser.add_argument("--mode", choices=["inspect", "draft"], default="inspect")
    a = parser.parse_args()
    if a.op == "serve":
        return dispatch(json.loads(sys.stdin.buffer.read(65537)))
    if not a.host:
        parser.error("Provide --host with a trusted SSH alias")
    msg = dict(op=a.op)
    if a.op == "load":
        if not a.file:
            parser.error("Provide --file with a stage JSON")
        msg["scene"] = validate(read(a.file))
    if a.op in ("restore", "checkpoint"):
        msg["label"] = name(a.label)
    if a.op == "capture":
        msg.update(camera=name(a.camera), mode=a.mode)
    return exchange(a.host, msg)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), allow_nan=False))
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
    ) as exc:
        print(
            json.dumps(
                {
                    "error": type(exc).__name__,
                    "hint": "Check SSH alias, private editor status and request shape",
                }
            )
        )
        sys.exit(1)
