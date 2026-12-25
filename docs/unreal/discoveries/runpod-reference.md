# A private Linux reference for three camera setups

> **Final charge.** The trial posted USD 0.305750.

18 December 2026. U2 on 7f6dbe7 plus the worker files pinned in the [measurement record](../../projects/unreal-rendering/benchmarks/results/runpod-u2.json). [Reproduction and teardown](../../projects/unreal-rendering/benchmarks/reference.md). One supervised RunPod Secure lease in EUR-IS-2, Ubuntu amd64, offscreen Vulkan, one 24 GB RTX 4090, 450 W limit, driver 595.112.07, private Unreal 5.9.0 build 61469031. Results apply to this primitive scene only.

## Experiment

Can two fresh restores reproduce a short edit and can we trim a camera insert safely? Run at 1920 by 1080, 30 fps. Use four spatial samples, one temporal sample, anti-aliasing off, fixed exposure at zero stops, standard HD PNG output and the existing camera colour overrides. The editor uses default warmup settings. The U1 design contains illustrative sampling, seed and warmup fields. Only its cuts, offsets, bounds and handles drove the edit. The measured identity includes the saved take, actual preset, Arc bindings and source hashes. This is a separate identity from the dry run.

The [linear chart](linear-exr.md) passed 90 patch checks at three exposures over nine EXRs. Middle grey on the first frame of each exposure was about 0.0903, 0.1801 and 0.3606. The 150-frame pilot showed a lit cylinder turning in view with a moving highlight. Save the map and all three camera arcs, stop the editor, verify the 20-file snapshot, then restore to a fresh writable project for each cold run. Each warm run reused its preceding editor. Both cycles shared the engine, machine, disk and shader caches. The extra full run followed warm 1.

| Run | Source frames | MRQ seconds | Through local movie QC in seconds |
| --- | ---: | ---: | ---: |
| Cold 1 | 316 | 33.18 | 97.11 |
| Warm 1 | 316 | 31.94 | 72.08 |
| Full ranges | 450 | 44.83 | 86.94 |
| Cold 2 | 316 | 33.35 | 95.96 |
| Warm 2 | 316 | 32.26 | 71.45 |

The last column sums project restore and editor launch when applicable, queue work, setup previews, packing, validation, assembly and decode on the worker. It excludes initial provisioning, comparison analysis, operator waits, return transfer and cleanup. The single full comparison took 12.89 seconds more queue time than warm 1. This measures trimming only. No parallel speedup was tested.

## Quality gate for U4

Every movie decoded to 300 frames. The largest three transitions in 320 by 180 previews fell at frames 92, 100 and 150. The corresponding audio cues began at 92.00125, 100.00125 and 150.00125 frames. Inspection around all three cuts showed the intended close view, return and final view without an apparent flash or ghost. Retain the wide gap and the detail range [86, 102). The selected insert is [92, 100).

For each selected PNG, compare absolute RGB differences to cold 1 in eight-bit code values. Across the four comparisons the worst whole-frame mean was 0.000154. In six-frame windows around each cut it was at most 0.000093. The maximum isolated channel error reached 120. On warm 1 frame 203 only eight pixels exceeded eight levels. Pixel equality would reject this same-host repeat.

For this fixture, require a mean of at most 0.001 per frame and a maximum channel difference of 128, including cut windows. These provisional limits allow modest repeat variation and flag a materially larger isolated excursion for investigation. Require exact mapping, 300 frames, cue error at most one frame, all chart checks and visual inspection for exposure, reflections, flicker and ghosting. Reject visible seams even within thresholds. Keep each continuous setup intact. History-dependent simulations, other presets and arbitrary frame splits remain on one machine until separately validated.

## Cost and failure observations

The 160 GB disposable worker became ready in 443.48 seconds including 358.17 seconds restoring the pinned engine and 30.70 seconds starting the first editor. GPU memory sampled roughly every three seconds peaked at 1,999 MiB. The container memory peak including filesystem cache was about 91.6 GiB. This cannot establish a minimum RAM requirement.

The full trial took 1,208.83 seconds through confirmed deletion. At the $0.89 hourly quote plus a conservative $0.02381 hourly disk allowance the estimate was $0.306845 or $0.001023 per unique delivered frame. This includes the chart, pilot, all repeats, transfer delays and idle time. Counting the repeated frames as new output would understate the cost. The $0.91381 reservation was a one-hour cap. Billing was pending at teardown. Existing cache costs and [global volume requests](https://docs.runpod.io/storage/globalvolume/overview) remain unallocated. See [Pod pricing](https://docs.runpod.io/pods/pricing). A single short test cannot price a feature.

Parallel exec downloads returned HTTP 429. Retried snapshot reads serially. The 534,149,120 byte private frame archive transferred in roughly nine minutes overlapping repeat renders, with a second bounded reader and a resumed gap of ten chunks. Checked the archive hash and all frame hashes before teardown. The checked-in client uses simpler resumable per-file reads with backoff. Do not compare its transfer time directly to the archive measurement. Investigate faster private delivery before multiplying workers.

The interactive status check failed once the original editor exited. Verified the exact lease using the Pod API, terminated it, confirmed the studio list was empty and received 404 on direct lookup. Reference leases now use provider status after the editor exits. This follow-up has offline regression coverage. Raw logs, sequence IDs, snapshots, receipts and media remain private.
