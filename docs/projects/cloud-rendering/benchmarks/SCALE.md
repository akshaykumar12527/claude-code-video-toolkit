# Supervised scale trials, 17 December 2026

The approved USD 10 ceiling on each service includes all [prior stage commitments](FOUR.md). These are separate risk limits. The benchmark uses the public Fireside scene, pinned Blender 5.3.0 image, CUDA, RTX 4090, 64 samples, adaptive sampling, denoising and 1920 by 1080 RGB PNGs. The same 30 sparse frame numbers and picture hash were used for each scale comparison. A complete film also resolves exposure on the intervening frames.

## Four workers

[Detailed Vast records](results/scale-vast.json) and [earlier Salad records](results/four-1080.json). Use quoted hourly rates from reservation to confirmed closure as a provisional compute model. This includes failed starts, waiting and cleanup. It can count nonbillable time and excludes storage, request, network and tax charges. Posted receipts are shown separately.

| Provider | First claim s | Lease span s | Successful run through closure s | Valid frames | Model USD including failed starts | Model USD per valid frame |
|---|---:|---:|---:|---:|---:|---:|
| Salad medium | 236.79 | 93.05 | 347.85 | 30 | 0.129221 | 0.004307 |
| Vast on demand | 115.19 | 98.46 | 378.55 | 30 | 0.174472 | 0.005816 |

The successful Vast trial used two original offers and two preapproved spares from eight stable listings. It allowed USD 1.50 per hour with USD 0.45 for ancillary costs per worker. The first four leases overlapped for 8.8 seconds. Workers delivered 7, 6, 10 and 7 frames in launch order with zero retries. Minimum SSIM against local references was 0.999646. The outputs arrived earlier than on Salad, but the controller spent longer confirming closure. A temporary inventory error occurred. The controller returned a removal error even though watchdog recovery closed the journal and the job reached COMPLETED. Independent exact receipt checks and a full account inventory showed zero instances. The task prefix was empty.

The successful run model was USD 0.164807. Include USD 0.009665 for the two prior partial launches. The earlier rejected plan made no reservation. At 19:18 UTC the four successful Vast receipts showed USD 0.048, 0.058, 0.040 and 0.049, USD 0.195 together. Including USD 0.001 from one partial start gives USD 0.196 posted so far. The other partial receipt remains missing. Do not add modeled compute to posted charges for the same rentals. One run cannot establish a lasting cost or speed advantage. No matched RunPod or Modal result exists.

## Ten Salad groups

[Frame and worker records](results/scale-ten.json). Ten medium groups at USD 0.347 per hour. At most USD 0.12 reserved per worker, with USD 0.36 hourly ceiling and USD 0.06 for ancillary costs. Kept the shared 600 second job cutoff. Applied a 360 second provisioning limit from each reservation and a 360 second readiness wait. Each group started serially after its predecessor's creation receipt.

All ten first leases overlapped for 8.78 seconds. All workers delivered between two and four frames. All 30 distinct requested frames passed, with 30 attempts and minimum SSIM 0.999646. The first claim took 371.71 seconds from the first reservation. Delivery took 39.13 seconds from that claim, compared with 93.05 seconds on four. The extra workers shortened the delivery interval, but waiting for the slowest group dominated the short job.

One watchdog exhausted confirmation retries. All ten groups were absent. Five further exact checks under lock confirmed the final missing group. The controller retained every hold, rechecked outputs and finalised the original job. The model includes 702.20 seconds from first reservation through manual closure, USD 0.431896 or USD 0.014397 per valid frame. This overstates compute for time when the instance was already absent. No bill or compute usage is inferred from this delay.

The follow-up stores acknowledged DELETE calls on the journal before further polling. This permits a fresh five-read absence check after a restart. A missing creation receipt, a failed delete or an identity mismatch still requires reconciliation. Neither deletion acknowledgements nor finalisation release reservations.

## Complete Fireside film

[Film record](results/scale-film.json). The first ten staggered workers delivered 281 valid frames before the ten-minute cutoff, leaving 57 pending and 10 interrupted transfers. A second wave used four workers on the original journal and delivered those 67. It used the shared local preflight and left 20 seconds for render and transfer near cutoff. All 281 earlier digests were unchanged. All 348 frames completed exactly once in 358 attempts. The 30 reference comparisons passed with minimum SSIM 0.999646.

First reservation through last closure took 927.33 seconds including recovery. The quoted compute model totals USD 0.606169, or USD 0.001742 per completed frame. The first wave accounts for USD 0.504389. Billing remains unsettled. The local assembly produced H.264 and AAC, 1920 by 1080 at 30 fps for 11.6 seconds. FFprobe counted 348 frames. Full decode succeeded. Comparing each decoded frame in order to its source at 160 by 90 yielded a worst mean channel difference of 2.496 on an 8-bit scale. This reduced-size check supplements the full PNG validation.

At 19:47 UTC the four successful Vast charges had increased to USD 0.226 combined. The earlier USD 0.195 snapshot illustrates billing lag. No active trial resources or residual objects were visible. After expiry the sweep verified 709 keys absent with zero pending and zero residual objects. At 20:51 UTC all 43 trial journal entries remained closed and the four Vast charges still totalled USD 0.226. One earlier partial launch still lacked a charge.

## Restart request replay

CR-STOR-007 replayed the 709 revoked film keys in a fresh in-memory journal against simulated storage on 2026-12-17. Each DELETE succeeded and every HEAD returned missing. The first dispatch sweep made 1,418 requests, repeat dispatch made zero and an explicit full audit made 1,418. This measures request counts only. There was no live timing, billing or remote deletion.

## Worker time from the controller journals

A read-only replay on 18 December measured each reservation separately. Parallel workers accumulate time simultaneously. The [report definitions](../OPERATIONS.md#interpret-worker-time-and-projections) explain overlap and expiry. All durations below are worker seconds.

| Trial | Valid frames | Total reserved time | Outside frame leases | Outside leases (%) | Failed leases alone |
| --- | ---: | ---: | ---: | ---: | ---: |
| Salad four | 30 | 1340.62 | 996.46 | 74.33 | 0 |
| Salad ten | 30 | 4480.76 | 4147.93 | 92.57 | 0 |
| Salad film across two waves | 348 | 6288.79 | 2000.34 | 31.81 | 95.41 |
| Vast four successful allocations | 30 | 1209.71 | 849.11 | 70.19 | 0 |
| Vast two partial launches | 0 | 78.78 | 78.78 | 100 | 0 |

For the same 30 frames the ten Salad groups accumulated 3151.47 more seconds outside leases than the four groups. The ten-group interval includes manual closure confirmation after the group may already have disappeared. Their shorter delivery interval did not offset that overhead. Prefer the smaller group for this measured short workload. The film spread startup over more frames. Its ten failed attempts accounted for 95.41 seconds spent only on failed leases. These figures cannot separate provider allocation from loading or idle time. Retain the two Vast partial starts in any cost comparison. No billing data changed.
