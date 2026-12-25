# A 14-frame Blender test on Apple Metal and a rented RTX 5090

For a single pose, start on the Mac. For a sequence, measure the time until the last PNG reaches the editor. A warm frame took 6 seconds on the 5090 and 19 on the Mac. The successful lease took 245 seconds, including startup. The Mac took 273 seconds to render the frames, excluding Blender startup. Two failed starts added another 486 seconds to the cloud experiment.

## What we measured

On 15 December 2026 we used Blender 5.3.0, build 02f0899d78e3, with two self-contained portrait scenes. Each device rendered the same nine poses from one scene and five from the other. Cycles used 1080 × 1920, 32 adaptive samples, denoising, seed 24, persistent data and no motion blur. We used Metal on a ten-core M4 GPU and OptiX on one Secure Cloud RTX 5090. Each scene started in a fresh Blender process. One lease covered both scenes. See the [paired timings](portrait.csv).

| Time in seconds | M4 Metal | RTX 5090 |
|---|---:|---:|
| First pose in scene A | 25.47 | 8.50 |
| First pose in scene B | 17.04 | 6.44 |
| Mean of the remaining 12 poses | 19.18 | 6.01 |
| All 14 frame requests | 272.68 | 87.06 |

The local clock includes pose evaluation, rendering and writing the PNG. The remote request ends when the PNG reaches the Mac. The 5090 spent 5.06 seconds on the average warm render call. Evaluation, communication and local handling account for the rest. The minimum full-frame structural similarity across the 14 pairs was 0.999449. Inspect fine details at native resolution as well.

## Where the savings went

The successful lease took 244.56 seconds. It took 137.21 seconds to connect and 12.49 seconds to sync. Starting both Blender processes, closing them and other overhead accounted for about eight more seconds. Local load varied. A later production pass on the Mac averaged 12.61 and 12.13 seconds per new frame in the two scenes. Those different frames give context for the high local times in the matched sample.

Two earlier attempts hit the four-minute startup limit while the worker image was downloading. Neither returned a frame. The successful attempt allowed ten minutes for startup inside a fifteen-minute lease. It connected within the original four minutes, so the trial cannot tell us whether the longer limit was necessary.

## What Runpod charged

| Attempt | Lease seconds | Billed seconds | Posted USD |
|---|---:|---:|---:|
| First timeout | 244.13 | 243.027 | 0.094183 |
| Second timeout | 241.88 | 240.923 | 0.093370 |
| 14 frames returned | 244.56 | 243.711 | 0.094447 |

Runpod posted **$0.282000** across the three attempts, including $0.187553 for the two failed starts. At $1.39 per GPU hour plus the disk allowance, the controller estimated $0.094732 for the successful lease. All three temporary Pods were deleted.

An earlier billing check covered only 188.708 seconds of the successful lease and also understated the second timeout. The table uses a later billing check. Run `uv run tools/blender_session.py reconcile` again if the billed duration falls well short of the lease clock.

## Repeat with your own scene

Follow the [studio rehearsal](../../blender-cloud-studio.md#runpod-rehearsal-and-limits). Use the production profile so the portrait width stays at 1080. Record the scene revision and Blender build, then select poses on either side of a cut. Save the first request separately for each process. Time the remaining requests through delivery, check GPU evidence and verify image dimensions. Keep failed attempts in the cost record. Compare the total lease against local elapsed time before choosing a host for the next sequence.
