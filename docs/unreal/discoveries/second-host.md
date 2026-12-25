# Restoring the same edit in another data centre

> **Final charge.** The trial posted USD 0.516493.

18 December 2026. U4 on c664ba7 plus the qualification helpers. See the [provider decision](../../projects/unreal-rendering/benchmarks/providers.md), [reproduction](../../projects/unreal-rendering/benchmarks/reference.md#qualify-another-host), [U2 limits](runpod-reference.md) and [U4 measurements](../../projects/unreal-rendering/benchmarks/results/runpod-u4.json). Both leases used the same pinned worker ZIP, private editor 5.9.0 build 61469031, Ubuntu amd64 and a 450 W RTX 4090. RunPod Secure placed U4 in EUR-IS-1, distinct from EUR-IS-2 for U2. NVIDIA Vulkan 1.4.329, driver 595.112.13 versus 595.112.07. The machine exposed 64 CPUs. No local editor required.

## Matched serial delivery

Seconds on one worker. Delivery covers restore where applicable through on-worker movie verification, excluding initial staging, comparison analysis, operator waits, return transfer and cleanup.

| Run | U2 queue | U4 queue | U2 delivery | U4 delivery |
| --- | ---: | ---: | ---: | ---: |
| Cold 1 | 33.18 | 32.98 | 97.11 | 142.63 |
| Warm 1 | 31.94 | 33.43 | 72.08 | 92.59 |
| Full | 44.83 | 44.27 | 86.94 | 91.92 |
| Cold 2 | 33.35 | 37.78 | 95.96 | 116.34 |
| Warm 2 | 32.26 | 36.36 | 71.45 | 82.08 |

The pilot passed 90 chart checks across three exposures and visual sampling at 0, 75 and 149. Keep the newly generated pilot separate. It has different Arc bindings. Upload only the frozen fixture and drill helper after review. Two fresh restores used the original 20 files, three bindings, preset and edit identity. All five movies decoded to 300 frames with the strongest transitions at 92, 100 and 150. Cue offsets were 0.00125 frames. Inspection around each cold 1 cut showed the intended reflections and lighting with no visible jump beyond the camera change. The largest adjacent preview change outside cuts was below 0.86 levels versus over 15 at each cut.

Local native comparison of the two cold 1 edits gave worst per-frame mean absolute error 0.000140 in 8-bit RGB levels and peak channel error 120. Cut windows peaked at 0.000052, 0.000073 and 0.000068 respectively by frame mean. Worker comparisons of the four other U4 runs with U4 cold 1 peaked at 0.000165 and 120. All passed the original 0.001 and 128 thresholds. Do not generalise to other scenes, drivers or arbitrary splits.

## Recovery evidence

On a disposable restore, terminated the requesting process after publication of a render request. The worker completed 150 frames. Matched the reply ID and inspected the editor without replaying. This simulates loss at the client boundary. No provider outage was induced. Forced metadata publication to fail by occupying the temporary JSON path with a directory. The save marker prevented both preparation and snapshot publication. Recovered from the verified original into a separate directory. A 60 s idle limit released the editor in 64.32 s after inspection. On another restore, cancelled a pending HD render by stopping the supervisor. The client failed and the session cleared. Discarded that entire copy. Only then ran the matched series.

## Where the time went

Readiness took 546.99 s including 461.30 s engine staging. Serial retrieval of the 534,149,120 byte native archive took about 955 s overlapping rendering. The supervised trial used the private exec route with 480000 byte chunks, a digest check and 301 individually named files. The documented per-file client is another retrieval path. A concurrent redundant snapshot read encountered HTTP 429. Verified the returned identity and reused the matching local objects by SHA256. No render was repeated due to transfer. Prefer serial requests with backoff. Measure private bulk transfer before scaling.

The lease ran 2045.97 s through deletion. Estimated GPU and temporary disk cost USD 0.519341 or 0.001731 per unique frame including drills, startup and idle. U2 posted USD 0.305750. Different trial overhead prevents a direct production cost comparison. Existing private cache and request charges remain unallocated. The verified private archive contained 674 files. The provider list was empty and exact lookup returned 404. See [RunPod billing](https://docs.runpod.io/pods/pricing).

U4 qualifies this single-provider pair for a supervised concurrency test. Staging and return time dominate this short edit. U5 then [measured the pair](concurrent-delivery.md). A single warm worker stays the default.
