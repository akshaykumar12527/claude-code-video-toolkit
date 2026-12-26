# Benchmark protocol and spending proposal

Approved 2026-12-17 for up to $2 smoke and separately $6 finalists, $8 aggregate. No private uploads, deposits, top-ups or transfers between stages. See [first public results](PILOT.md) and [marketplace comparison](MARKETPLACE.md). Run from the repository root to reproduce the [historical study](../../../blender/benchmarks/workloads.md).

```sh
uv run --offline --no-sync --cache-dir scratch/uv-cache docs/blender/benchmarks/costs.py
```

## Baseline

[Posted receipts](../../../blender/benchmarks/sessions.csv), 14 and 15 December 2026. USD divided by deliveries is a proxy until unique frames pass the new validator.

| RunPod Secure workload | Session seconds | Posted USD | USD per delivery |
|---|---:|---:|---:|
| 4090, 16 review requests | 186.13 | .045526 | .002845 |
| 5090, same requests | 148.74 | .056312 | .003520 |
| 5090, 168 frames | 1063.69 | .410629 | .002444 |
| 5090 portrait, 14 poses over three leases | 730.58 lease seconds | .282000 | .020143 |

The 16 requests repeat frame 1. The M4 CPU took 1359.92 seconds. The portrait failures alone cost $0.187553. Do not mix the 32-sample landscape review with a final-quality cohort. [Historical JSON](results/historical.json) preserves that distinction.

## Freeze the workload before renting

Use the public Christmas fireside animation in [test_blender_spec.py](../../../../tests/python/test_blender_spec.py), method `test_a_fireside_at_christmas_is_come_into_from_the_dark`. Its literal spec needs no private Christmas project. The 11.6 second camera move at 30 fps spans 1 through 348. Start with **49, 181, 334**. The [finalist trials](FINALISTS.md) used these 30 frames. Resolve the animated exposure on frames 1 and 45 before allocation.

| Coverage | Absolute frames |
|---|---|
| Dark room and door | 1, 45, 49, 60, 69, 73 |
| Walk and stamping | 90, 120, 125, 135, 145, 158 |
| Switch and successive tree lights | 168, 169, 170, 181, 193, 205, 217, 229 |
| Lit room, camera travel and settle | 235, 250, 265, 280, 295, 310, 325, 333, 334, 348 |

Make an explicit Cycles variant, 1920 by 1080, 64 samples, denoising on, fixed seed and colour transform, PNG. Keep the original unchanged. Pin Blender 5.3.0 and the Linux image digest. Verify all dependencies are redistributable and approve the public manifest before sending. Hash compiled bytes once and reuse them.

### Alternative for fitted geometry

Use [Tea first](../../../../examples/blender-kitchen/README.md) if fitting or cut coverage is more informative. Fit Mara in an isolated copy first. Source requests EEVEE. Use the same explicit Cycles override and preserve 24 fps. Timeline at 7e38d7a yields 662 frames. Pilot **1, 410, 450**. Choose one cohort for the approved trial. Do not double the runs.

| Shot | Inclusive | Frames |
|---|---|---|
| Door | 1 to 77 | 1, 39, 77 |
| Walk | 78 to 197 | 78, 118, 158, 197 |
| Mug | 198 to 254 | 198, 226, 254 |
| Sit | 255 to 365 | 255, 292, 329, 365 |
| Lid | 366 to 442 | 366, 409, 410, 442 |
| Sip | 443 to 528 | 443, 450, 484, 485, 528 |
| CRT | 529 to 600 | 529, 564, 600 |
| Two shot | 601 to 662 | 601, 621, 642, 662 |

Inspect cut boundaries, movement, geometry, occlusion, lighting and reflections. Do not infer volumetrics from a fire clip. Add separate rights-cleared stress fixtures for missing fire, volume, transparency, high texture and VRAM use, motion blur and procedural coverage. Bake simulations. Compare identical manifests only.

## Stages and provisional USD

1. Offline, $0 cloud. Replay receipts and inject failures. Compare one persistent process with fresh processes in ordered and shuffled passes. Check a tiny contiguous clip with audio. Gate paid trials on quality, cancellation and ownership checks.
2. Smoke, one worker at a time, at most ten billable minutes each including failed starts and idle time. Use [RunPod](../research/runpod.md) 4090 at .89/h ($.1483), [Salad](../research/saladcloud.md) medium 4090 at .347/h ($.0578), [Vast](../research/vast-ai.md) 4090 only if quoted at or below an assumed .90/h ($.1500), and [Modal](../research/modal.md) L40S at 2.1491/h ($.3582 at assumed resource use). Total about **$0.715 compute**, plus a proposed $0.50 combined allowance for disks, transfers, requests and cleanup. Use the **$2 maximum** only after refreshing quotes and bounding extras. This is a feasibility estimate. It excludes tax, deposits and minimum account funding. No top-ups or automatic retries outside the cap.
3. Use the separate approval for finalists only. Two configurations, three independent cold runs each, up to 20 minutes per run at $2.20/h all compute, plus $1 ancillary gives **$5.40**, approved ceiling **$6**. Stop if the pilot predicts the run cannot fit. A ceiling covers all attempts. Do not silently extend time. Report incomplete cohorts. Start with the reference and best alternative. Screen 3090, 5070 Ti, 5080, 5090 by VRAM and measurements, and RTX PRO 6000 Blackwell only for demonstrated memory or throughput needs. Additional configurations need a new quote.

Use the same client region and transport where possible. Record differences. Randomise order, repeat noisy results and report medians, range, sample size, cold first delivery, throughput, retries, missing outputs, billed versus elapsed time, cost per unique valid frame and prediction error. Include failures with zero deliveries. Compare provider totals across attempts before dividing. Separate warm throughput from end-to-end results.

## Acceptance and records

Require exact format, dimensions, channels, alpha semantics, numbering, full decode and SHA256 transfer integrity. Compare against a reviewed final reference. Start with a provisional per-frame RGB SSIM floor of 0.999 and mean absolute error at most one 8-bit level per channel. Inspect difference crops, alpha and cut-adjacent playback for flicker even when scores pass. Quarantine deviations and calibrate against repeated reference renders before automatic acceptance. A checksum alone cannot prove correct rendering.

Keep raw events private. Export sanitised JSON per run and a Markdown comparison. Include run and attempt IDs, provider, region, GPU model/count/power, driver, backend, Blender build, image and scene hashes, settings, frame list, peak VRAM and RAM, provisioning, container start, download, load, render and upload seconds per relevant stage, output hashes, validation scores, errors, retries, billed seconds, price source and UTC retrieval, currency, charge breakdown, estimate and settlement state. Unknowns are null. Group history by workload hash, settings, backend, hardware, provider and batch mode. Exclude historical proxies from automatic forecasts.

## Supervised controller qualification

The [18 December Salad run](SUPERVISED.md) checks the merged single-worker CLI, independent handoff and reference quality. It is a three-frame operational test. Use the matched cohorts for scheduling comparisons.

See the [hosted queue trial](HOSTED.md) for both failed starts and independent cleanup evidence.
