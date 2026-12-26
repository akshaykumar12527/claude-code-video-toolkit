# Candidate screen for private Linux Unreal

> The first tables below are the 18 December record. See [where this stands](../../../unreal/providers.md#where-this-stands) for the current answer.

Public documentation checked 18 December 2026 UTC. USD per GPU hour unless stated. These are comparison inputs with no capacity guarantee. No account query, reservation or deployment. Replace every rate with a dated quote including disk, transfer and other resources before requesting a trial.

| Provider | Published signal | Graphics, disk and private staging | Decision and cleanup |
| --- | --- | --- | --- |
| RunPod Secure | [4090 on demand](https://www.runpod.io/articles/guides/ai-server-cost) $0.89 in the provider's August table. Refresh [compute and storage](https://docs.runpod.io/pods/pricing). | [One real offscreen Vulkan render](../../../unreal/discoveries/linux-stage.md) used 160 GB disposable disk and verified private layers. Repeat that route on an approved host. | Serial reference. [Terminate Pod](https://docs.runpod.io/pods/manage-pods) and check separately for surviving volumes. |
| Vast | [4090 listing](https://vast.ai/launch-your-gpu) showed $0.47 median. [Host rates](https://docs.vast.ai/guides/pricing) vary and storage continues while stopped. | First candidate for an approved private instance. Require an acceptable operator and region, 160 GB usable executable scratch or measured equivalent, bandwidth quote and a graphics probe before staging. Vulkan driver exposure and two matched hosts remain unverified. | Prefer on demand for the comparison. Reject anonymous hosts for private layers. Destroy both instances and verify deletion, storage and network charges. |
| Salad | [4090 Medium](https://salad.com/pricing/) $0.347, High $0.440. Quote the full group. | [Distributed Windows nodes run WSL2](https://docs.salad.com/container-engine/explanation/core-concepts/overview) with up to 250 GB transient disk. Replacement loses that cache. Native NVIDIA Vulkan parity, trust and private layer access unresolved. | Hold. Verify graphics and staging separately before considering a group. [Stop](https://docs.salad.com/reference/saladcloud-api/container-groups/stop-container-group) and [delete](https://docs.salad.com/reference/saladcloud-api/container-groups/delete-container-group), then verify absence. |
| Modal | [L40S](https://modal.com/pricing) $0.000553/s or $1.9908/h plus CPU and memory. Different GPU. | [GPU Sandboxes](https://modal.com/docs/guide/sandbox-resources) require gVisor and can be preempted. [Default disk quota](https://modal.com/docs/guide/resources) is 512 GiB subject to available space. Verify executable staging, private image retention and graphics support. | Defer pending a measured speed advantage and approved isolation. Set a timeout and verify [terminal state](https://modal.com/docs/guide/sandbox-lifecycle) and storage removal. |

## Before any live test

Review [Epic's agreement](https://www.unrealengine.com/eula/unreal), [container access](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-for-using-container-images-in-unreal-engine), plugin seats and asset rights for the exact deployment. At U1 no provider had project permission. See the U4 decision below. Keep the editor private. A private registry alone cannot protect plaintext on a host. Reject unapproved operators, regions and data paths. Require scoped grants, no account tokens on workers, pinned layer hashes, a hardware Vulkan probe, matching build and independent expiry and cleanup verification. Use synthetic inputs only. Stop on any unresolved requirement.

RunPod has the strongest execution evidence. Vast merits the first alternative assessment because it offers per-instance selection and a lower median. Confirm host trust before testing. Neither the advertised floor nor Blender timings establish a saving. Compare identical edits using the [protocol](README.md).

## U4 preflight, 18 December 2026 UTC

Conditional deployment and transfer permission applies to qualifying hosts within USD 5 total. Use the same private operator, existing pinned engine cache and synthetic project under the [studio rights review](../../../unreal-cloud-studio.md). No distribution, customer access, third-party assets, delegated account keys or new registry. [Vast security tiers](https://vast.ai/article/security-and-compliance-at-vast-ai) do not establish an approved operator, bounded shutdown and private engine path for a particular offer here. [Salad's WSL2 fleet](https://docs.salad.com/container-engine/explanation/core-concepts/overview) lacks confirmed host approval and matching graphics evidence. Revisit after establishing these conditions. Modal lacks a price case.

Choose RunPod Secure outside EUR-IS-2. At 19:55 UTC the CLI quoted USD 0.89 per 4090 hour plus 0.02381 for 160 GB disk. With 443.48 s staging and 31.94 s serial queue, two simultaneous hosts finishing in about 16 s of queue each would cost about USD 0.233 versus 0.121 for one, before transfer and assembly. No economic case for two cold hosts on this edit. Qualify one separate machine for repeatability. Cap at 3600 s, USD 0.92, no ports, stopAt, outer timeout, terminate on exit and supervised idle guard. Retain U2 reservation and USD 0.50 ancillary allowance. U2 posted USD 0.305750. No active leases at preflight.

## U6 decision, 18 December 2026 UTC

Only RunPod Secure qualifies for the frozen edit. [Catalogue observations, transfer arithmetic and reproduction](../../../unreal/discoveries/provider-eligibility.md) supersede the U1 price signals above. These checks used read-only access. Conditional permission covered private deployment and transfer within the remaining project ceiling. No new lease or transfer passed preflight.

| Candidate | Observed USD/h and route | Decision and conditions for another trial |
| --- | --- | --- |
| Vast.ai | 60 verified on-demand 4090 offers from 0.443. Five with the datacenter filter from 0.717 on first read. [Private registry login](https://docs.vast.ai/cli/reference/create-instance) exists. | No approved plaintext path on general hosts. The five refreshed datacenter offers fail the cold transfer budget. Requote a vetted operator and site with cheaper ingress or an authorised private cache. Demonstrate bounded destruction independent of the client, executable 160 GB scratch and hardware Vulkan. A listed driver and maximum contract length cannot prove these. [Destroy](https://docs.vast.ai/api-reference/instances/destroy-instance), verify inventory, storage and traffic. |
| SaladCloud | Medium 0.347, low 0.253. [Private image authentication](https://docs.salad.com/reference/saladcloud-api/container-groups/create-container-group) available. [Consumer WSL2 nodes](https://docs.salad.com/container-engine/explanation/core-concepts/overview) have ephemeral storage and variable available VRAM. | Require approved placement through replacement, protected staging, measured executable capacity, NVIDIA Vulkan and independent expiry across restarts. No evidence for these on this shape. Stop and delete the group, check replicas and revoke grants. |
| RunPod Community | 0.34, LOW, no sites returned by the [catalogue](https://docs.runpod.io/api-reference-v2/catalog/get-a-gpu-type). Check [account eligibility](https://docs.runpod.io/get-started). | Cannot constrain placement with this response. Require approved operator and site, [private mount](https://docs.runpod.io/storage/globalvolume/overview), 160 GB disk, graphics, private exec and verified stopAt on that tier. Terminate, verify absence and check retained storage. This would test another tier of the same provider. |
| Modal | [L40S 1.9908](https://modal.com/pricing) before CPU and RAM. [Vulkan support in gVisor](https://modal.com/blog/modal-gvisor-maintainer) improves feasibility. [Disk quota](https://modal.com/docs/guide/resources) alone cannot guarantee space. | Require an approved region, [private image](https://modal.com/docs/guide/images) retention and deletion controls, actual UE graphics proof and a cheaper delivery case. GPU alone for the U4 2046 s window would be about 1.13. Bound [sandbox lifetime](https://modal.com/docs/guide/sandbox-lifecycle), verify termination and remove temporary data. |
| RunPod Secure | 0.89 plus about 0.02381 disk. Private cache, executable disk, offscreen NVIDIA Vulkan and independent stop tested. | Retain U2 and U4 sites. Follow [pair controls](../PAIR.md) for shutdown and inventory. No automatic fallback or new hour under the remaining allowance. |

Rank only matched methods. With U5 cached return, one warm Secure worker ranks first for cost at USD 0.05241 over 206.47 s. Two rank first for speed at USD 0.07213 over 142.07 s. U2 and U4 full-return serial models took 1090.59 and 1644.62 s cold. Transfer conditions differ from U5. See [measurements](../../../unreal/discoveries/concurrent-delivery.md). No other provider has comparable Unreal delivery evidence.

## U7 follow-up

[Cache and contract checks](../../../unreal/discoveries/vast-cache.md) supersede the U6 budget exclusion. The new allowance covers nominal ingress. Independent expiry remains unresolved.

## U8 SaladCloud follow-up

[Live public diagnostics](../../../unreal/discoveries/salad-vulkan.md) reached three 4090 machines and no usable Vulkan GPU. Scheduled scale-down reached zero once. Reject these images for Unreal. No private transfer or matched delivery.

## U9 warm series

[Secure trial](../../../unreal/discoveries/warm-series.md) with the private U2 snapshot. This measures repeated requests in one editor on one host. The Vast expiry and Salad Vulkan exclusions remain unchanged. No new Community qualification.

## U11 cinematic review

[Rain Check provider results](../../../unreal/discoveries/rain-providers.md). No eligible new route. For the lowest hourly Vast offer the engine fill would cost about USD 0.97 alone. At equal duration a cached run could save USD 0.13 before retention. The first run with a fill would exceed the observed Secure estimate.
