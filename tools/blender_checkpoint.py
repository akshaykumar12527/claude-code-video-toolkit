"""Single reservation delivery over a trusted SSH profile. No provider API access."""

from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys

from blender_intent_reader import LIMIT, _read, encode, persist


def _identity(data, phase, provider):
    record = json.loads(data.decode("ascii"))
    if (len(data) > LIMIT or phase not in ("intent", "receipt")
            or provider not in ("salad", "vast") or not isinstance(record, dict)
            or encode(record) != data or record.get("provider") != provider
            or record.get("format") != "marketplace-v1"):
        raise ValueError("Invalid marketplace record")
    if phase == "receipt":
        pattern = r"[1-9][0-9]{0,127}" if provider == "vast" else r"[a-zA-Z0-9-]{1,128}"
        if not re.fullmatch(pattern, record.pop("receipt", "")):
            raise ValueError("Invalid receipt")
    if (set(record) != {"format", "provider", "worker", "binding", "deadline_us", "held_micro_usd"}
            or not re.fullmatch("studio-[a-f0-9]{16}", record["worker"])
            or not re.fullmatch("[a-f0-9]{64}", record["binding"])
            or any(type(record[k]) is not int or not 0 < record[k] < 2**63
                   for k in ("deadline_us", "held_micro_usd"))):
        raise ValueError("Invalid reservation")
    return record


def _request(provider, scope, phase, payload):
    if not re.fullmatch("[a-f0-9]{32}", scope):
        raise ValueError("Invalid recovery scope")
    _identity(payload, phase, provider)
    return f"{provider} {scope} {phase}\n".encode("ascii") + payload


def receive(stream):
    """Run in a private, independently configured directory for exactly one reservation."""
    request = stream.read(LIMIT + 128)
    header, _, payload = request.partition(b"\n")
    provider, scope, phase = header.decode("ascii").split(" ")
    if (_request(provider, scope, phase, payload) != request
            or _read(Path("scope")) != f"{provider} {scope}\n".encode("ascii")):
        raise ValueError("Wrong recovery destination")

    def verify(path, stage, expected):
        committed = _read(path)
        if committed != expected:
            raise ValueError("Conflicting recovery record")
        identity = _identity(payload, stage, provider)
        if stage == "receipt" and _read(Path("intent.record")) != _request(
                provider, scope, "intent", encode(identity)):
            raise ValueError("Reservation changed")
        return sha256(request).hexdigest()

    # Bind the original scope on disk even if the operator later changes the scope file.
    if len(request) > LIMIT:
        raise ValueError("Checkpoint too large")
    return persist(phase, request, io.BytesIO(request), verify, ".record")


def delivery(alias, provider, scope, *, profile=None):
    """The operator binds the profile and a random non-secret scope to the approved account."""
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9.-]{0,127}", alias):
        raise ValueError("Expected a configured SSH alias")
    command = ["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
               "-oForwardAgent=no", "-oClearAllForwardings=yes", "-oConnectTimeout=5",
               "-oControlPath=none", alias, "toolkit-checkpoint"]

    if profile is not None:
        command[1:1] = ["-F", str(Path(profile).resolve(strict=True))]

    def send(phase, payload):
        request = _request(provider, scope, phase, payload)
        reply = subprocess.run(command, input=request, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, check=True, timeout=9)
        if reply.stdout != sha256(request).hexdigest().encode("ascii") + b"\n":
            raise ValueError("Recovery response mismatch")
        return sha256(payload).hexdigest()

    return send


if __name__ == "__main__":
    try:
        print(receive(sys.stdin.buffer))
    except (OSError, RecursionError, ValueError, TypeError):
        sys.exit("Recovery checkpoint refused")
