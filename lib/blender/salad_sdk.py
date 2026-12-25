"""Consume a private pipe from the Salad HTTP SDK v0.7.0. Never forward raw logs."""

import re


_STAGES = {
    b"INFO starting SaladCloud Job Queue worker...": "started",
    b"ERROR failed to fetch workload instance status": "status_failed",
    b"ERROR failed to fetch workload instance token": "token_failed",
    b"ERROR failed to open job stream": "stream_failed",
    b"ERROR failed to receive job": "receive_failed",
    b"INFO readiness changed ready=true": "ready",
    b"INFO readiness changed ready=false": "unready",
    b"INFO received job": "received",
    b"WARN failed to execute job": "execution_failed",
    b"ERROR failed to complete job": "completion_failed",
    b"INFO job completed": "completed",
    b"INFO stopped SaladCloud Job Queue worker": "stopped",
}
_PREFIX = re.compile(rb"[0-9]{4}/[0-9]{2}/[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} ")


def stages(stream):
    """Yield each known stage once. Drain long records without parsing continuations."""
    seen = set()
    while chunk := stream.readline(4096):
        prefix = _PREFIX.match(chunk)
        if prefix:
            message = chunk[prefix.end():].rstrip(b"\r\n")
            for pattern, stage in _STAGES.items():
                if message == pattern or message.startswith(pattern + b" "):
                    if stage not in seen:
                        seen.add(stage)
                        yield stage
                    break
        while not chunk.endswith(b"\n"):
            chunk = stream.readline(4096)
            if not chunk:
                return


if __name__ == "__main__":
    import sys

    for stage in stages(sys.stdin.buffer):
        print("salad_sdk", stage, flush=True)
