# A Blender speaker across two GPU leases

> **Older page.** The [managed command](managed-startup.md) now does these steps from the laptop. A jointed character has since been [moved the same way](portable-replay.md).

15 December 2026. **Objective.** Carry one authored shot across Pod deletion without another FBX import. Follow the [two-lease walkthrough](../../../examples/unreal-studio/README.md#compare-two-speaker-leases). Use the same [private engine cache](epic-images.md) and build for both machines. The [Mac reference](metal-stage.md) used the same original Blender 5.3 export, view4, goldFour lighting and preset sequence. See [Epic's import workflow](https://dev.epicgames.com/documentation/unreal-engine/interchange-framework-in-unreal-engine).

## Preparation and observed failures

Both Runpod Secure workers used RTX 4090, driver 595.112.07, Ubuntu 24.04, Unreal 5.9.0 build 61469031, Vulkan, one 160 GB disposable disk, no public ports, no registry credential and a private global volume. Each had a 40 minute provider stop deadline and a shorter foreground timeout with termination on exit. The controller used Pillow 10.2.0 on the first worker. No Mac engine process was needed.

* A manually assembled transfer omitted stage_image.py. The restore helper imports its pinned digest and transfer function even on a host without credentials. Supplying the missing helper allowed extraction. Use `unreal_smoke.py --worker-bundle` for the whole example. The isolated ZIP test launches each relevant CLI with --help. The small --bundle option still targets installed editors.
* The provider command transport rejected a single 32,090 character argument. In this trial the limit was 4,096. Splitting the original FBX into chunks and verifying the reconstructed hash worked. Prefer a private file transfer for larger assets.
* A stop request followed by waiting only for session.json to disappear produced a busy snapshot failure. The supervisor removes that file before waiting for the editor and releasing the lock. Retrying after supervisor exit succeeded. Use `stop --wait` before backup. Check supervisor status separately after a crash. Never remove lock files to force a save.
* The 23-object copy took longer than a short command session. Read the completion record before retrying. On the first worker the copy finished successfully after the client stopped waiting.

## First worker

EUR-IS-2 extracted the engine in 707.59 s. The editor started in 41.86 s. The FBX digest matched the Mac copy. Import took 1.807 s. All ten named slots and the 68 cm mesh height matched. Applying the scene took 12.144 s and the first draft capture took 6.254 s. Six warm views took 3.739 s before sheet assembly, with median 0.574 s and p95 0.684 s. These exclude transport to the laptop.

The saved sequence took 14.195 s in Movie Render Queue before encoding. The 960 by 540 silent movie passed QC. Comparing it to the earlier Mac restore with compare-arc gave mean SSIM 0.993499, minimum 0.992974 at frame 75. At frames 0, 75 and 149 the dial placement, brass trim and framing agreed visually. This is a comparison of decoded H.264 outputs. Renderer, shader state and encoding may all contribute to differences.

The stopped project contained 22 snapshot files. Replication including the manifest copied 1,346,717 bytes in 26.31 s. An independent copy restored on the Mac filesystem and the FBX matched by SHA256. The Pod was deleted and the empty list verified before starting the second lease.

## Second worker

EUR-IS-1 received only the new 17-file toolkit ZIP. The private volume supplied the take and engine. Project restore took 3.715 s and the FBX passed its independent digest check before launching Unreal. Engine extraction took 539.28 s and editor startup 39.57 s. Before any edits, inspect matched the previous engine build, all eight actor records, assets and scene. The scene also matched goldFour. Rendering the saved sequence took 15.917 s in the queue. No FBX reimport or scene reconstruction command ran. The new stop --wait returned lock_released and an immediate second save produced the exact original snapshot ID.

![Mac, first Linux worker and recovered Linux worker at frames 0, 75 and 149](../../../examples/unreal-studio/speaker-comparison.jpg)

Rows from top to bottom show the Mac reference, first Linux worker and second Linux worker. Columns show frames 0, 75 and 149. Both cloud MP4s passed silent QC and digest checks after retrieval. The two Linux files have distinct hashes. Mean SSIM was 0.995595 with minimum 0.993073 at frame 0. The framing, dial and lighting are visually consistent in the sampled images. Keep original renders for editorial continuity when matching individual frames matters.

**Cost.** Both deletes returned 204 and the lists were empty. Request through deletion took 1,041 and 729 seconds. At $0.89 per GPU hour and $0.10 per GB per 30 days of temporary disk, estimated combined cost was $0.449 before global volume requests. Later billing showed $0.261497 and $0.184202 including temporary disk, $0.445699 combined. The [automated follow-up](managed-startup.md) measured the next startup change. See [earlier charges](linux-stage.md).

**Practice.** For this rigid prop the Mac can operate as a client with no local Unreal installation. Keep the Blender source, toolkit revision, approved image digest, take hash, independent snapshot and accepted footage. The snapshot is specific to the example project. It excludes general project configuration, custom plugins and caches. A skeletal character, different engine revision or recovered editor after a crash still needs a separate trial. Engine extraction dominated both sessions. Measure faster startup options before renting hardware for more short individual shots.
