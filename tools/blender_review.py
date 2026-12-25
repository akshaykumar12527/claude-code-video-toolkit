"""Track a bounded creative session. Records decisions locally and never provisions a worker."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

from blender_session import digest, lock, read, write


def required(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Provide a nonempty objective, change or critique")
    return value.strip()


def count(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"Expected an integer of at least {minimum}")
    return value


def snapshot(folder, number, source):
    src = Path(source)
    if not src.is_file() or not src.stat().st_size:
        raise ValueError("Provide a nonempty baseline or review artifact")
    target = folder / f"take-{number:03d}{src.suffix}"
    # Commit a complete copy before advancing the journal. Recover a copy left
    # by an interruption between those writes only when its hash still agrees.
    if target.exists():
        if target.is_symlink() or digest(target) != digest(src):
            raise ValueError(f"Unrelated file in review folder: {target.name}")
    else:
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            staged = Path(tmp) / "artifact"
            shutil.copyfile(src, staged)
            target.hardlink_to(staged)
    return dict(file=target.name, sha256=digest(target))


def reason(state, now):
    if state.get("stop"):
        return state["stop"]
    if now >= state["deadline"]:
        return "deadline"
    if len(state["rounds"]) >= state["limit"]:
        return "iterations"
    if state["stale"] >= state["patience"]:
        return "plateau"
    if state["budget_cents"] and state["reserved_cents"] >= state["budget_cents"]:
        return "budget"
    return None


def update(folder, op, **args):
    """Serialize a single active review. Reservations include failed or interrupted takes."""
    if op == "init":
        folder.mkdir(parents=True, exist_ok=True)
    path = folder / "review.json"
    with lock(folder / ".review.lock"):
        now = time.time()
        if op == "init":
            if path.exists():
                raise ValueError("Use a new folder for a new agreement")
            state = dict(
                objective=required(args["objective"]),
                started=now,
                deadline=now + 60 * count(args["minutes"]),
                limit=count(args["iterations"]),
                patience=count(args["patience"]),
                budget_cents=count(args["budget_cents"], 0),
                reserved_cents=0,
                stale=0,
                rounds=[],
                baseline=snapshot(folder, 0, args["baseline"]),
            )
            state["best"] = state["baseline"]
        else:
            state = read(path)
        rounds = state["rounds"]
        pending = bool(rounds) and "decision" not in rounds[-1]
        if op == "begin":
            if pending:
                raise ValueError("Review the pending take first")
            stop = reason(state, now)
            if stop:
                raise ValueError(f"Stopped at {stop}")
            cost = count(args["reserve_cents"], 0)
            if cost + state["reserved_cents"] > state["budget_cents"]:
                raise ValueError("Proposed reservation exceeds the remaining budget")
            state["reserved_cents"] += cost
            rounds.append(
                dict(change=required(args["change"]), started=now, reserve_cents=cost)
            )
        elif op == "review":
            if not pending or count(args["take"]) != len(rounds):
                raise ValueError("Specify the pending take number")
            decision = args["decision"]
            if decision not in ("improve", "reject", "accept", "failed", "escalate"):
                raise ValueError("Unknown decision")
            record = rounds[-1]
            record.update(
                decision=decision, critique=required(args["critique"]), ended=now
            )
            if decision not in ("failed", "escalate") or args.get("artifact"):
                if not args.get("artifact"):
                    raise ValueError("Provide the inspected artifact")
                record["artifact"] = snapshot(folder, len(rounds), args["artifact"])
            if decision in ("improve", "accept"):
                state["best"] = record["artifact"]
                state["stale"] = 0
            else:
                state["stale"] += 1
            if decision in ("accept", "escalate"):
                state["stop"] = decision
        elif op not in ("status", "init"):
            raise ValueError("Unknown operation")
        if op == "begin":
            best = state["best"]
            if digest(folder / best["file"]) != best["sha256"]:
                raise ValueError("Restore the winning artifact before the next take")
        if op != "status":
            write(path, state)
        return dict(
            best=state["best"],
            iterations=len(rounds),
            objective=state["objective"],
            pending=len(rounds) if rounds and "decision" not in rounds[-1] else None,
            consecutive_misses=state["stale"],
            stop_before_next=reason(state, now),
            remaining_cents=state["budget_cents"] - state["reserved_cents"],
            remaining_seconds=max(0, int(state["deadline"] - now)),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="Private directory for this agreement and its takes"
    )
    sub = parser.add_subparsers(dest="op", required=True)
    init = sub.add_parser("init", help="Save a baseline and explicit limits")
    init.add_argument("--baseline", type=Path, required=True)
    init.add_argument("--objective", required=True)
    init.add_argument("--minutes", type=int, required=True)
    init.add_argument("--iterations", type=int, required=True)
    init.add_argument("--patience", type=int, default=3)
    init.add_argument(
        "--budget-cents",
        type=int,
        default=0,
        help="USD cents. Zero permits local takes only",
    )
    begin = sub.add_parser("begin", help="Reserve one comparison before rendering it")
    begin.add_argument("--change", required=True)
    begin.add_argument(
        "--reserve-cents",
        type=int,
        default=0,
        help="Worst case newly committed USD cents",
    )
    end = sub.add_parser(
        "review", help="Record a visual decision and preserve the winning artifact"
    )
    end.add_argument("take", type=int)
    end.add_argument(
        "decision", choices=["improve", "reject", "accept", "failed", "escalate"]
    )
    end.add_argument("--critique", required=True)
    end.add_argument("--artifact", type=Path)
    sub.add_parser("status", help="Check remaining limits and active take")
    try:
        print(json.dumps(update(**vars(parser.parse_args()))))
    except (OSError, ValueError, RuntimeError, KeyError, OverflowError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
