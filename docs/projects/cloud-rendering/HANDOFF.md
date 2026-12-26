# Start here

The supervised core closed on 18 December 2026 under D75. Read AGENTS.md, CLAUDE.md, [status](STATUS.md), [final report](FINAL.md) and [release evidence](RELEASE.md). The closeout merged as pull request 447. No remaining required core tasks.

Use the [local quickstart](QUICKSTART.md) and [operations guide](OPERATIONS.md). To repeat the closeout checks from the repository root with local GPU and loopback access, use a clean Blender configuration.

```sh
export BLENDER_USER_CONFIG="$(mktemp -d)"
PYTHONPATH=tests/python .venv/bin/python -m unittest test_blender_release test_blender_budget test_blender_queue test_blender_market test_blender_preflight test_blender_state test_blender_storage test_blender_submit test_blender_durable_recovery test_blender_recovery_host test_blender_audit test_blender_operator
.venv/bin/python -m unittest discover -s tests/python -p 'test_modal*.py'
```

The original machine retains the film at scratch/cr43-film/Fireside.mp4 and private journals under scratch/cr33/{salad,vast}/state.db. Protect all receipts. Never replay scratch launchers. Leave trial slots disabled. No active rentals found at closeout. No fresh starts, transfers, private uploads, hold releases or credential copies authorised.

## Release work remaining

Only reopen [deferred work](BACKLOG.md) on new evidence or scope. Compare any final statements offline under CR-COST-007. Preserve USD 8.630068 on Salad and USD 6.142720 on Vast against separate USD 10 limits. Retain the [earlier stage holds](FINAL.md#operational-closeout). Keep new Vast starts on hold pending CR-TEST-010. Vast directed us to pages already checked. Reopen CR-VAST-002 if an exact receipt, resource or charge appears. Salad acknowledged the queue inquiry. Check Previous Conversations before following up under CR-SAL-003. Do not resend either message. CR-TEST-010 requires separate unattended qualification. CR-DISC-004 remains optional.
