# Can the frozen Unreal edit move to a cheaper host?

> **Older page.** The [cache and expiry check](vast-cache.md) replaced its Vast budget exclusion the same day and the [19 December review](rain-providers.md) has later prices. RunPod Secure is still the only route that works. See [the current position](../providers.md#where-this-stands).

18 December 2026 UTC. U6 on main 5e3ec88 plus the cloud check and tests in this change. Mac controller, Python 3.12, no local editor. [Decision matrix](../../projects/unreal-rendering/benchmarks/providers.md#u6-decision-18-december-2026-utc). The supervised core remains limited to RunPod Secure. No new execution evidence, grants, transfer or spend.

## Private deployment review

Apply the [studio licence review](../../unreal-cloud-studio.md#licence-and-release-boundary) to the original synthetic take, pinned UE 5.9.0 editor and existing operator. [Epic sections 4 and 5](https://www.unrealengine.com/eula/unreal) distinguish rendered output from sharing engine technology. Keep the editor under the authorised operator's control. No permission inferred for distributing binaries, exposing private layers to another operator or placing account credentials on workers. A private registry protects access to downloads but does not establish who can read the running filesystem.

Before transfer confirm site, operator, applicable terms, plugin rights and deletion policy. Require a scoped private path, digest verification and independent expiry. Test graphics with public inputs first on a new route. The Secure volume attaches at creation. The new [Pod metadata](https://docs.runpod.io/api-reference-v2/pods/get-a-pod) check rejects missing or different cloud tiers before uploading the take. It cannot undo mount access, so restrict placement in the creation request too.

## Read-only observations

Reproduce the 22:41 UTC [Vast offer search](https://docs.vast.ai/api-reference/search/search-offers) with the following JSON, then repeat with `"datacenter":{"eq":true}`. Keep responses private. Compare dph_total including requested disk and both network rates. Check actual placement independently. The [trusted datacenter tier](https://vast.ai/article/security-and-compliance-at-vast-ai) is a stronger signal than marketplace verification. The filter alone does not clear an individual deployment.

```json
{"verified":{"eq":true},"rentable":{"eq":true},"rented":{"eq":false},
 "gpu_name":{"eq":"RTX 4090"},"num_gpus":{"eq":1},"reliability":{"gte":0.99},
 "disk_space":{"gte":160},"allocated_storage":160,"order":[["dph_total","asc"]],
 "limit":100,"type":"on-demand"}
```

At 22:42 UTC all five filtered offers had hosting_type 1. Rates moved within a minute. [Vast charges for traffic in both directions](https://docs.vast.ai/guides/instances/pricing) and storage until destruction. Model one private download of the [25,225,268,166 byte cache](epic-images.md) using the smaller binary unit count of 23.493 GiB. Assume metered ingress at inet_down_cost. No assumption of free image pulls.

| USD/h including disk | Down USD/unit | Up USD/unit | 900 s plus ingress, USD |
| ---: | ---: | ---: | ---: |
| 0.740741 | 0.03906250 | 0.03906250 | 1.1029 |
| 0.759259 | 0.03906250 | 0.05208333 | 1.1075 |
| 0.874074 | 0.03255208 | 0.03255208 | 0.9833 |
| 0.927407 | 0.03255208 | 0.03255208 | 0.9966 |
| 0.974074 | 0.03255208 | 0.03255208 | 1.0083 |

900 s is the minimum current Unreal lease setting. Even this optimistic allowance exceeds USD 0.84476 before return, source-side staging, retries or cleanup. U4 took about 2046 s. This model excludes repacking and any future approved in-region cache. Lower general-market prices do not resolve runtime access. Revisit when both trust and the full reservation fit.

At 22:41 UTC the [RunPod GPU query](https://docs.runpod.io/api-reference-v2/catalog/get-a-gpu-type) for NVIDIA GeForce RTX 4090 with product POD and include AVAILABILITY returned six data center rows for SECURE and zero for COMMUNITY. Aggregate stock alone cannot select a site. Salad GPU classes and availability for one RTX 4090, two CPUs and 16384 MiB reported 352 medium, 319 low and zero batch slots. This query did not constrain disk. Recheck the complete shape and [billing](https://docs.salad.com/container-engine/explanation/billing-pricing/billing). Earlier [public Blender trials](../../projects/cloud-rendering/benchmarks/PILOT.md) cannot qualify private Unreal graphics. Modal was a documentation check only.

## Accounting and verification

Run the read-only reconcile and pods steps in the [operator guide](../../projects/unreal-rendering/PAIR.md). No Pods remained. U5 returned USD 0.189469 and 0.188424 for 743.918 and 739.691 billed seconds against 1265.64 and 1123.21 measured. Treat these as partial and preserve the USD 0.606375 estimate. Four holds of USD 0.913809524 plus USD 0.50 ancillary reserve leave USD 0.84476 of USD 5. Do not count billing and holds twice.

```sh
uv run --offline --with OpenEXR==3.5.5 --with opencolorio==2.6.0 python -m unittest discover -s tests/python -p 'test_unreal*.py' -v
for suite in session budget queue state; do
  .venv/bin/python -m unittest discover -s tests/python -p "test_blender_$suite.py"
done
```

With optional packages cached, 223 Unreal passes and two skips for live Stage and GNU tar. 73 Blender passes including queue tests requiring loopback. ShotPlan varies unconfigured labels with an empty environment. Quote refuses missing credentials and stock without sites. Lifecycle checks cleanup on absent or Community tier. These tests use no rentals. For a second provider require the [matched protocol](../../projects/unreal-rendering/benchmarks/README.md), U4 recovery drills, deletion and accounting at unchanged visual identity. Record the tested topology separately.
