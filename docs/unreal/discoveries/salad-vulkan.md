# SaladCloud saw the 4090 but could not draw on it

18 December 2026 UTC. U8 on 3676b50 plus the [public diagnostic](../../../examples/unreal-studio/salad_probe.py). Mac controller, Python 3.12. [Trial record](../../projects/unreal-rendering/benchmarks/results/salad-u8.json). Two live configurations failed the hardware check. Keep RunPod Secure for this Unreal workflow. No engine, snapshot, API key, account secret or signed transfer link went to Salad workers.

## What ran

One medium community RTX 4090 replica at a time, two vCPUs, 16384 MiB, default disk, no inbound networking. Both groups requested graphics, compute, utility and display capabilities. The [GPU availability](https://docs.salad.com/reference/saladcloud-api/organizations/get-gpu-availability) call at 23:05 reported 312 low and 346 medium slots at USD 0.253 and 0.347 per running hour. A separate query for four CPUs, 30720 MiB and 160 GiB reported 204 and 229. This was an availability query only. The account returned only community classes. No claim about actual executable space, RAM headroom or access to other tiers.

| Image | Observed adapter evidence | Decision |
| --- | --- | --- |
| Debian Python, Mesa Vulkan drivers, wgpu 0.33.0 | NVIDIA GeForce RTX 4090, driver 617.14, 24564 MiB via nvidia-smi. Vulkan and wgpu exposed only llvmpipe LLVM 15.0.6, vendor 65541, CPU. No NVIDIA ICD in the reported directories. | Four returned PNGs from two processes passed the digest and every pixel check. All four failed the hardware gate. |
| Arch Linux, [Mesa Dozen](https://archlinux.org/packages/extra/x86_64/vulkan-dzn/) 1:26.3.2-1 | Two machine labels, 4090 drivers 621.47 and 610.88. Both had /dev/dxg. DXCore and the Dozen library loaded. Loading libd3d12.so failed. With dzn_icd.json selected, all nine vulkaninfo runs failed to enumerate a physical device. | No translated draw. A subsequent Python ModuleNotFoundError occurred after each Vulkan failure. The original handler did not record the missing module. Locally, Python cached a missing import directory when PYTHONPATH pointed to it before installation. A dummy module became importable after invalidating the cache. This is a possible explanation only. The revised helper adds the target after installation, refreshes import caches, reports import failures separately and stops on the earlier Vulkan fault. These follow-up changes have only offline coverage. |

A failed library load can also indicate a dependency problem. The [WSL2 architecture](https://docs.salad.com/container-engine/explanation/core-concepts/overview) and the [NVIDIA CUDA guide](https://docs.nvidia.com/cuda/wsl-user-guide/) explain why compute visibility alone does not establish a Vulkan device. These observations cover three machine labels across two groups. Repeated starts are correlated. No general impossibility claim for WSL2 or future images.

The [Secure control](runpod-vulkan.md) returned two accelerated draws. The same shader here drew the orange triangle on CPU. The laptop independently decoded each 128 by 128 RGBA image, checked SHA256 and rasterised all 16,384 pixel centres with one code value tolerance. The verifier now rejects explicitly translated results even if labelled hardware. The separate pixel check is useful for diagnosing a working software renderer. Neither check attests to an untrusted host.

## Reproduce the supervised diagnostic

Use current deployment approval and budget. Generate a command array offline from the root. The helper has no provider client. Use IMAGE from the helper for Debian and DZN_IMAGE for Arch. The JSON is the entire command array. Its compressed parts keep each argument within the [creation schema](https://docs.salad.com/api-specs/salad-cloud.yaml). Both image digests are pinned. Distribution packages are resolved at runtime. The trial hashes in the record describe the actual submitted arrays, before the error handling changes.

```sh
.venv/bin/python examples/unreal-studio/salad_probe.py
.venv/bin/python examples/unreal-studio/salad_probe.py --dzn
```

1. Check private inventory and quota. Refresh the exact GPU class and price. Use a fresh group name with a durable local receipt and one writer. Keep the controller online. Never repeat an uncertain create. Set autostart_policy false, restart_policy never, one replica and no gateway or queue. Set NVIDIA_DRIVER_CAPABILITIES to graphics,compute,utility,display. Limit each process to 240 seconds plus five seconds for forced exit.
2. Configure [scheduled scaling](https://docs.salad.com/container-engine/how-to-guides/autoscaling/time-of-day-scaling) at creation. Use scheduled-scaling-enabled true and scaling-actions from shutdown_actions with a future UTC minute boundary. Every action sets zero replicas. This is a recurring cron schedule with no scale-up. Choose a window that covers preparation and cleanup within the hold. The first creation was pending while preparing the image. We removed that group without starting it. Wait for stopped, then verify the exact group ID, name, image, command, SKU, price tier, replica count and every event before starting. Abort on insufficient remaining time.
3. Observe current_state and [query logs](https://docs.salad.com/container-engine/reference/log-queries) restricted to the exact project and group. Supply millisecond UTC timestamps. Microseconds returned HTTP 400. Check the entire window in short intervals, splitting full pages. Parse only the container's U8 lines as data. Never execute log contents. For each draw use triangle_pixels in tools/unreal_benchmark.py and the [hardware verifier](runpod-vulkan.md). Require two hardware draws on the intended device before any editor trial.
4. Stop and [delete](https://docs.salad.com/reference/saladcloud-api/container-groups/delete-container-group) by name only after matching the receipt ID. Verify repeated absence and audit project groups and organisation replica use independently. Keep the hold on ambiguous responses.

## Shutdown and cost

Both started groups ran again after successful process exits despite restart_policy never. There were two and nine running events respectively, each with a desired count of one. A process timeout cannot bound the group. The first live group was explicitly stopped. On the second, we moved scheduled scale-down earlier while retaining all seven original zero events. A generic JSON PATCH returned 415. The [update API](https://docs.salad.com/reference/saladcloud-api/container-groups/update-container-group) accepted application/merge-patch+json and readback matched. Updating the schedule coincided with reallocation. We cannot isolate its cause.

At 23:14:00 UTC the provider was scheduled to scale to zero. A replica update appeared at 23:14:00.935. By 23:14:05.874 the desired count and all instance counts were zero while the group still said running. Only then did the controller issue stop and delete. One successful scale-down is evidence for supervised trials. It provides no guaranteed maximum delay or automatic deletion. Each of three groups passed five absence checks. The final project list was empty and organisation usage was zero.

[Salad bills running instances](https://docs.salad.com/container-engine/explanation/billing-pricing/billing). Pricing the entire request through confirmed absence at USD 0.347/h, rounding each window up to 27, 100 and 204 seconds, gives USD 0.031905. This deliberately includes preparation, an unstarted group and cleanup. No itemised posted bill. Retain all three USD 0.35 holds under the existing USD 10 ceiling. No separate storage or transfer grant.

## Reopen conditions

Require a supported image with a real Vulkan graphics adapter or a separately qualified translation path. Repeat on a replacement node and under controller loss. Review [Salad security](https://salad.com/security/), [service terms](https://salad.com/terms/saladcloud/) including export restrictions, and [Epic deployment rights](../../unreal-cloud-studio.md#licence-and-release-boundary) for the actual operator and placement before considering private layers. Require sufficient executable storage, scoped staging, retention controls, teardown and a matched [reference and recovery trial](../../projects/unreal-rendering/benchmarks/README.md). No Unreal render time or cost saving was measured.

The [offline suite commands](provider-eligibility.md#accounting-and-verification) gave 233 Unreal passes with two skips for live Stage and GNU tar, and 73 affected Blender passes. Tests cover schedule rollover, command packaging, early Vulkan failure, software controls and rejection of translated evidence.
