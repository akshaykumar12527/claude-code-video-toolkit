# Supervised private pair

Use only with the verified [U2 reference](benchmarks/reference.md), the existing private engine cache and a current deployment, transfer and spend decision. This operator exercise is specific to the three saved Arcs, 300 selected HD frames and two approved RunPod Secure sites. The controller needs the toolkit Python environment and FFmpeg. Use a single checkout, an exclusive account window and a private local journal. Keep the laptop awake and supervise through teardown.

## Before renting

Choose a new private job directory outside version control. Keep the ledger under scratch/unreal-leases across jobs. Run from the repository root. Plan is offline. The remaining preflight commands read the provider account.

```sh
ROOT=projects/unreal-studio/u5
BASE=projects/unreal-studio/u2/reference
pair() { .venv/bin/python tools/unreal_pair.py "$ROOT" "$@"; }
studio() { .venv/bin/python tools/unreal_cloud.py "$@"; }
pair plan
studio reconcile
studio pods
studio quote --max-seconds 3600 --data-center EUR-IS-1 --data-center EUR-IS-2
```

Check the exact authorised private volume ID, both regions, 4090 availability, licensing and residual project limit. Set VOLUME locally. Each lease reserves an hour at USD 0.89 plus 160 GB temporary disk. Both must fit USD 4.50 after prior holds with USD 0.50 reserved separately for ancillary costs. Block on outstanding resources or unknown costs beyond the reserve. Each worker has its own stopAt, outer timeout, 900 s editor idle guard and terminate on exit. No SSH, public links, new storage or account keys on workers.

## Paid steps

Start preflights the frozen edit, refreshes the quotes and admits one sibling only. Two clean engine restores overlap. Status reads the local ledger. Use it from another terminal during work. Audit lists cloud inventory between operations. Compare the exact pair and receipt deadlines. Never edit the journal to unlock a worker.

```sh
pair start --base "$BASE" --volume "${VOLUME:?}" --allow-upload --authorize-spend
pair status
pair audit
pair resume cold
pair resume warm
pair resume serial
```

Inspect each delivery/movie.mp4, edit and report.json. Check the three cut windows and cue positions. The first run uses both freshly restored editors. The warm run reuses both. The serial comparison reuses one, leaving the other reserved for the recovery test. The paid total includes idle time. Never use per-run active cost as an invoice.

The following drill intentionally deletes the second worker after the wide setup is accepted and a different setup is pending. Check for the lost attempt, then repeat the command on the survivor. Confirm the original wide token and digest are unchanged. The separate cancellation test stops the remaining editor during a pending request.

```sh
pair resume recovery
pair status
pair resume recovery
pair resume cancel-test
```

## Always close

For operator cancellation request cancellation from a second terminal and stop after the controller releases its lock. An in-flight API call may finish first. On a crashed controller use status and audit. Only resume a trusted journal with the required live workers and sufficient time. A lease without local publication must expire before a retry. Attempts have a ten minute maximum and one retry. Preserve conflicting copies for inspection. Abort on identity mismatch, insufficient time, changed pixels outside tolerance or failed cleanup.

```sh
pair stop
pair audit
studio pods
studio reconcile
```

Always run stop on completion or abandonment. Check both exact IDs are absent. Repeat stop after uncertain deletion. A lost create response requires exact receipt recovery. Keep the full hold until resolved. If no pair directory exists, check the account and ledger before doing anything else. Archive and verify private results with [studio storage](../../studio-storage.md). Keep reports free of private paths and identifiers.
