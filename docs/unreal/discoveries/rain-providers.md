# U11 provider review for Rain Check

19 December 2026 UTC on ac24028 with the offline verifier in this change. Retain RunPod Secure. All three alternatives failed a prerequisite. U11 spent USD 0, transferred no private assets and created no grants or resources. No matched alternative render, speedup or portability claim. At the inventory checks RunPod listed zero Pods and the U10 ID returned 404. Vast showed no active instances or volumes. Salad showed no active groups in the configured project and zero used replicas. U10 charges had not posted.

## What was measured

[Rain Check](rain-check.md) ran on a Secure RTX 4090 in EUR-IS-2, Vulkan build 61469031. The check compared local files with the original private studio archive inventory. The native archive contained 122 files totalling 11,133,499 bytes compressed to 1,702,409 bytes. The Stage plugin configuration matched, the map and all seven sequence assets were present and their creation order agreed with the private mapping. Verified the three delivered movie hashes and counted 150 decoded frames at 30 fps in each of the seven source clips. Six HD clips totalled 62,822,686 bytes and the UHD clip added 20,368,368. The check does not load a map or prove that it restores in a new editor.

Use the private archive path from the U10 handoff. Only use --show-digest for private records. The example uses the cheapest hourly quote and decimal GB.

```bash
.venv/bin/python examples/unreal-studio/rain_cost.py projects/unreal-studio/u10 \
  --archive "$ARCHIVE" --seconds 2443.39 --vast 0.717185185185 0.0390625 0.0533333333333
.venv/bin/python examples/unreal-studio/vast_window.py --live-catalog
.venv/bin/python examples/unreal-studio/vast_window.py --live-catalog --any-24gb
```

## Vast Secure

