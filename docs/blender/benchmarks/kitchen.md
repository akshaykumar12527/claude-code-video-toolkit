# A local turn of the head

**Observed, 14 December 2026.** [Run the kitchen exercise](../../../examples/blender-studio/README.md) from a fresh worker. MacBook Air M4, 24 GB, macOS 27.0.1 arm64, Blender 5.3.0 build 02f0899d78e3. Toolkit scene sources at b8490b5, studio in development. [Raw timings and SHA256 manifest](kitchen.json). Scene revision bac078d8dd1db5e45d6b5fa20393be5149e1d6e24e9aab9bbfa209763250b18f. Rebuilding can change binary hashes.

| Step | Seconds |
|---|---:|
| Original check including EEVEE stills, after fitting | 95.72 |
| Local worker ready, including startup of 0.951 and hashing of 0.006 | 0.971 |
| First request at frame 450 | 0.991 |
| Median of next 17 requests | 0.861 |
| Nearest rank p95 of those 17, here the maximum | 0.893 |
| All 18 requests including the sheet | 15.795 |
| Four follow-up candidates including the second sheet | 3.499 |

Cycles CPU with four threads, inspect, 640 by 360, two samples, denoise, adaptive sampling, persistent data, seed 17. Peak worker RSS 794.88 MiB. One Blender PID through 24 images including the restored range. No cloud charge. This measures a cheap diagnostic at a fixed frame. It says little about final frame cost. In a separate CLI smoke run with the test suite active, eight refinement requests, checkpoint, reset, restore, two frames and shutdown took 17.79 seconds including startup. Warm median for the seven repeats after its first image was 1.49 seconds. Frame mix and system load both changed.

Time requests from just before submitting the edit until the client has a local path. This includes polling, transfer and writing the PNG. It excludes Python CLI startup, a person's review time and sheet composition. The worker times frame evaluation, applying changes and rendering including PNG encoding. Overhead includes transfer and decoding. Subsequent versions also report process CPU seconds. Device utilisation, shader compilation, rig evaluation and simulation need separate traces. No timing here isolates the effect of persistent data.

For another scene run its normal check, point start at its scene.blend, pick a valid frame and use an empty control plus a named camera or light from status. Repeat with identical JSON on each host. Keep first requests separate across multiple fresh sessions. Reject comparisons across restarts or different engines, samples, seeds or scene revisions. Record provision and sync time, driver, location, observed device evidence, failed attempts, receipt and total cost divided by usable images. The [later RTX 4090 and 5090 comparisons](workloads.md) used different scenes. This kitchen run has no matching GPU sample.

The automated run with a test suite still active took 46.82 s for startup, 25 frames, two sheets, checkpoint round trip and shutdown. Ready in 1.21 s, first image in 2.24 s, subsequent 17 at median 1.83 s and p95 2.12 s. Both runs showed a mean absolute difference of 17.07 levels over Mara's head and 0.36 in the upper left background between the control and the first turn. A full image difference box covered the entire frame because even distant pixels changed slightly. The benchmark now requires a five level margin in the head patch. That threshold and crop are specific to this composition.

## Testing the Linux transport on the Mac

**Observed, same host, Docker 29.9.3.** The [container check](../../../examples/blender-studio/README.md#exercise-the-pod-image-without-renting-a-pod) built Linux amd64 Blender 5.3.0 from a verified archive. First sync took 4.01 s and the second 2.43 s. Even a cache hit opens SSH connections to verify hashes and link paths. The emulated CPU took 10.23 s for a request including the returned image. This tests packaging and transfer. It gives no estimate of GPU speed or network latency. Compare multiplexed SSH or a single batched manifest exchange if remote setup dominates.
