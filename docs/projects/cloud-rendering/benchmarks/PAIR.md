# Two concurrent marketplace workers, 17 December 2026

[Sanitised records](results/paired-1080.json) extend the [recovery drill](CHANNEL.md). Use these results for lifecycle verification only. The six-frame selection and failure mix differ from earlier trials.

## Result

Two separate SaladCloud groups each delivered three public Fireside frames. Both ran the same pinned Blender 5.3.0 image with CUDA on a desktop RTX 4090, one replica per group, medium priority, any location. Both quotes were USD 0.347 per hour. Use the same image, input digest, animated exposure overrides, resolution and sample count from the JSON when repeating.

| Worker in launch order | Frame numbers | Reservation through verified closure | Model USD |
|---|---|---:|---:|
| First | 45, 169, 348 | 145.64 s | 0.014038 |
| Second | 1, 120, 250 | 134.85 s | 0.012998 |

The first two leases overlapped and both workers continued to claim work. The interval from first claim to last accepted upload was 36.91 seconds. End to end from the first reservation through job completion took 146.12 seconds. All six expected frames were present exactly once with zero retries. The controller verified PNG size, dimensions, digest and decoding. All six passed compare_png against the previous local references with SSIM at least 0.999733 and maximum channel mean error below 0.025 on the 8-bit scale. The timestamps measure controller activity including transfer. They do not isolate GPU time. This sparse sample cannot establish film continuity or a speedup over one GPU.

## Failed starts and cost

* The first Salad request produced no usable creation receipt. Recovery found the exact group by name. Teardown did not get confirmation through the normal path. A separate five-read absence audit closed the worker with its full hold. No second group was launched on this attempt. Count 110.60 seconds through reconciliation and USD 0.010661 in the model. A fresh pair used a longer create timeout.
* The first Vast request had no usable receipt. The second worker never launched. Repeated inventory checks found no matching rental. The watchdog exhausted its recovery attempts. Keep CLEANUP_REQUIRED, retain the hold and check the account before any further Vast rental. No charge is assumed or excluded from a provider comparison. No live Vast pair was established.
* All three Salad reservations together model USD 0.037697, or USD 0.006283 per valid delivery. Multiply quoted hourly rates by time through closure, including time spent waiting for allocation and verifying deletion. This can overstate billable running time. Storage, requests, network, tax and settlement are unknown. The earlier stage and these attempts share one USD 5 ceiling per provider. Cumulative commitments are USD 4.498795 on Salad and USD 2.25 on Vast. Do not treat unused commitments as available cash.

## Limits

One controller host, one provider at a time for rendering, private storage, public test scene only. Each worker had its own provider session, task prefix and local cleanup watchdog. The controller and both watchdogs share a host and credentials. The tested path used the original ready wait. The final patch additionally bounds that wait by idle_seconds, locks competing controllers out and signals a partner on failed startup. Those follow-up changes passed offline tests. No automatic dispatch, ten-worker rental or private upload was attempted.
