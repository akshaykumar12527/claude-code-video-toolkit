# Marketplace finalists, 17 December 2026

[Results and per-frame data](results/finalists-1080.json) extend the [pilot](MARKETPLACE.md). The two marketplace providers could both run CUDA on the same GPU model. The pilot used different backends. RunPod and Modal have no matched 30-frame measurements here.

## Trials

**SaladCloud had the lower estimated cost per valid delivery. Vast.ai had the shorter median complete run.** Both merit further evaluation. Keep automatic selection off until settlement and recovery tests. Two full runs each cannot establish reliable speed or cost rankings. The same model produced nearly twofold variation in median frame time.

| Provider | Full trials | Valid deliveries | All attempts, seconds | Median full trial, seconds | Model USD | Model USD per valid delivery |
|---|---:|---:|---:|---:|---:|---:|
| Vast.ai | 2 of 3 | 60 | 631.467 | 298.797 | 0.082637 | 0.001377 |
| SaladCloud | 2 of 3 | 80 | 942.127 | 385.464 | 0.059922 | 0.000749 |

The quote model gives a 46% lower cost per valid delivery on SaladCloud. Taking only full trials as a sensitivity check gives $0.000792 on Salad and $0.001254 on Vast, a 37% difference. The primary metric includes failed work. The sample comprises 30 distinct frame numbers rendered repeatedly. It does not measure a complete 348-frame animation or production reliability.

| Attempt | Provider | Valid | First delivery | Median render | Total upload | Elapsed | Model USD |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Vast | 0 | n/a | n/a | n/a | 33.873 | 0.007384 |
| 2 | Salad | 20 | 58.281 | 4.42 | unknown | 171.200 | 0.012391 |
| 3 | Vast | 30 | 51.811 | 4.33 | 57.66 | 245.164 | 0.029324 |
| 4 | Salad | 30 | 195.376 | 7.60 | 25.47 | 469.961 | 0.028681 |
| 5 | Vast | 30 | 42.690 | 8.47 | 50.38 | 352.430 | 0.045929 |
| 6 | Salad | 30 | 126.203 | 4.53 | 32.70 | 300.966 | 0.018850 |

Trials alternated by provider. Each started with a new allocation and Blender process, one GPU at a time. Vast attempts 1 and 5 advertised identical host specifications, driver, reliability and transfer prices. They may share hardware. Fresh allocations do not guarantee independent hosts or cold image caches. Times in seconds run from allocation intent through confirmed removal, including polling. Initial staging and quoting, later image comparisons and operator gaps are outside that interval. First delivery includes controller download and PNG validation. Render is the median worker time per delivered frame. Uploads ran synchronously between renders. Worker measurements are untrusted observations.

* I started the first Vast allocation while local checks were still running. The scene animates exposure during the opening fade. The constant expectation in the pilot would have rejected frames 1 and 45. I cancelled the allocation, confirmed deletion and charged it to this experiment. This was a controller preparation error.
* The remaining attempts used the resolved exposures and passed local Blender preflight for all 30 requests. The first Salad run reported an SSL error during upload after 20 deliveries. All 20 counted. Timing details sent only at successful worker shutdown are unavailable for this run.
* Subsequent workers allowed up to two retries of a transient upload error with the same conditional PUT. Certificate verification stayed enabled. This transport change limits reliability comparisons across repetitions. Every start used a fresh temporary prefix. No trial resumed an earlier trial.

## Picture and checks

Use the [30 public fireside frames](README.md) in ascending order. Blender 5.3.0, build 02f0899d78e3, single persistent process, RTX 4090, Cycles CUDA, 1920 by 1080, 64 samples, seed zero, OpenImageDenoise and RGB8 PNG. The JSON records the compiled file, image digest, full picture settings and exposure exceptions. The pilot base picture hash alone cannot identify the resolved requests. The offline test rebuilds the exact sorted compact request JSON and verifies its SHA256. The trial overrides live outside the general job format. Do not reuse the results in production caches.

Each frame had to pass numbering, checksum, full decode and dimension checks. Compare to local Apple M4 Metal renders with RGB SSIM at least 0.999 and mean absolute error at most one level per channel. The three pilot frames also passed Metal against CPU with minimum SSIM 0.999972. All 140 deliveries passed. Minimum SSIM was 0.999646. The worst mean channel error was below 0.046, though individual differences reached 27 levels. Inspection of the contact sheet and worst-scoring frame 265 crop showed no obvious mismatch. Across cloud repeats the maximum absolute difference against attempt 3 was one level. Sparse samples cannot rule out temporal flicker. All deliveries had a reported Blender GPU context. Peak process RSS is available, peak VRAM is unknown.

## Cost model

* Each attempt reserved $0.90. All six reservations total $5.40 under the separate $6 limit. Grants lasted ten minutes. The controller stopped polling after 555 seconds at most, with an independent local watchdog at 575 seconds. Both depend on local network access. No new allowance follows from unused funds.
* Use the contemporaneous USD quotes in the JSON. For [Vast.ai](https://docs.vast.ai/guides/instances/pricing) round elapsed time up to seconds including the requested 30 GB disk. Allocate 0.003 GB down and 0.200 GB up at the quoted host rates per attempt, even for the cancellation. This allows for repeated 3 MiB padded transfers. Image pull metering is unknown. At 12:55 UTC the [charges API](https://docs.vast.ai/api-reference/billing/show-charges) reported $0.093 across the three instances, up from $0.074 at 12:50. These snapshots are unsettled. Replacing the Vast compute and transfer estimates with the later provider figure and adding R2 gives $0.094896 or $0.001582 per valid Vast delivery. Combined with the Salad estimate this gives $0.154818 for the stage, versus $0.142559 using quotes throughout. Verify final invoices before using either model for forecasts.
* For [SaladCloud](https://docs.salad.com/container-engine/explanation/billing-pricing/billing), medium priority at $0.347/hour includes two vCPUs and 16384 MiB RAM. Use the first running event through confirmed deletion rounded up to seconds, excluding initial allocation and download. This may include idle or teardown time.
* Allocate $0.000632 per attempt for [R2 Standard](https://developers.cloudflare.com/r2/pricing/) using 100 Class A and 500 Class B operations plus $0.000002 storage before free allowances. This is a marginal estimate. Actual request counts, monthly rounding, final invoices, tax and local reference costs are outside the model.

## Replay without cloud access

From the repository root run the following command. Each provider and repetition pair defines an independent trial. Charge every attempt, counting each passing frame once within that trial. For retries keep the same repetition number. The default single-trial mode would collapse all repeats of each frame.

```sh
PYTHONPATH=tools uv run --offline --no-sync python - <<'PY'
import json
from pathlib import Path
from blender_benchmark import economics
path = Path("docs/projects/cloud-rendering/benchmarks/results/finalists-1080.json")
print(json.dumps(economics(json.loads(path.read_text())["runs"], repeated=True), indent=2))
PY
```

Only sanitised measurements are published. Raw receipts, grants, worker scripts and local images stay private. The offline replay does not rent hardware.
