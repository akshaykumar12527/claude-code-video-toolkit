"""Entry point for a restricted SSH key. The server fixes the provider argument."""

import os
from pathlib import Path
import signal
import stat
import sys


def main():
    if (len(sys.argv) != 2 or sys.argv[1] not in ("salad", "vast")
            or os.environ.get("SSH_ORIGINAL_COMMAND") != "toolkit-checkpoint"):
        raise ValueError("Unexpected checkpoint command")
    os.environ.clear()
    os.umask(0o077)
    signal.alarm(10)
    root = Path(__file__).resolve().parent
    slot = root / sys.argv[1]
    for folder in (root, slot):
        info = folder.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o700):
            raise ValueError("Expected a private receiver")
    os.chdir(slot)
    sys.path.insert(0, str(root))
    from blender_checkpoint import receive
    from blender_intent_reader import _read

    if not _read(Path("scope")).startswith(sys.argv[1].encode("ascii") + b" "):
        raise ValueError("Scope does not match provider")
    print(receive(sys.stdin.buffer))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RecursionError, ValueError, TypeError):
        sys.exit("Recovery checkpoint refused")
