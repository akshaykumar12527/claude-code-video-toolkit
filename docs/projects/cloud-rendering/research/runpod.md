# RunPod reference

Public documentation checked 2026-12-17. [GPU rates](https://www.runpod.io/pricing) displayed USD 0.89/hour for RTX 4090 24 GB and 1.39/hour for RTX 5090 32 GB. [Pods](https://docs.runpod.io/pods/pricing) meter compute and storage per second with free ingress and egress. Treat published figures as examples for planning. No account stock or binding quote checked.

Use the authenticated [catalog](https://docs.runpod.io/api-reference-v2/catalog/get-a-gpu-type) with include=AVAILABILITY, product=POD, cloud=SECURE or COMMUNITY, count and geography. Record model ID, stock, price and location per cloud. Never substitute Community for Secure without permission. The [GraphQL reference](https://graphql-spec.runpod.io/) retires spot Pods despite legacy enum values. Disable spot.

Keep the [studio workflow](../../../blender-cloud-studio.md) as the first adapter. Reuse inspect_cloud, reserve, lease, Worker and reconcile. [Create](https://docs.runpod.io/api-reference-v2/pods/create-a-pod) with a unique name, timer and ephemeral disk. Check allocation and timer before SSH. Journal intent before calling. On lost replies inspect every [list page](https://docs.runpod.io/api-reference-v2/pods/list-pods) and block ambiguous retries. [Terminate](https://docs.runpod.io/api-reference-v2/pods/terminate-a-pod), verify absence and revisit delayed receipts. Preserve studio exclusivity until the aggregate ledger passes concurrency tests.

Test three public frames against local references, capture OptiX kernel evidence and compare compute plus storage with [historical receipts](../../../blender/benchmarks/workloads.md). Managed infrastructure still receives plaintext at runtime. Check region and asset approval. Treat Community as a separate trust decision.

## 17 December pilot

The [public comparison](../benchmarks/PILOT.md) used the same pinned public image, temporary SSH credentials and explicit placement checks. Secure ran in EU-RO-1. Community at $0.34 per hour showed stock but did not expose a direct port within 360 seconds. No evidence distinguishes image pull, port forwarding or host startup. Both leases were removed and inventory checked. Keep both tiers available for public benchmarking. A single timeout cannot estimate provider reliability.