At 11.17 UTC the [offer search](https://docs.vast.ai/api-reference/search/search-offers) returned seven verified single 4090 datacenter offers and 74 single GPU offers with at least 23000 MB VRAM, requesting 160 GB disk. The shortest positive intervals to end_date were about 1,157,705 and 276,197 seconds. Neither search found an offer with 900 to 3600 seconds remaining. Both explicit duration queries also returned zero. These capped samples may change.

The [create request](https://docs.vast.ai/api-reference/instances/create-instance) documents cancellation on immediate unavailability. I could not verify a renter controlled one hour deadline. [Offer duration](https://docs.vast.ai/guides/instances/choosing/find-and-rent) is a host limit. [Credit exhaustion](https://docs.vast.ai/guides/reference/faq/billing) can leave storage billing. [Serverless](https://docs.vast.ai/guides/serverless/pricing) can bill loading and replacement workers. None demonstrated bounded teardown through stalled startup and loss of the controller. Reopen with an independently enforced deadline and bounded residual storage. Confirm the effective contract and [individual site controls](https://vast.ai/compliance) before use.

A second search ordered by dph_total with reliability at least 0.99 found six distinct datacenter 4090 machines with local volume offers. The cheapest hourly quote and cheapest first fill came from different locations. Repeat with the following offer search body and check avail_vol_ask_id on each returned row. The listed hourly prices use dph_total with 160 GB allocated. Persistent volumes are separate.

```json
{
  "verified": {"eq": true}, "datacenter": {"eq": true},
  "rentable": {"eq": true}, "rented": {"eq": false},
  "gpu_name": {"eq": "RTX 4090"}, "num_gpus": {"eq": 1},
  "reliability": {"gte": 0.99}, "disk_space": {"gte": 160},
  "allocated_storage": 160, "order": [["dph_total", "asc"]],
  "type": "on-demand", "limit": 100
}
```

| Site | USD per hour | Down / up USD per GB assumed | First run USD | Cached run USD | Runs to beat Secure |
| --- | ---: | --- | ---: | ---: | ---: |
| Secure existing cache | 0.91381 | No additional traffic modelled | 0.6202 | 0.6202 | Reference |
| Hungary | 0.717185 | 0.0390625 / 0.0533333 | 1.4605 | 0.4913 | 8 |
| Maryland | 0.874074 | 0.0325521 / 0.0325521 | 1.4037 | 0.5960 | 34 |

Hold runtime at U10's 2443.39 seconds including authoring. Multiply by hourly price over 3600. For Vast add the native project inbound and seven encoded camera clips outbound each run. Add the [24,813,023,176 byte engine fill](vast-cache.md) once. Divide fill cost by positive per-run savings and take the first integer strictly above the ratio. This sensitivity model assumes reuse on the same physical Vast host. It excludes ongoing cache storage costs on both providers. Excludes cache transfer time, package downloads, protocol overhead, source egress, additional previews, failures and recurring disk charges. Verify traffic units at requote. The model favours reuse. Two of six hourly offers already exceeded Secure before traffic.

For a narrower comparison use 1220.25 seconds from observed startup plus seven final jobs including encoding and retrieval. This omits scene restore and teardown. At equal duration Secure models at USD 0.3097 and Hungary at USD 1.2169 first or USD 0.2476 cached. That takes 16 runs to beat Secure before retention. Neither scenario is a timed Vast trial.

## RunPod Community

The [GPU catalogue](https://docs.runpod.io/api-reference-v2/catalog/get-a-gpu-type) returned NONE for the 3090 and 4090 at USD 0.22 and 0.34 per GPU hour. The 5090 returned LOW at USD 0.69. None returned Community sites. Secure 4090 returned HIGH at USD 0.89 with eight sites. These were snapshots of on-demand inventory.

As a cross-check, GET catalog/datacenters with include=GPU_AVAILABILITY and each cloud value returned 36 sites and identical sets of 14 available model and site pairs across those GPUs. Site records lacked a cloud field. Do not infer Community placement from these results. [RunPod terms](https://www.runpod.io/legal/terms-of-service) describe peer hosts, and [organization accounts](https://docs.runpod.io/get-started) are restricted to Secure. No account type inferred. Reopen with eligible account, confirmed private site, administrator and retention controls and enforceable placement before mount. Do not weaken the existing Secure worker check.

## SaladCloud

At 11.17 UTC the [availability query](https://docs.salad.com/reference/saladcloud-api/organizations/get-gpu-availability) for one 4090 with four CPUs, 30720 MiB RAM and 160 GiB storage reported 324 low, 356 medium and 369 high. The GPU class prices were USD 0.253, 0.347 and 0.440 per hour respectively. Availability is an estimate. Only community classes appeared in the configured organization.

The documented [Windows and WSL2 environment](https://docs.salad.com/container-engine/explanation/core-concepts/overview) still matches the [U8 graphics failure](salad-vulkan.md). Debian exposed CPU Vulkan only. Mesa Dozen could not load libd3d12.so on two nodes. No supported change establishing hardware Vulkan was identified. Repeat the public draw on a supported adapter and a replacement node before considering private inputs. Recheck storage lifetime, deletion, host access and scheduled shutdown. [Salad Dedicated](https://salad.com/dedicated/) offers reserved hardware and a private GPU class by quote with monthly or longer contracts. It warrants a separate graphics and contract review if provisioned. No agreement or private class was available here.

## Conditions for a live comparison

A new GPU budget alone cannot clear these blockers. Require explicit trial and transfer authority, [Epic rights](https://www.unrealengine.com/eula/unrealengine) for the actual operator and deployment, plugin and artwork clearance, individual site approval, independent expiry and a verified public Vulkan draw. Rendered film rights alone do not establish permission to share the editor or private project. Keep credentials and font files off workers.

After eligibility, verify the pinned build and archive, run a clean restore and repeat with the same warm editor. Match the six HD sequences and native UHD take with eight spatial samples, original focus, 30 fps, return encoding and local finish. Check all source frames and compare images before post effects. Require unchanged cuts and sound, recovery, verified deletion and reconciled total cost. Report any changed method separately. The [U2 reference gates](runpod-reference.md) remain in force for studio qualification.
