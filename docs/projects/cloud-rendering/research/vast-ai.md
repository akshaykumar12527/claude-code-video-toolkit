# Vast.ai feasibility

Public documentation checked 2026-12-17. The [4090 page](https://vast.ai/pricing/gpu/RTX-4090) returned no current offers in the retrieved view. This does not establish global scarcity. No authenticated offer price or capacity observed. [Instance costs](https://docs.vast.ai/guides/instances/pricing) combine rental USD/hour, host storage and both traffic directions. Storage continues when stopped. Capture the full offer with disk size, transfer rates and timestamp or report unknown. Never use a zero quote.

Use the [Python SDK](https://docs.vast.ai/sdk/python/quickstart) search_offers, create_instance by offer ID, show_instance until ready and destroy_instance. [Offer filters](https://docs.vast.ai/cli/reference/search-offers) include reliability, verification, gpu_ram, gpu_max_power, driver, direct ports, duration, disk_bw and inet_down/up. Require enough effective CPU, RAM, disk, region and transfer headroom. Record measured clocks, power and throughput. An offer may disappear before rental. Requote without blindly repeating an ambiguous create.

Start with one verified [on-demand instance](https://docs.vast.ai/guides/instances/choosing/instance-types) and the same 4090 input and image as Secure. Validate Docker launch overrides, GPU libraries, host identity and scoped access before transfer. Exercise interruption and lease expiry offline before testing bids. Bid eviction can strand disk charges. Destroy all owned test instances and verify disappearance and invoice. Require a bounded cleanup mechanism before running unattended.

Host verification and uptime scores cannot protect plaintext from the machine owner. Public fixtures only. Keep account keys off the host and verify returned images independently. Advance only after a matched total-cost win or meaningful capacity advantage with repeatable cleanup. Compatibility, reliability and savings remain open.

## Authenticated search

At 2026-12-17 11:32:38 UTC the [offers search](https://docs.vast.ai/api-reference/search/search-offers) returned 50 RTX 4090 offers for a request with one GPU, verified hosts, on-demand, rentable, unrented, reliability at least 0.99 and 30 GB allocated storage. Observed dph_total ranged from $0.30956 to $2.01111 per hour. This capped sample is not a reservation. Recheck storage, network, GPU suitability, account permissions and quotas before any create. No instance launched.

## Blender result

The [marketplace pilot](../benchmarks/MARKETPLACE.md) returned three validated OptiX frames on a verified 450 W desktop 4090. Reconcile via the paginated [v1 inventory](https://docs.vast.ai/api-reference/instances/show-instances) using next_token and after_token. The old v0 collection returned HTTP 410. Use the individual [destroy endpoint](https://docs.vast.ai/api-reference/instances/destroy-instance) and verify absence. Recheck object storage after signed transfers expire. Keep this provider eligible for time-sensitive comparisons.
## Controller trial

CR-ARCH-003 uses verified single desktop 4090 offers, 30 GB disk, at least 0.99 reliability and a 400 W advertised power limit. Checked live search on 2026-12-17. [Create by offer](https://docs.vast.ai/api-reference/instances/create-instance), paginated v1 label lookup and [destroy by ID](https://docs.vast.ai/api-reference/instances/destroy-instance) were exercised with HTTP doubles. Recheck terms before creation. No bid instances or paid command. Validate the new transfer path on live hardware separately.
