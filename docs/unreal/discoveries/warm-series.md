# U9 warm editor economics

> **Final charge.** The run posted USD 0.647507 for 2,559.205 seconds.

[Operator procedure](../../projects/unreal-rendering/WARM.md) and [aggregate results](../../projects/unreal-rendering/benchmarks/results/runpod-u9.json). Based on 7548705 with the U9 study helpers. Linux, RunPod Secure EUR-IS-2, RTX 4090, driver 595.112.07, 24564 MiB, 450 W. The pinned editor build 61469031 passed the NVIDIA Vulkan startup gate. One restore from the existing private volume. No inbound ports. One hour provider deadline and 900 second idle limit.

## What counts as a minute

The 60 requests alternate overlapping one-second ranges from two frozen U2 camera moves. Each has a distinct arc and start combination. Avoid the wide insert at frames 92 through 99. Use the existing HD profile at 1920 by 1080 and 30 fps with four spatial samples and one temporal sample. Run the same editor process throughout. No change to project assets, camera keys or shaders between requests. This measures a cached rerender of synthetic material. It cannot price a new minute of unique animation, a cache miss, a different lighting pass or a full frame export.

The initial bundle carried the private restore and a 4,320,000 byte CRC table. For each selected frame return changed 24 by 24 RGBA tiles through authenticated exec. SHA-256 over all decoded pixels must match the worker after reconstruction. Compare RGB with cold1 on every frame, requiring mean absolute error at most 0.001 and maximum channel error at most 128 on the byte scale. Publish only complete shots. Counts below cover binary application payloads before base64, request headers and polling. No claim about total billed bandwidth.

## Starting mid-arc failed

Shot three began at frame 27 for a selection starting at 33. Six prior frames were insufficient. The first selected frame had mean error 0.020235 and peak 60. The rejected packet was 61,866,380 bytes. Mean error alone failed the gate. Both thresholds come from verify_reference.py. The operator recorded rejected.json separately using the worker header including index, pid and bounds, claim time as started, packet_bytes, mae and peak. The full failed claim stayed private. After inspecting the completed attempt, install the corrected helper in the same private worker and verify its digest. Start playback at frame zero and end two frames after selection where possible. Shot three then returned 1,855,154 bytes. Shots one and two already began at zero. The lead-in adds work but preserves the reference comparison. The initial result does not establish a cause for the difference.

## Delivery and recovery

Separate controllers restart after shots 10 and 30 and verify already published files before continuing. This covers a process handoff and a supervised rejected result. It does not simulate loss of a GPU. Hard-link accepted PNGs into a private temporary timeline for each cumulative H.264 and AAC movie. Require exact decoded count, frame rate, dimensions and zero video start. At 160 by 90 every expected cut must exceed every within-shot change in mean absolute RGB difference. Check decoded 48 kHz cues at every cut within one frame. These tones test timing only.

## Results on 18 and 19 December 2026 UTC

| Shots | Selected / rendered | Warm seconds | Selected frames per warm minute | Seconds from lease to checked movie | Accepted MB | Cuts and cues |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 300 / 755 | 416.36 | 43.23 | 1149.27 | 18.10 | 9 |
| 30 | 900 / 2539 | 964.98 | 55.96 | 1704.75 | 54.36 | 29 |
| 60 | 1800 / 5339 | 1832.91 | 58.92 | 2586.12 | 109.21 | 59 |

Cumulative times include the 156.22 seconds between failed dispatch and corrected dispatch. Rendered counts exclude the 38 rejected frames. Startup took 721.59 seconds including the 4.54 MB initial upload, 494.69 seconds of engine restore and 43.05 seconds to launch the editor. Local preflight and table generation preceded allocation. The reload gaps after 10 and 30 were 1.41 and 2.78 seconds. Accepted requests took 798.79 seconds on the worker plus 330.05 seconds packing and 143.98 seconds reconstructing locally. About 400 seconds remain for dispatch, polling, transfer and other overhead after subtracting gaps. Transfer alone was not timed.

The worst accepted mean was 0.000186 and the largest channel error was 120. Only 153,996 of 6,480,000 selected tiles changed. The smallest decoded cut difference was 9.85 against a largest internal change of 0.87 rounded up. Maximum cue offset was under 0.002 frames. Reviewed a one-frame-per-shot contact sheet. Final local delivery took 24.04 seconds. Editor resident memory went from 5.01 to 5.15 GiB with a sampled high of 5.29 GiB. Whole-device memory went from 906 to 1040 MiB with a sampled high of 1175 MiB. Samples before and after each request cannot establish in-render peaks or long-term stability.

## Economics

The GPU quote of USD 0.89 per hour plus USD 0.02381 per hour disk allowance gives USD 0.65017 for the observed 2561.37 seconds through confirmed deletion. The warm interval alone cost about USD 0.465. Direct lookup returned 404 and the inventory was empty. Retain USD 0.914 until billing settles. Excludes ongoing private cache storage, separate network fees and local work. No new cache provisioned.

| Finished minutes | Basis | Leases | Active USD | Full reservations USD |
| --- | --- | --- | --- | --- |
| 1 | Observed time | 1 | 0.65 | 0.914 |
| 5 | Projected | 4 | 2.87 to 3.07 | 3.66 |
| 10 | Projected | 8 | 5.74 to 6.13 | 7.31 |

Charge 728.46 seconds per lease outside the warm interval. Subtract the single failed attempt and recovery gap for a steady 27.94 seconds per shot. Retaining one such incident per minute gives 30.55 seconds. Leave 360 seconds for a request and 150 for cleanup inside each hour. This fits an estimated 84 or 77 shots per lease respectively. Round leases up, then charge actual projected time at the same rate. The range is a sensitivity check on one run. It assumes repeatable cached work, similar hosts and an operator partitioning longer edits across leases. The fixed study client stops at 60. No longer edit was commissioned or tested.
