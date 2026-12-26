# Rehearse recovery offline

Use the repository Python environment and a new private directory per rehearsal. The controller reads the U1 recipe and checks its project manifest on creation. It needs no editor, cloud configuration or network. Run from the repository root.

```sh
work=$(mktemp -d)
.venv/bin/python tools/unreal_controller.py --project examples/unreal-studio simulate run "$work/demo" --budget-micro-usd 300 --hold-micro-usd 100 --once
.venv/bin/python tools/unreal_controller.py simulate status "$work/demo"
.venv/bin/python tools/unreal_controller.py simulate resume "$work/demo"
```

The first batch claims wide and next simultaneously on two logical slots and processes their results sequentially. Check that the first two hashes survive resume, that only detail needed work and that three attempts settled. The final JSON should show completed, zero reserved and 300 simulated micro-USD billed. These units are hypothetical. One micro-USD is one millionth of a dollar. This exercise cannot rent, upload, approve a trial or change the project budget.

To test refusal, use another directory with 299 units and the same holds. Inspect the remaining setup and budget_refused. To cancel a partial run, replace resume with cancel. Cancellation is permanent for that journal. A repeated resume preserves accepted results. A controller restart cannot take over an active lease. If status shows an abandoned attempt, wait until its 60 second expiry and resume again. Keep the directory private. Never open an untrusted journal.

## What survives interruption

One local SQLite database owns the frozen render ID, setup ranges, limits, tokens, generations, outcomes and receipts. Each attempt reserves one fixed hold up front. A successful simulated stop plus a final receipt releases it. Failed work counts. Resume retries simulated cleanup first. Inspect cleanup, active and reserved_micro_usd even after cancellation. The projection includes a hold per pending setup with no allowance for future retries. This is a fixed cost failure drill, separate from the U1 timing estimate.

A controller writes a private partial file and renames it to the attempt's unique destination under a SQLite write transaction. Only the controller may write there. Each status or mutation reconciles the filesystem. If the controller died after rename, matching output counts before lease expiry is processed. Missing or corrupt results consume another attempt, with at most two retries. The controller quarantines damaged files and excludes stale generations. Preserve the journal and files together.

The synthetic payload records the render ID, setup and ordered native frame numbers. Its exact bytes are checked. This verifies recovery after process exit. Power loss, provider shutdown, real GPU overlap, pixel decoding, timing and image quality still need separate evidence.

## Regression commands

```sh
.venv/bin/python -m unittest discover -s tests/python -p 'test_unreal*.py'
PYTHONPATH=tests/python .venv/bin/python -m unittest test_blender_state test_blender_budget test_blender_queue
```

The Blender queue tests need a loopback listener. The Unreal recovery suite includes a child that exits with code 73 after publication and before SQLite acknowledgement. Another process reopens the journal after expiry. Tests check the original file timestamp, setup hash and total attempts.
