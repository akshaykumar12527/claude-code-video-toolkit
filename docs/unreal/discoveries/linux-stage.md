# A five-second movie on a private Linux editor

15 December 2026. **Verified for one primitive stage.** Can a laptop operator use Epic's private image without storing the engine locally, direct a warm editor and replay the result after closing it? Follow the [worker setup](../../../examples/unreal-studio/README.md#stage-the-pinned-private-editor) and [movie commands](../../../examples/unreal-studio/README.md#render-and-recover-the-cloud-stage). The [image log](epic-images.md) records two failed direct pulls and the successful staged transfer. See [Epic's container guide](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-for-using-container-images-in-unreal-engine) for the upstream distribution route.

![Decoded frames 0, 75 and 149](../../../examples/unreal-studio/cloud-arc.jpg)

## Environment

Runpod Secure EUR-IS-1, RTX 4090 with 24564 MiB, NVIDIA 595.112.13, Ubuntu 24.04 amd64, 160 GB disposable disk. The worker had no registry token or public ports. Provider command sessions carried scripts and results. The engine came from eight digest-checked layers of the private dev-slim cache. GNU tar extracted the editor tree as ue4. The host supplied graphics libraries. Direct registry pulls had previously stalled. Unreal 5.9.0 build 61469031 used Vulkan on the NVIDIA device offscreen without Xvfb. Editor Python 3.13.17, controller Python 3.12.3, Pillow 10.2.0.

## Results

| Step | Measured on worker |
|---|---|
| Restore engine to executable local disk | 555.97 s, about 56 GiB expanded |
| First editor ready | 38.20 s |
| Reference and changed key on the same PID | 2.502 s and 0.515 s. Mean green minus red increased by 105.19 code values. Both retrieved images showed the change. |
| Entire two-frame check including shutdown | 50.87 s |
| Movie session ready | 32.33 s |
| Six draft views before sheet assembly | 3.717 s overall, median 0.489 s and p95 1.246 s per view |
| Save map and create sequence | 0.151 s and 0.101 s |
| Movie Render Queue, 150 frames at 960 by 540, 30 fps | 8.079 s before encoding |
| New editor ready on restored project | 32.32 s |
| Repeat queue without reloading geometry | 5.460 s before encoding |

**Failure and fix.** On revision a6dfad2, load the primitive stage and request cameras. Generated patches repeated the actor type, which the experiment controller rejects before sending a capture. Strip type from generated edits while preserving validation of user input. The regression test exercises six stills and 150 motion samples. Retrying on the same editor returned all six views. View 2 kept the dial readable and showed the top face. The saved checkpoint records that choice. The preset sequence begins at 28 degrees with a different height and moves to 74 degrees. Later views lose the dial behind the silhouette. Shorten the sweep if the dial must stay visible.

**Persistence.** The closed project copied six objects totalling 103,119 bytes to private storage. Repeating copied zero. A new project restored from the volume on the same worker. A different editor PID found ten actors, an exact scene match to view2 and the saved sequence. Both silent movies were retrieved with digest checks. The first passed toolkit QC and visual inspection at frames 0, 75 and 149. FFmpeg reported overall SSIM 0.996173 between decoded movies. The file hashes differed. An independent snapshot also passed restoration on the Mac filesystem. This check did not launch the Linux snapshot on Metal.

```sh
ffmpeg -i first.mp4 -i restored.mp4 -lavfi ssim -f null -
```

**Cost and limits.** Request through confirmed deletion took 1,117 seconds. At $0.89 per GPU hour plus $0.10 per GB per 30 days for temporary disk, that is about $0.283 including setup, review and both renders. The posted Pod charge was $0.282086 including temporary disk for 1,111.058 billed seconds. Across the investigation, posted probe, direct pull and synthetic storage Pod charges totalled about $0.1423. The three staging Pods posted $0.140530 combined. These nine Pod charges through the primitive stage totalled about $0.565 including temporary disks, before global storage and request charges. The private volume persists. Recheck [storage terms](https://docs.runpod.io/storage/globalvolume/overview) and the account allowance before reuse. No Pods remained after deletion.

**Next practice.** Group edits into bounded sessions because restoring the engine dominated time. Measure laptop round trips separately. The [speaker follow-up](speaker-leases.md) tested recovery after deleting the original worker. This result cannot predict character performance, hardware RT, full production quality, cross-host determinism or useful choices per ten minutes. Keep a separate source backup.
