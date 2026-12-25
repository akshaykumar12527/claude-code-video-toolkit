# Two private workers on one ten-second edit

18 December 2026 UTC, U5 on 11f8a6d plus the pair helpers. [Reproduction and cleanup](../../projects/unreal-rendering/PAIR.md), [machine results](../../projects/unreal-rendering/benchmarks/results/runpod-u5.json), [U2](runpod-reference.md) and [U4](second-host.md). The original camera edit and rendering inputs are unchanged.

**Use one warm host for cost.** With an existing reference cache, two warm workers saved 64.40 seconds on this 300-frame edit. The estimated premium was USD 0.0197. Functional qualification passed. The combined cost and speed objective remains unproven.

## Separate parallelism from transfer

| Configuration | Seconds | Estimated USD | USD per selected frame |
| --- | ---: | ---: | ---: |
| A, U2 first cold edit plus full return, model | 1090.59 | 0.27683 | 0.000923 |
| B, U4 first cold edit plus full return, model | 1644.62 | 0.41746 | 0.001392 |
| A, U2 warm with full return, model | 622.08 | 0.15791 | 0.000526 |
| B, U4 warm with full return, model | 1047.59 | 0.26592 | 0.000886 |
| C, U5 pair including staging and cached return | 683.48 | 0.34530 | 0.001151 |
| U5 one warm editor with cached return | 206.47 | 0.05241 | 0.000175 |
| U5 two warm editors with cached return | 142.07 | 0.07213 | 0.000240 |
| U5 interruption and resume | 205.05 | 0.07243 | 0.000241 |

A and B are different RunPod Secure sites. No additional provider qualified. Historical single-edit models sum measured readiness when cold, first on-worker delivery and approximate native return (550 or 955 seconds). Return overlapped subsequent tests. These models omit separate local revalidation and teardown. No warm archive transfer was measured independently. The [protocol](../../projects/unreal-rendering/benchmarks/README.md) calls for separate comparisons because host, disk caches, transfer strategy and validation placement all affect time. No causal savings claim against those historical totals.

U5 uses wall time through local validation. Cold starts at job creation after offline baseline verification and quotes. Two 4090s became ready in 523.05 and 422.56 seconds, staging in parallel. Each loaded the verified take directly, skipping pilot regeneration on these two previously qualified sites. The first paired edit took another 154.15 seconds from dispatch through verification. Local assembly and checks after the final setup receipt took about 38 seconds. Warm and serial tests reuse these editors, including OS and shader caches. Serial used EUR-IS-1. Compare the same transfer method. Warm speedup was 1.45 times at 37.6 percent higher active cost. This includes parallel return and validation. Queue work alone differed by host. One warm pair and one warm serial sample give direction only. Local Blender regression tests also ran during the trial.

At equal hourly prices, two continuously billed workers must more than halve delivery time to save money. Here that means less than 103.24 seconds warm. A slower second site, uneven setups, shared bandwidth and local assembly reduce the benefit. Independent shutdown can change the threshold. Prioritise long, balanced, independent setups and measure with real assets before committing to a deadline. At this observed premium, saving a minute cost about USD 0.0184. A 172,800-frame film needs its own shot mix and 24 fps measurements.

## What moved

The original 20-file take went into both private worker bundles. The worker renders all 316 source frames with identical bounds and validates their PNGs. For the 300 selected frames the controller compares 24 by 24 RGBA tile checksums against U2 cold 1. Only differing tiles return as compressed raw pixels. Reconstruct locally, require full SHA256 of decoded RGBA from the worker on every frame, then verify the PNG edit. A tile checksum collision fails the full check if pixels differ. The reference cache is essential. For new content or large changes use the full private reference path. No lossy preview supplies final pixels.

Cold return was 23,392,406 bytes of manifests and patches versus 534,149,120 bytes in the U4 native archive, about 95.6 percent smaller before transport encoding. This excludes request masks, headers, polling and base64. Different archive sizes alone cannot establish a saving on new shots. Private exec kept ports closed and required no remote grants. U5 generated the final preview once locally, skipping per-setup previews.

## Evidence and failure boundaries

Wide and final setup request windows overlapped for 28.29 seconds cold and 17.14 seconds warm. Clocks sampled via private exec were within roughly 1.2 seconds of the controller. These windows measure dispatch through editor response. GPU memory samples confirm use on both hosts but do not measure simultaneous kernel time. The machine record reports times relative to each run start, including controller receipt times.

After accepting wide, the operator drill detected the pending final setup request and terminated EUR-IS-2. A new controller process resumed on EUR-IS-1. Wide had exactly one attempt with an unchanged receipt and all 142 selected frame hashes intact. Only the lost setup retried, then the short insert completed. A separate cancellation stopped an outstanding editor request before teardown. Partial results from abandoned attempts were never published.

All four edits passed native comparison, exact mapping, 300 frames, decoded cuts at 92, 100 and 150 and three cue offsets of 0.00125 frames. Worst per-frame mean absolute RGB error was 0.000168 against 0.001 allowed, maximum channel error 120 against 128. Cold and recovery contact sheets showed the intended reflections, insert, return and final view with no visible flash. Linear exposure evidence comes from U2 and U4. This run exercised the frozen HD PNG path.

Both worker IDs returned HTTP 404 and the studio list was empty. No new persistent remote storage. The existing private engine cache remains. The private archive verified 3,107 files. Initial live ZIP hashes differed because snapshot entries carried build timestamps. Snapshot object and visual input hashes matched. Subsequent packaging normalises timestamps and checks both packages before boot. Two offline builds of the real fixture matched. The additional startup cancellation and 1200-second provisioning bound were tested offline.

## Accounting

The [RunPod disk rate](https://docs.runpod.io/pods/pricing) and live USD 0.89 GPU quote give USD 0.91381 per worker hour using a conservative 28-day month. Per-run figures price the workers needed for each configuration through verification. The serial comparison excludes the spare worker held for the upcoming failure test. The complete lease estimate includes that idle worker, operator time, the failed request, cancellation and deletion. It was USD 0.606375 over 1266.95 seconds or USD 0.002021 per unique selected frame across this entire trial. A ceiling of USD 1.82762 protected the pair. It was a reservation, not a forecast. Shared cache storage and request charges remain unallocated.

U2 posted USD 0.305750 against USD 0.306845 estimated, U4 USD 0.516493 against USD 0.519341. Model errors against posted amounts were about 0.36 and 0.55 percent. The first U4 billing query returned a partial time range, so keep reservations until coverage is confirmed. U5 billing and estimate error were pending at teardown. The [U7 reconciliation](vast-cache.md#other-providers-and-receipts) subsequently found USD 0.604575 posted.

## Review follow-up

Offline regression coverage now checks that a successful sibling is accepted even when the other transfer fails. The controller also requests cancellation on a failed boot, defers shutdown signals across pair cleanup and refreshes the ZIP digest after adding the helper. These hardening changes followed the supervised measurement. No further rental was used.
