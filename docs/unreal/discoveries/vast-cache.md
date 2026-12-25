# Can a private editor cache make Vast economical?

> **Status.** Unreal is still untested on Vast. The [19 December review](rain-providers.md) has later prices and found the same missing stop time.

18 December 2026 UTC, U7 on 944a644 plus the example helpers in this change. Mac controller, Python 3.12. **Blocked before rental.** The extra USD 5 covers a nominal trial. I could not verify independent shutdown within the authorised window on any shortlisted host. No private transfer, GPU probe, endpoint or volume creation. No Vast cold or warm render measurement. Keep the [RunPod Secure reference](concurrent-delivery.md).

## Why a cheap offer failed

The [studio runbook](../providers.md) requires independent provider shutdown even for the public graphics probe. The [create schema](https://docs.vast.ai/api-reference/instances/create-instance) exposes cancellation for unavailable offers. I found no renter deadline equivalent to stopAt. The [rental end](https://docs.vast.ai/guides/reference/faq/instances) comes from the offer. A process timeout, [instance key](https://docs.vast.ai/guides/instances/docker-environment) or laptop watchdog cannot cover a stalled boot combined with loss of controller connectivity. A [serverless inactivity timeout](https://docs.vast.ai/guides/serverless/workergroup-parameters) permits scaling down. It cannot guarantee teardown of a busy worker, and [inactive storage can still bill](https://docs.vast.ai/guides/pricing).

[Scheduled jobs](https://docs.vast.ai/cli/reference/show-scheduled-jobs) list existing schedules. The documented [creation flow](https://docs.vast.ai/guides/instances/storage/cloud-backups) schedules file copies. I found no scheduled destruction action there. [Credit exhaustion](https://docs.vast.ai/guides/instances/pricing) affects the account, can trigger replenishment and does not guarantee deletion by a specific time even without replenishment. No account settings changed.

At 22:54 a raw API duration filter of at most 3600 returned a 4090 whose end date was 10 November, already past. Require positive remaining time and compare absolute end dates against UTC. At 22:56 the following read-only [offer searches](https://docs.vast.ai/api-reference/search/search-offers) returned six verified datacenter 4090 offers and 75 single GPU offers with at least 23000 MB VRAM, each with 160 GB disk requested. Shortest positive windows were 2,475,220 and 320,673 seconds respectively. Both explicit 900 to 3600 s searches returned zero. Capped samples, no capacity guarantee.

```sh
.venv/bin/python examples/unreal-studio/vast_window.py --live-catalog
.venv/bin/python examples/unreal-studio/vast_window.py --live-catalog --any-24gb
```

These use the existing private Vast catalogue configuration. A future short contract would only bound compute. Require enough time for staging, validation and cleanup, then verify the effective expiry in the actual contract. [Destroy the instance](https://docs.vast.ai/api-reference/instances/destroy-instance) before [deleting the volume](https://docs.vast.ai/guides/instances/storage/volumes). Check both inventories, revoke temporary access and reconcile traffic, storage and compute. Bound residual disk obligations separately.

## Rights and graphics

[Vast Secure Cloud](https://vast.ai/compliance) vets facilities and requires partner agreements. Individual certifications vary. Keep Epic's [Linear Product exception](https://www.unrealengine.com/eula/unrealengine) separate from rights to share editor binaries. Epic includes making a copy available to another entity or exposing functionality over a network in its distribution definition. Confirm that the actual terms accepted by the operator cover the intended hosting arrangement before granting access. Restrict use to the existing authorised operator, original synthetic take and [pinned build](epic-images.md). Confirm the exact processor, region, administrator access, cache retention and deletion terms before releasing plaintext. No evidence that this operator's existing private RunPod mount is available on Vast. A local Docker metadata request for the pinned manifest received HTTP 401 on anonymous access. Never put registry or account credentials on a rental. No new terms accepted.

After the expiry issue is resolved, start with no private inputs. Check [graphics capability](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html), device identity, memory, ICD, libEGL and executable scratch. Require two matching [offscreen draws and local pixel checks](runpod-vulkan.md). Catalogue driver versions alone cannot pass. Only then enable a scoped, approved transfer. Require a clean UE 5.9.0 build 61469031 restore, chart, cold and warm repeats, unchanged U2 render identity, native frames, seams, sound, [U4 recovery](second-host.md) and verified deletion. Match return method and charge for cache fill, failed starts, retention, validation and cleanup.

## Transfer experiment

Three archived private Secure startup logs agreed on the eight compressed editor layer sizes. Deduplicate repeated progress lines by blob number 17 through 24. In order the byte counts were 78,201,615, 5,052,371,984, 673,656,839, 1,606,983,650, 765,876,976, 13,397,860,863, 1,509,116,182 and 1,728,948,429. With the 6,638 byte pinned manifest, this is 24,813,023,176 bytes. Skipping unrelated blobs saves 412,244,990 bytes or 1.63 percent of the full cache. Do not trim plugins or alter engine identity.

The [local cache exercise](../../../examples/unreal-studio/README.md#reuse-the-editor-layers) verifies existing layers at the destination, streams missing objects and publishes the manifest last. Synthetic tests confirmed zero layer copies on a warm hit and only the final layer plus manifest after a damaged last source object was corrected. Reads still cost time. Run verification beside the destination to avoid reading the entire cache back over a paid link. No remote transfer adapter or real cache copy was tested.

Prefer disposable disk and a warm editor for one lease. A [local volume](https://docs.vast.ai/guides/instances/storage/volumes) persists only on the same physical machine. Reserve 32 GB separately if testing reuse across leases. Recheck availability on that machine before relying on the cache. Destroying a worker alone leaves the volume charge. Using the Hungarian offer's avail_vol_dph as USD per GB hour would cost about USD 0.213 per day, erasing a USD 0.969 ingress saving in about 4.5 days. Confirm units and quote before use.

## Price sensitivity at equal runtime

At 22:52 the [U6 search](provider-eligibility.md) with the datacenter filter returned five distinct 4090 machines with volume offers. The model uses decimal GB, listed dph_total including 160 GB disk and both traffic rates. Cold applies the [U4 model](concurrent-delivery.md) of 1644.62 s with a 534,149,120 byte native return, plus one editor fill. Warm applies U5 serial 206.47 s with a 23,707,828 byte cached return and a resident editor. Multiply seconds by hourly rate over 3600 and add each direction's GB times its rate. Do not infer a speedup. Additional transfer time, protocol overhead, base image, packages, retries, source staging and retention are excluded.

| Site | USD/h | Down USD/GB | Up USD/GB | Cold USD | Warm USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Secure reference, existing cache | 0.91381 | | | 0.41746 | 0.05241 |
| Hungary | 0.717185 | 0.0390625 | 0.0533333 | 1.32539 | 0.04240 |
| Hungary | 0.740741 | 0.0390625 | 0.0390625 | 1.32852 | 0.04341 |
| Maryland | 0.874074 | 0.0325521 | 0.0325521 | 1.22441 | 0.05090 |
| Maryland | 0.927407 | 0.0325521 | 0.0325521 | 1.24878 | 0.05396 |
| Maryland | 0.974074 | 0.0325521 | 0.0325521 | 1.27010 | 0.05664 |

Even at the best modeled warm rate, offsetting editor ingress alone takes about 97 identical edits. At most 17 fit in an hour before startup. A long run would need repeated restores and its own evidence.

## Other providers and receipts

At 22:52 [Community](https://docs.runpod.io/api-reference-v2/catalog/get-a-gpu-type) returned NONE at USD 0.34 and no sites. Secure reported HIGH at USD 0.89 and eight rows. [SaladCloud](https://docs.salad.com/container-engine/explanation/core-concepts/overview) returned 305 low and 346 medium slots at USD 0.253 and 0.347 for the U6 shape. Consumer WSL2 placement, ephemeral cache, graphics and shutdown remain unresolved. RunPod and Vast instance lists, Vast volumes and Salad groups were empty.

Run the [U6 verification commands](provider-eligibility.md#accounting-and-verification). 229 Unreal passes, two skips for live Stage and GNU tar, 73 Blender passes. U5 now reports USD 0.319931 and 0.284644 over 1264.141 and 1121.405 billed seconds. Combined USD 0.604575 versus USD 0.606375 estimated, about 0.30 percent high. Four posted Pod charges total USD 1.426817 excluding ancillary costs. Preserve historical reservations and the USD 0.50 allowance. U7 used none of its additional USD 5.
