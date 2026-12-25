# Supervised Salad submission

On 18 December 2026 the merged controller at 9702797 ran a single public Fireside job through [batch submit](../OPERATIONS.md#submit-one-supervised-public-worker). All three requested 1920 × 1080 frames passed the output and reference checks on the first attempt. The [machine-readable record](results/supervised-salad.json) includes the image and scene hashes, quote time, timings, checksums and pixel comparisons.

## Timing and exposure

The CLI took 121.003 seconds from invocation to the completed job event. The controller's job clock measured 112.951 seconds from reservation. The worker reservation stayed open for 112.289 seconds through confirmed closure. These intervals overlap.

| Phase | Seconds |
| --- | ---: |
| CLI start through first lease, including account checks, staging and startup | 73.705 |
| Frame 49, lease through accepted delivery | 8.771 |
| Frame 181 | 8.663 |
| Frame 334 | 8.421 |
| Cleanup request through confirmed closure | 19.999 |

The remaining time includes controller transitions and final verification. Startup through first lease and teardown alone took 77.4% of the CLI interval. Avoid extrapolating the three-frame average to a long animation. Consult [matched trials](FINALISTS.md) for comparative evidence.

The live [Salad GPU class](../research/saladcloud.md) quote for the medium RTX 4090 class was USD 0.347 per hour. The availability check reported 50 eligible slots. The quote model charges the entire reservation through teardown. This gives USD 0.0108234 estimated compute or USD 0.0036078 per accepted frame. There were zero retries and zero failed allocations. Actual attributable cost per completed frame remains unknown. Transfer, storage, request charges, tax and provider billing boundaries are unresolved.

The approved trial limit was USD 1 within the existing USD 10 Salad ceiling. The hold was USD 0.12 for 600 seconds at a capped USD 0.36 per hour plus USD 0.06 for ancillary costs. The ledger retained USD 8.270068 including all earlier commitments. No additional rental followed.

## Output checks

Blender 5.3.0 build 02f0899d78e3 ran the public scene at 64 Cycles samples with CUDA. The pinned image, scene and picture hashes match the [ten-worker trial](results/scale-ten.json). Frame requests also matched the M4 Metal reference settings for each tested frame. The broader scene metadata contains exposure overrides for frames 1 and 45, outside this selection. The reference checks used the toolkit's RGB8 comparison after full decode and checksum validation.

| Frame | Metal RGB SSIM | Largest channel mean absolute error, 8-bit levels | Earlier Salad RGB SSIM |
| ---: | ---: | ---: | ---: |
| 49 | 0.999984 | 0.002066 | 1.000000 |
| 181 | 0.999956 | 0.005962 | 1.000000 |
| 334 | 0.999938 | 0.005212 | 0.999999 |

Each Metal comparison exceeded 0.999 SSIM and stayed below one level of mean absolute error per channel. All three PNG hashes differed from the earlier Salad outputs. The largest decoded difference against those outputs was one level. Keep per-frame validation and a numerical tolerance across hosts.

## Recovery evidence

A fresh administrative read from the independent receiver matched both the reservation and the creation receipt. A separate inventory lookup saw exactly one matching group. The controller finished normally and confirmed teardown. The checkpoint audit then found no visible group. Both account members independently listed an empty project. The receiver evidence was archived privately and its slot disabled.

This run did not interrupt the primary, exercise the hosted queue or perform independent deletion. It cannot establish fleet safety, final settlement or general release readiness. Worker power, driver, peak memory and separate load, transfer and render timers were unavailable. Keep this sample out of automatic prediction.

After grant expiry the scoped recovery command verified six absent targets with zero pending, cleanup or I/O errors. The isolated project contained just the public scene. Both provider journals identified a single owner. After matching its size, metadata and downloaded SHA256 to the local file, the operator removed that object. Two complete prefix listings five seconds apart were empty. This check covers the unique trial prefix only.
