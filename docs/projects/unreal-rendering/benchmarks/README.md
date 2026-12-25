# Measuring delivery

Use the [HD example](../../../unreal/discoveries/hd-ranges.md) at 30 fps. Build a synthetic 300-frame edit with cuts to detail at 92, back to wide at 100 and to the final setup at 150, motion near cuts and a sync cue. Pin the source hashes, exact HD preset, display transform and sound. Run the [linear chart](../../../unreal/discoveries/linear-exr.md) separately at three exposures. Require all 90 channel checks within 0.002 plus 2 percent of target magnitude. Keep this threshold specific to the chart.

1. On the approved U2 reference host, begin with a chart and one setup. If they pass, repeat the edit twice cold and twice warm within the approved cap. Record incomplete evidence if limits prevent repeats. Record what was reset. Compare uninterrupted and handled ranges at every cut including adjacent motion. Freeze numerical image thresholds from the reference repeats before remote runs. Inspect flicker, exposure, ghosting and reflections visually. Require exact frame count and audio cue within one frame. Reject a visible seam even when metrics pass.
2. On each additional approved host start with the chart and one setup. Expand only on success. Compare matched serial and two-host runs. Include a recovery run separately. Repeat noisy results within approval or report insufficient evidence. Record cost and wall time through delivery and cleanup separately.
3. Save sanitised JSON per attempt and a comparison table. Include job hash, revision, engine, plugins, GPU, driver, region, cache state, worker count, stage and shader time, peak memory, warmup, queue, transfer, validation, encode, retry and idle time. Include quote source, UTC timestamp, currency, billing assumptions, charges, reserves and teardown evidence. Keep secrets, footage and raw logs private.

Divide all attributable costs including failures, startup, storage and transfer by unique accepted edit frames. Report zero-output attempts as costs with undefined unit price. Compare forecast error against settled totals when available. Model a two-hour cut at 24 fps as 172,800 frames. Weight measured shot classes by their actual share, include per-session setup and per-shot handles once, and show uncertainty. Require representative final-quality samples at the target cadence before quoting a film.

## Does concurrency pay?

Compare A (one RunPod worker), B (one eligible candidate worker) and C (two workers on that candidate). If only RunPod qualifies, B equals A and the comparison measures scaling alone. Match visual identity, GPU class where available, cache conditions and delivered frames. Record hardware differences. Require timestamps showing overlapping renders of distinct setups. Measure elapsed time from submission through validated delivery, including staging and assembly. Include teardown costs.

Report savings as 100 × (1 − cost C / cost A) percent and speedup as time A / time C. Repeat against B to isolate scaling. Compare cold against cold and warm against warm. Model how many repeated setups amortise startup within the lease. Validate the predicted crossover on a longer representative sequence if approved. If only speed improves, report the premium. If uncertainty obscures either improvement, leave the combined goal unproven.

## U1 offline exercise

Run from the root with the repository Python environment. No editor, account or network is required. The inputs below are hypothetical. See the [provider screen](providers.md) before choosing a candidate.

```sh
.venv/bin/python tools/unreal_benchmark.py plan examples/unreal-studio/shot-plan.json \
  --project examples/unreal-studio --provider example --hourly 1 \
  --staging 600 --seconds-per-frame 1 --ancillary 0.01 --summary
```

Omit `--summary` for JSON including the complete story mapping, worker assignments and cost breakdown. Inputs are USD per worker hour, staging seconds per worker, seconds per rendered frame and extra USD per worker for items such as disk and transfer. Include startup and shader preparation in staging. Run separately per candidate. The provider label has no effect on the recipe.

The example delivers 300 frames, pays for eight handles and eight unused wide frames, and renders 316. One worker takes 916 s at $0.264444. Two take 766 s at $0.441111. Both start together and each stops after its own queue. The largest setup goes to the least loaded worker first. This heuristic assumes identical workers, uniform frame times, linear billing and no failures. Time excludes assembly and cleanup. Use measured runs for release decisions.

The [recipe](../../../../examples/unreal-studio/shot-plan.json) is a design for a synthetic take. Only the project descriptor is in the repository. U2 built the map, cameras and cue on a private worker, with its own render identity. For a prepared project copy the reviewed `files` object from `tools/unreal_benchmark.py manifest --project PATH` into a private recipe. The planner compares the existing manifest scope including project config and plugin sources. It cannot inspect asset references, compiled plugins or external dependencies. Never refresh hashes automatically after a mismatch. Verify actual dependencies and history in the editor before dispatch. Frame `source` is the native sequence number. Frame `index` starts at zero within the returned range.

## U2 measured reference

See the [private worker procedure](reference.md), [results and comparison limits](../../../unreal/discoveries/runpod-reference.md) and [machine-readable timings](results/runpod-u2.json). Use the actual U2 render identity for comparisons. The U1 design hash alone describes a planning example.
