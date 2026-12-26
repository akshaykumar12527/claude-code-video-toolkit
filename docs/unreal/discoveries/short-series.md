# Budgeting a shared set for short episodes

20 December 2026. **Single production observation** at fe8c7e4. The aim was to change the camera for each episode while paying for one cold editor start. These are measurements from a private adaptation of the managed worker. The public controller does not include that set or a series command.

## Keep the rental separate from the edit

On macOS arm64, create the worktree and check out the tools before starting production. A new worktree has its own ignored files. Read only the required credentials from the configured environment. Keep the receipt directory with the checkout that opened the lease until shutdown and billing are confirmed. The allocation lock lives under each checkout's scratch directory. Two worktrees can race even when they share Git history. Coordinate the start with other operators and retain the provider inventory check.

Prepare camera paths, materials and the export job locally. Check the [private deployment runbook](../providers.md#private-deployment-runbook) and [managed startup](managed-startup.md). Use one bounded lease, a trusted existing cache and a blank project. Verify the lease identity before cleanup. Keep the cleanup path active through rendering and retrieval. Check the receipt even after a successful transfer.

| Measured stage | Seconds |
|---|---:|
| Engine restore reported by the worker | 437.48 |
| Editor startup reported by the controller | 43.53 |
| Request to ready, including setup and polling | 520.62 |
| Build the primitive set in the warm editor, 1,056 actors reported | 17.28 |

The first two rows fall inside the third. The worker ran Unreal 5.9.0 build 61469031 on Linux with a single RTX 4090. A long run of identical restoring messages initially looked like a stall. Two read-only checks showed the same 13,397,860,763 byte compressed layer in progress while disk use grew from 43 to 63 GiB. Restore finished without a restart. Disk growth alone cannot certify progress. Check the last completed layer, available space, failure marker and remaining lease together.

## Rehearsal recipe

1. On a qualified host, build a corridor from stock shapes. Vary viewpoints while keeping geometry, exposure, lighting and materials fixed. Frame a centre view and an oblique view. Save a separate Level Sequence for each path.
2. With [Movie Render Queue](https://dev.epicgames.com/documentation/en-us/unreal-engine/movie-render-pipeline-in-unreal-engine), sample 120 frames at 30 fps per view, 1280 × 720, two spatial samples and one temporal sample. This trial used 16 engine and 12 render warmup counts, motion blur and manual exposure. Check first and last frames for clipping and changes in brightness.
3. Encode the PNG sequence on the worker with H.264, CRF 17, fast preset and 4:2:0 pixel format. Verify byte count and hash during retrieval. Measure local round trip separately from the worker's render and encode timers. Include retrieval before estimating how many views fit the lease.
4. Shut down the worker after the last verified download. Mix narration and encode distribution copies locally. Keep a reservation until the billed interval covers the lease. A pre-existing cache can have separate storage charges.

## Capture and retrieval

All four local files contained 120 frames. The first and last frames showed different views without a cut. Times are seconds. The render request includes sequence creation. The next column includes that request plus encoding. The final column measures local dispatch through verified download, including polling.

| View | Render request | Through encode | Through download | Bytes |
|---|---:|---:|---:|---:|
| Centre | 12.40 | 14.62 | 25.77 | 2,416,865 |
| Right | 8.14 | 9.83 | 17.59 | 1,625,701 |
| Left | 7.78 | 9.61 | 16.89 | 1,739,959 |
| High | 7.89 | 9.16 | 18.83 | 2,021,417 |

The lease lasted 625.61 seconds through confirmed deletion. Readiness used 83 percent of that interval. At $0.89 per GPU hour plus the controller's allowance for 160 GB of temporary disk, the estimate was $0.159. This excludes the existing private cache and is an estimate pending billing. The four paths differ. These timings cannot isolate the effect of a warm renderer or predict the next host.

## Check the explanation at the moment it matters

**Recommendations from this edit.** A Blender 5.3 Cycles model worked well for introducing a physical object. Repeating a finished object while explaining several earlier designs obscured the change between them. Switch to a drawing that isolates the part that changed. Label illustrative models. Use the same positions and colours when comparing alternatives.

A single sheet of midpoints caught a result visible before its inputs and a table split that contradicted the narration. It could not prove when a missing value reappeared. For each explanation choose a phrase that changes the state. Extract decoded frames before the phrase, at the end of the phrase and after the next operation. Compare the displayed values with a hand calculation. Test the final compressed copy with sound muted and again with narration. A small caption can carry the only explanation of a change.

Keep the clean narration clips separate from finished mixes for loudness checks. A project scan that included both treated the normalised mixes as unusually loud scenes. Use [render QC](../../qc.md) on each actual upload. Measure the final bytes after adding audio and moving the MP4 index. One short sample cannot predict the size of the whole episode.

## What the compressed copies revealed

**Follow-up on the same production.** A second sheet from decoded video caught two faults that a midpoint review had missed. One narration clip finished the previous operation before introducing the next. The heading changed on the clip boundary while the highlight still followed the previous operation. Choose the active operation once from the spoken cue and use it for the heading, highlight and operands. Test the frames either side of each change. Separately, a numeric font drew a box for the middle dot in an empty cell. Include the empty state in a font proof at delivery size. The digits alone all looked correct.

The frame checker flagged stationary regions in three of four 960 × 540 copies. To triage a reported span, decode four frames per second at 480 × 270 in greyscale. Exclude headings, subtitles and progress indicators. For each pixel in the diagram, subtract its minimum value over the span from its maximum. Count pixels with a range above 35 on the 8 bit scale. One ten second warning contained over 7,500 such pixels in the central area. Four shorter spans had zero and corresponded to completed diagrams held for reading. This check can miss brief changes and can count compression noise. Inspect the action before dismissing a warning.

**Audio observation.** A sample limiter at 0.735 full scale before a 112 kbps AAC encode still left one decoded true peak at +0.17 dBTP. Rebuilding from the mix with 192 kHz oversampling, a lower ceiling, adjusted gain, 48 kHz output and 160 kbps AAC yielded −1.42 dBTP at −14.26 LUFS for that example. Several settings changed together. Neither the cause nor a universal limiter setting follows from this comparison. Measure the encoded stream after every audio change. Keep the approved picture with FFmpeg stream copy. Check stream durations again after compensating for limiter latency.

When automating the check, capture both standard output and standard error. Redirecting only standard output left an empty QC log even after a completed check. Wait for the process exit and inspect its report. An empty file is a poor completion signal.
