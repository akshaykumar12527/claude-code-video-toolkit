"""Private subprocess for synthetic marketplace rehearsals. Standard library only."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import tempfile

LIMIT = 1024


def encode(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def validate(data, phase):
    if phase not in ("intent", "receipt") or len(data) > LIMIT:
        raise ValueError("Invalid synthetic record")
    record = json.loads(data.decode("ascii"))
    fields = {"format", "worker", "provider", "binding", "deadline_us", "held_micro_usd"}
    if phase == "receipt":
        fields.add("receipt")
    if (not isinstance(record, dict) or set(record) != fields or encode(record) != data
            or record["format"] != "simulation-v1" or record["provider"] not in ("salad", "vast")
            or not re.fullmatch("studio-[a-f0-9]{16}", record["worker"])
            or not re.fullmatch("[a-f0-9]{64}", record["binding"])):
        raise ValueError("Invalid synthetic record")
    for field in ("deadline_us", "held_micro_usd"):
        if type(record[field]) is not int or not 0 <= record[field] < 2**63:
            raise ValueError("Invalid synthetic limits")
    if record["deadline_us"] == 0:
        raise ValueError("Missing deadline")
    if phase == "receipt" and record.pop("receipt") != "simulation-" + record["worker"]:
        raise ValueError("Invalid synthetic receipt")
    return record


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Synthetic record too large")
    return data


def _verify(path, phase, expected):
    data = _read(path)
    digest = sha256(data).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError("Record mismatch")
    identity = validate(data, phase)
    if phase == "receipt" and identity != validate(_read(Path("intent.json")), "intent"):
        raise ValueError("Receipt does not match intent")
    return sha256((identity["worker"] + digest).encode("ascii")).hexdigest()


def acknowledge():
    phase = "receipt" if Path("receipt.json").exists() else "intent"
    return _verify(Path(phase + ".json"), phase, None)


def durable(phase, expected, stream=None):
    """One trusted synthetic reservation per private directory on a POSIX host."""
    return persist(phase, expected, stream, _verify)


def persist(phase, expected, stream, verify, suffix=".json"):
    """Commit a single trusted writer's immutable pair, then verify the committed bytes."""
    if phase not in ("intent", "receipt") or Path.cwd().stat().st_mode & 0o077:
        raise ValueError("Expected a private rehearsal directory and known phase")
    destination = Path(phase + suffix)

    if stream is not None:
        if phase == "intent" and Path("receipt" + suffix).exists():
            raise ValueError("Already received a receipt")
        data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("Synthetic record too large")
        with tempfile.NamedTemporaryFile(dir=".") as staged:
            staged.write(data)
            staged.flush()
            os.fsync(staged.fileno())
            verify(Path(staged.name), phase, expected)
            try:
                os.link(staged.name, destination)
            except FileExistsError:
                pass  # Only an exact replay can pass the committed copy check.
    reply = verify(destination, phase, expected)
    directory = os.open(".", os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return reply


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(acknowledge())
    else:
        try:
            action, phase, expected = sys.argv[1:]
            if action not in ("store", "check"):
                raise ValueError("Unknown action")
            print(durable(phase, expected, sys.stdin.buffer if action == "store" else None))
        except (OSError, RecursionError, ValueError, TypeError):
            sys.exit("Synthetic handoff refused")
