# Supervised cloud rendering closeout

**Accepted 18 December 2026 under D75.** The toolkit supports operator-supervised rendering of approved public, independently renderable Cycles scenes. Use the existing outbound controller. The Salad native queue remains experimental. Unattended operation, unrestricted private workloads and automatic fleet dispatch remain outside this release.

Start with the [local quickstart](QUICKSTART.md). Configure only the [providers you use](research/setup.md). Follow [submission safeguards](OPERATIONS.md#submit-one-supervised-public-worker) for a single foreground worker. Keep the controller online, preserve the journal, review the quote and reserve, and independently confirm shutdown and [transfer cleanup](OPERATIONS.md#recover-transfers-without-renting-a-worker). An interrupted job needs a fresh authorised start. No new spend is authorised by this report.

## Acceptance review

| Requirement | Evidence and limits |
|---|---|
| Portability and compatibility | [Job v1](SPEC.md) separates picture settings from execution. Existing RunPod studio and Modal workflows remain available. [Public pilots](benchmarks/PILOT.md) delivered three frames each on Secure and Modal. Community timed out on one host. Only Salad passed [live batch submission](benchmarks/SUPERVISED.md). Vast ran through a benchmark harness. The Vast submission CLI passed with doubles only. Keep new Vast starts on hold pending separately approved qualification under CR-TEST-010. Modal batch discovery needs an offline snapshot. |
| Distributed recovery | The [scale study](benchmarks/SCALE.md) demonstrated ten overlapping Salad leases. In the film trial an operator resumed the same journal with four workers after the ten-worker wave. All 281 validated digests survived. Recovery delivered 57 pending frames and ten interrupted transfers. The supervised fleet harness demonstrated scale separately from the [single-worker CLI](benchmarks/SUPERVISED.md). |
| Quality and assembly | 348 distinct valid PNGs in 358 attempts. All 30 reference samples met SSIM 0.999 and mean absolute error at most one per channel. The other frames passed integrity checks only. The H.264 and AAC film decoded fully at 1920 × 1080, 30 fps, 11.6 seconds. Review the [mix warnings and opening](RELEASE.md#film-and-fault-checks) before distribution. |
| Safety and recovery | [Fault and recovery evidence](RELEASE.md) covers leases, cancellation, delayed uploads, restarts and independent deletion drills. The normal watchdog shares the controller host. Retain recovery access and audit after interruptions. Marketplace operators can see plaintext. See [risks](RISKS.md). |
| Planning and cost | Four advisory policies, rate and commitment checks, worker time reports and journal accounting were tested. The 30–60% savings and 20% estimate accuracy targets remain unproven. No automatic provider selection or guaranteed hard spend cap. |
| Regression | At 6aca700 the closeout rerun passed 245 focused Blender tests and 17 Modal tests. FFprobe counted 348 video frames and FFmpeg decoded both streams with error exit enabled. The [earlier full suite](RELEASE.md#local-compatibility-on-18-december) overlaps these checks. |

## Performance and costs

The matched [four-worker study](benchmarks/SCALE.md) used the same 30 Fireside frames, pinned Blender 5.3.0, RTX 4090, CUDA, 64 samples, adaptive sampling and denoising. USD estimates cover reservation through confirmed closure including failed starts. Time in the table covers the successful run through closure. Confirmation delays can overstate compute. Storage, requests, network and tax are excluded.

| Provider | Valid frames | Seconds | Estimated compute USD | USD per valid frame |
|---|---:|---:|---:|---:|
| Salad medium | 30 | 347.85 | 0.129221 | 0.004307 |
| Vast on demand | 30 | 378.55 | 0.174472 | 0.005816 |

Salad modelled about 26% lower compute per frame here. Vast reached first claim sooner. Ten Salad workers shortened delivery after first claim but increased startup overhead on this short sample. Neither comparison establishes savings against RunPod or Modal, whose pilots covered only three frames.

The [complete Salad film](benchmarks/results/scale-film.json) took 927.33 seconds through recovery and closure. Estimated compute was USD 0.606169, or USD 0.001742 per valid frame. Final attributable cost per frame remains unknown. The [three experimental queue attempts](benchmarks/HOSTED.md) separately added USD 0.08291402 estimated compute and zero valid frames. Their cost per frame is undefined.

## Operational closeout

At 17:08 UTC on 18 December, read-only checks found zero Vast instances and zero Salad groups or queues. All 50 primary journal worker rows were closed. Preserve cumulative reservations of USD 8.630068 on Salad and USD 6.142720 on Vast against separate USD 10 ceilings. These are conservative ledger commitments. CR-COST-007 also retains the earlier [RunPod](benchmarks/PILOT.md) USD 0.206488 reservations, [marketplace pilot](benchmarks/MARKETPLACE.md) USD 0.58 holds including the rejected request, and [finalist](benchmarks/FINALISTS.md) USD 5.40 holds pending settlement. Track the USD 0.062709 Modal reported amount separately. Reconcile by stage and rental before aggregation to avoid double counting. Never add them to charges. [Billing reconciliation](OPERATIONS.md#compare-a-private-billing-statement-offline) remains separate.

* **Vast.** Support pointed to the instances and billing pages. Neither the [audit timeline](RELEASE.md#queue-membership-on-18-december), repeated inventories nor charge lookup identified the missing 17 December request. Seven exact primary journal matches totalled USD 0.272. Close the investigation with the historical outcome unknown. Retain the hold. Reopen for a late resource, receipt or charge.
* **Salad.** The SDK reported ready while the queue listed no groups. No delivery occurred. The [membership guard](research/saladcloud.md#queue-membership-on-18-december-2026) passed offline. The provider acknowledged the inquiry. Keep this optional transport disabled pending evidence of delivery, replay and cleanup.
* **Future qualification.** CR-COST-007 tracks final settlement. CR-TEST-010 covers independent cleanup during actual host loss and bounded unattended operation. Both require separate scope before any new paid work. The core release has no dependency on either support reply.
