# Four-worker public benchmark, 17 December 2026

[Frame and worker records](results/four-1080.json) extend the [rehearsal and account review](FLEET.md). The four SaladCloud workers delivered every requested frame. Vast.ai lost offers during admission. This run cannot rank the two providers.

| Provider | Workers launched across attempts | Valid frames | Model USD | Model USD per valid frame | Retained commitments USD |
|---|---:|---:|---:|---:|---:|
| SaladCloud | 4 | 30 | 0.129221 | 0.004307 | 4.975171 |
| Vast.ai | 2 | 0 | 0.009665 | undefined | 3.350000 |

The model multiplies each hourly quote by the interval from reservation through confirmed closure, including unsuccessful starts. It counts nonbillable preparation and excludes storage, transfer, requests and tax. Model values remain provisional. Commitments include earlier trials and must stay within the separate USD 5 limits. A later charge query showed one partial Vast start at USD 0.001 and the other still missing. No zero-cost inference. No comparison to RunPod or Modal.

## Test conditions and results

Use the [finalist](FINALISTS.md) public Fireside scene, pinned Blender 5.3.0 image, CUDA, RTX 4090, same 30 sparse frame numbers, resolved animated exposure and 1920 by 1080 PNG settings in the record. One frame per lease. A local watchdog per worker, 600 second job, 300 second provisioning limit, 240 second peer wait and 120 second lease. Count time from first reservation to last closure. Exclude initial local preflight and later numerical comparisons. Never encode the sparse sample as a continuous film.

* Salad medium at USD 0.347 per GPU-hour. Four overlapping leases, 8, 8, 7 and 7 frames in launch order. No retries. First claim after 236.79 seconds, then 93.05 seconds to the final accepted output. Total 347.85 seconds. All 30 digests and decoded images passed verification and every numerical comparison passed against the local references. Minimum SSIM 0.999646. The readiness barrier consumed most of the elapsed time. Evaluate staggered dispatch separately before using a larger pool.
* Vast on demand. A changed or unavailable listing stopped the first plan before reservation. Two subsequent trials each obtained one receipt, then the second exact offer failed revalidation. Both workers closed after about 39 seconds. No frames leased. The later attempt reduced the transfer limit to USD 0.015 per GB and fixed allowance to USD 0.35 using the same 20 GB planning envelope. Both prefixes were empty. No missing receipt in these trials.
* After implementing [preapproved alternate listings](../OPERATIONS.md#intermediate-trial-and-unmatched-vast-requests), the remaining USD 1.65 allowed four holds of USD 0.41. Each allows USD 0.72 per hour and USD 0.29 for 20 GB at up to USD 0.012 per GB plus USD 0.05. Require four distinct offers plus three spares, unchanged over three searches. Five windows yielded 4, 4, 4, 4 and 3. No start. The live alternate path remains unverified. [Vast offer search](https://docs.vast.ai/api-reference/search/search-offers) is a snapshot.

## Next gate

Do not move to ten. Even at USD 0.12 per worker Salad would need a USD 6.175171 cumulative ceiling. Vast would require USD 7.45 at USD 0.41 per worker before another four-worker trial. These scenarios grant no approval. First review actual bills, remaining holds, availability and the effects of slow starts. The CLI can [assemble a complete job](../OPERATIONS.md#assemble-controller-frames) after cleanup. The 348-frame film still needs a complete render.

Two post-expiry sweeps confirmed all 60 revoked Salad keys absent and zero objects remaining. Independent exact-name checks found no remaining trial resources on either provider. No unattended cleanup mechanism was deployed.
