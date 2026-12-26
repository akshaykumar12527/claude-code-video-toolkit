"""One independent local cleanup process per supervised marketplace reservation."""

import select
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from blender_budget import Budget
from blender_market import connect, reconcile
from blender_state import Journal


def watch(db, name, pipe, ready, *, connector=connect, sleep=time.sleep):
    def worker():
        return db.db.execute("SELECT * FROM workers WHERE id=?", (name,)).fetchone()

    row = worker()
    budget = Budget(db)
    with connector(row["provider"]) as api:
        # A monotonic cutoff survives a backward wall clock adjustment.
        cutoff = time.monotonic() + max(0, row["deadline"] - db.clock())
        ready()
        while True:
            row = worker()
            if row["state"] == "CLOSED":
                return
            if time.monotonic() >= cutoff:
                break
            # Allow the owner to enter its finally block on normal completion.
            if (
                row["state"] != "CLEANUP_REQUIRED"
                and budget.due(row, db.clock())
                and (select.select([pipe], [], [], 2)[0] or worker()["state"] != "CLEANUP_REQUIRED")
            ):
                break
            if select.select([pipe], [], [], 1)[0]:
                break  # Controller exited or explicitly closed the pipe.
        # No create is permitted before the atomic marker. Do not take over
        # an unsubmitted hold when startup fails and the owner closes its pipe.
        if not db.db.execute("SELECT 1 FROM market_submissions WHERE worker=?", (name,)).fetchone():
            return
        for attempt in range(3):
            try:
                reconcile(api, budget, name, sleep=sleep)
                return
            except Exception:
                if attempt == 2:
                    raise
                sleep(3)


@contextmanager
def guard(db, name):
    path = db.db.execute("PRAGMA database_list").fetchone()[2]
    if not path:
        raise ValueError("A durable worker journal is required")
    with subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), path, name],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=True,
    ) as child:
        try:
            if not select.select([child.stdout], [], [], 15)[0] or child.stdout.readline() != b"ready\n":
                raise RuntimeError("Cleanup watchdog unavailable")
            yield child
        finally:
            child.stdin.close()
            if child.wait():
                raise RuntimeError("Check the worker journal for unresolved cleanup")


if __name__ == "__main__":
    try:
        journal = Journal(sys.argv[1])
        try:
            watch(journal, sys.argv[2], sys.stdin, lambda: print("ready", flush=True))
        finally:
            journal.close()
    except Exception:  # noqa: BLE001 - never emit private provider responses
        sys.exit("Marketplace watchdog failed. Check the worker journal.")
