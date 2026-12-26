# Ten-worker offline rehearsal, 17 December 2026

The [live pair](PAIR.md) was the largest cloud run before the [four-worker trials](FOUR.md). This rehearsal exercised the same reservation, receipt ordering, channel, lease and publication code with ten concurrent controller threads. Provider calls, signed storage, worker responses and watchdogs were simulated. No cloud accounts, rentals or uploads are required. No results qualify for performance prediction.

## Evidence

* Ten owners delivered 30 distinct synthetic PNGs. Each published digest matched the source for that frame. No retries.
* A barrier required ten simultaneous render calls before injecting one loss. The remaining workers completed the 30-frame timeline with one retry. The controller surfaced the failed call, preserved the completed job and closed all ten simulated rentals. FFmpeg assembled the silent sequence. FFprobe verified its frame count.
* Withdrawing the fourth offer closed all three earlier rentals, prevented later starts and dispatched no frames. An insufficient aggregate budget prevented all creates.
* The live entry point rejected ten offers. The internal rehearsal rejected a real adapter class before submitting anything.
* A separate local replay used the 30 previous [Fireside reference frames](FINALISTS.md) at 1920 by 1080 after resolving animated exposure with Blender. Ten simulated owners published all 30 without retry. Each SHA256 matched its local reference. [Digest manifest](results/fleet-replay.json) records the picture and scene identities. The sparse reference set was never encoded as a continuous film.

Run the portable synthetic tests from the repository root with FFmpeg and FFprobe installed for the assembly case.

```sh
uv run python -m unittest discover -s tests/python -p test_blender_market.py -k test_ten_channels -v
uv run python -m unittest discover -s tests/python -p test_blender_budget.py -k headroom -v
```

## Funding check

The [headroom command](../OPERATIONS.md#reservation-headroom) used the original separate USD 5 ceilings. The current model reserves 600 seconds at a combined hourly maximum of USD 0.90 plus USD 0.60 for extras per worker. The full ten holds total USD 7.50. Actual costs may differ substantially.

| Provider | Committed USD | Uncommitted USD | Ceiling needed for ten USD | Shortfall USD |
|---|---:|---:|---:|---:|
| SaladCloud | 4.498795 | 0.501205 | 11.998795 | 6.998795 |
| Vast.ai | 2.25 | 2.75 | 9.75 | 4.75 |

The Vast request still had no matching rental, receipt or label charge on a further read at approximately 15:03 UTC. Preserve the hold and operator review gate. A higher ceiling alone cannot clear it.

Before any larger live test, reconcile the earlier trials, review the ancillary allowance against attributable receipts and verify cleanup if the host becomes unreachable. Start with a supervised intermediate size. The rehearsal cannot measure provider capacity, rate limits, launch delays, throughput, cost savings or the effectiveness of remote termination.

## Later account review on 17 December

At 18:32 UTC the complete Vast instance charge query matched all six previous receipts across the pilot, finalist and channel trials. The USD 0.138 snapshot covers those stages together. The operator's six-row console view has rounded amounts. The exact reconciliation used API amounts and receipt IDs, including the row outside the visible crop. The Salad chart showed 0.221 without a unit or per-group breakdown. Neither source supports final settlement.

CR-VAST-002 followed D28. Independent exact-label reads, an account-wide zero inventory and the six known charges preceded review. Four earlier-stage receipt files predated the failed submission and two receipts came from the journal. Under lock the operator check repeated complete empty inventories around the charge query, preserved the missing handle and USD 0.75 hold and checked absence again. No delete or retry. Total retained USD 2.25 before the new trial. Historical creation and late charges remain unknown.

For the next four-worker trial, limit each worker to 600 seconds. On Salad use USD 0.36 per hour plus USD 0.06 per worker. [Salad billing](https://docs.salad.com/container-engine/explanation/billing-pricing/billing) includes CPU and RAM for GPU groups. [Standard R2 pricing](https://developers.cloudflare.com/r2/pricing/) has free egress. Even 10,000 requests priced at USD 4.50 per million cost USD 0.045 at marginal rates. The allowance leaves USD 0.015 for short-lived storage and cleanup. This models normal one-second polling and limited retries, excluding account-level rounding and abuse. On Vast retain USD 0.90 per hour plus USD 0.45 per worker, allowing 20 GB combined transfer at the USD 0.02 per GB filter plus USD 0.05 for operations and cleanup. These allowances are planning assumptions, not enforced transfer caps. Pricing checked 17 December. No reduction to previous holds.
