# Public Christmas pilot, 17 December 2026

**Keep both RunPod tiers and Modal eligible.** Secure delivered the lowest observed cost. The successful Modal call finished sooner with an already built image. One failure on a Community host tells us little about the tier. See the subsequent [Vast and Salad comparison](MARKETPLACE.md) before assigning finalists.

| One worker per attempt | Usable frames | Elapsed seconds | USD including failures | USD per valid frame |
|---|---:|---:|---:|---:|
| RunPod Secure 4090 | 3 | 84.57 | 0.020703 estimated | 0.006901 |
| RunPod Community 4090 | 0 | 361.78 | 0.034509 estimated | undefined |
| Modal L40S | 3 | 87.89 + 63.24 | 0.062709 reported | 0.020903 |

[Matched records](results/fireside-1080.json) include per-frame times, checksums, price sources and unknowns. Total provisional $0.117921 of $2. RunPod billing buckets were empty at export. Use reservation exposure until settled. Modal workspace billing showed $0.02689651 and $0.03581230 by app, with a [verified GPU, CPU and memory breakdown](../research/modal.md#18-december-billing-check) on 18 December. No separate transfer line appeared. These amounts precede invoice adjustments. No finalist spend.

## Method and exceptions

Follow the [protocol](README.md) with the public fireside spec, frames 49, 181 and 334, 1920 by 1080 at 30 fps, 64 adaptive samples, seed 0, OpenImageDenoise and RGB8 PNG. Reuse the same prepared scene and image digests from the JSON. Both remote workers used Blender 5.3.0 with OptiX configured. The existing public image was available by digest. No image publication or private assets required. The four-thread CPU reference took 350.74 seconds from first claim through completion. Its timing excludes worker startup.

* [RunPod](../research/runpod.md) rejected one initial Secure create with HTTP 400 before allocation. No charge or elapsed measurement for that request. The next lease cost $0.89/hour plus a disk allowance of $0.004464/hour. It took 60.82 seconds to become ready. Render times were 7.83, 6.11 and 6.17 seconds. Community at $0.34/hour plus disk timed out waiting for a direct port. Neither Pod remains in inventory.
* [Modal](../research/modal.md) returned no usable outputs from the first call. Its 41.09 seconds of app setup overlapped the end of Community provisioning. This departed from the planned serial order. No Community frame ran. The streamed retry had 1.36 seconds of setup and renders of 19.38, 18.29 and 18.32 seconds. Both ephemeral apps stopped with zero tasks. Times include controller overhead and teardown. Summing attempt times does not give campaign wall time.
* Both successful runs scored RGB SSIM 0.999982, 0.999954 and 0.999938 against the CPU reference. Direct decoded comparison between GPUs differed by at most one level per channel. No temporal flicker conclusions from three stills. Peak process memory is not VRAM. No reliable peak VRAM or sustained utilisation measurements.
* The [320 by 180 local pass](results/fireside-320.json) matched decoded pixels exactly for fresh, persistent and reverse execution. The three passes took 10.49, 9.57 and 9.56 seconds. Repeat at production resolution before recommending reuse across scenes.

The comparison uses unique passing frames per provider, includes failed work and leaves zero-success unit cost undefined. Different transports, warm image reuse and one successful run per device prevent reliable forecasts. The paid harnesses were isolated experiments. At the time of this pilot the public CLI supported local references only. On 18 December `batch submit` was added for [one supervised public worker](../OPERATIONS.md#submit-one-supervised-public-worker).
