# Marketplace pilot, 17 December 2026

[Machine-readable results](results/marketplace-1080.json) extend the [first pilot](PILOT.md). The picture hash, compiled scene, image digest and reference frames match. One three-frame sample can establish compatibility. It cannot establish a typical cost, failure probability or reliable ordering across hosts.

## Conditions

* Public Christmas fireside, frames 49, 181 and 334, 1920 by 1080, 64 samples, Cycles, fixed seed and OpenImageDenoise. Same Blender 5.3.0 build. Tests ran sequentially, with one desktop RTX 4090 requested per attempt.
* No API keys on the worker. The existing pinned image contains Python and certifi. A controller issued ten-minute, object-specific R2 grants. The worker checked the SHA256 of a single bundle containing the public test scene, worker source and requests. It returned each RGB8 PNG with its checksum in a separate padded 3 MiB object. The controller checked frame identity, dimensions, format, full decode, digest, RGB SSIM and channel error against the local CPU reference. See the [protocol](README.md).
* Single-use commands had no public network listener. The controller and a separate local watchdog managed teardown. Local watchdogs share the same machine and network. Do not rely on this test arrangement for unattended jobs.
* Timing starts at the controller's allocation intent and includes readiness, render, uploads, polling and deletion confirmation. Initial local preparation, R2 staging, later image comparisons and operator gaps between attempts are outside those intervals. Worker-reported numbers are untrusted observations. Peak process memory is separate from GPU memory. Full peak VRAM was not captured.
* Prices are USD. Allocate $0.000145 per attempt for [R2 Standard](https://developers.cloudflare.com/r2/pricing/) assuming 20 Class A and 150 Class B requests and $0.000001 storage before free allowances. This is a conservative working estimate, not itemised billing. The original Secure and Modal trials used other transports.

## Vast.ai

One verified on-demand offer, 30 GB disk, 450 W limit, driver 580.196.07. The host advertised reliability of 0.9953337. Quote $0.404444/hour including the requested disk. The first valid delivery arrived after 46.315 seconds. The final one arrived after 63.95 seconds and the controller confirmed deletion after 69.975 seconds. Worker render times were 7.188, 6.470 and 6.451 seconds. The worker reported an OptiX device and Blender compute context on every frame. All three passed, with minimum SSIM 0.999938 and a maximum one-level difference from the Modal images.

The estimate uses 70 seconds of the quoted rate and 0.003 GB down plus 0.020 GB up at the host's listed rates. The allowance includes repeated transfers. Image-pull metering is unknown. A matching [charges](https://docs.vast.ai/api-reference/billing/show-charges) snapshot initially showed zero. Treat this as unsettled. Recheck before making a cost claim.

The first staging deletion was followed by four late objects even though the instance had disappeared from inventory. No second delivery was published. A follow-up sweep removed all four objects. Production cleanup should retain tombstones through grant expiry, then sweep and confirm again. Do not infer the cause of the writes from inventory alone.

## SaladCloud

A custom 30,000,000,000-byte storage request passed discovery but failed creation with HTTP 400. The live preflight now uses the successful request shape of 2 vCPU, 16384 MiB, default disk and medium priority. No CPU fallback. A single replica executed the command directly without a queue, so no queue retry or scaling claims follow from this test.

The first accepted group reached running state after 118.51 seconds, then Blender exited before the worker returned its device. Despite requesting a restart policy of never, the system logs recorded two running events. The controller stopped and deleted the group. The failure receipt alone cannot establish the root cause.

The next group used the same pinned image and scene. The bootstrap included the WSL library directory and tried CUDA if selecting OptiX raised a device error. The successful worker selected CUDA, reported driver 621.24 and a 450 W limit, and saw a Blender GPU context on every frame. This proves CUDA feasibility on one node. OptiX support remains unverified. First running event at 167.43 seconds. Three valid deliveries at 175.99, 179.77 and 186.94 seconds, deletion confirmed at 193.76 seconds. Individual renders took 4.616, 4.562 and 4.488 seconds.

At $0.347/hour, [SaladCloud bills running time](https://docs.salad.com/container-engine/explanation/billing-pricing/billing). Estimate conservatively from the first running event to the group stop event for the failure, or through confirmed teardown for success. This includes possible gaps between starts. Round up to 23 and 27 seconds, respectively. Neither elapsed deployment time nor reported availability predicts the bill on its own.

## Comparison

| Service | Successful attempt seconds | All attempt seconds | Valid frames | Estimated USD | USD per valid frame |
|---|---:|---:|---:|---:|---:|
| Vast.ai OptiX | 69.975 | 69.975 | 3 | 0.008181 | 0.002727 |
| SaladCloud CUDA | 193.758 | 347.094 | 3 | 0.005254 | 0.001751 |

All six frames passed the same provisional numeric gate. Side-by-side inspection showed consistent subjects, lighting and framing at contact-sheet scale. Differences reached 18 RGB levels at isolated pixels. These stills do not establish temporal consistency.

**Keep both candidates.** Vast delivered sooner. Salad had the lower estimated cost per valid frame even including the failed startup. Both estimates beat the earlier Secure pilot ($0.006901 per frame), subject to pending bills and different transports. Do not rank hosts or attribute render speed to backend choice from this sample. Compare matched backends on repeated cold starts and the 30-frame cohort before enabling automatic selection. Keep the separate finalist allowance intact until that experiment.

## Replay

From the repository root, recompute unique-frame economics offline. Check the original [pilot](PILOT.md) for the frozen fixture and the [benchmark protocol](README.md) for tolerances.

```sh
PYTHONPATH=tools uv run python - <<'PY'
import json
from pathlib import Path
from blender_benchmark import economics
base = Path("docs/projects/cloud-rendering/benchmarks/results")
report = json.loads((base / "marketplace-1080.json").read_text())
reference = json.loads((base / report["reference"]).read_text())
assert report["picture_hash"] == reference["picture_hash"]
print(json.dumps(economics(report["runs"]), indent=2))
PY
```

Paid trials used isolated controllers with separate permission checks. There is no public marketplace submission command. Public metadata excludes account, machine, instance, object and project identifiers. Preserve local receipts privately for settlement.
