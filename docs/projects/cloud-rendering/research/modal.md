# Modal function candidate

Public documentation checked 2026-12-17. [Function pricing](https://modal.com/pricing) in USD per second lists L40S 0.000553, L4 0.000206, RTX PRO 6000 0.000942, physical CPU core 0.0000131 and GiB RAM 0.00000222. Network egress lists $0.04/GiB. [Resource billing](https://modal.com/docs/guide/resources) takes the higher of request and use for CPU and RAM. Requested disk can raise the memory floor at 20:1. L40S with two physical cores and 8 GiB at those levels costs about $2.1491/hour before egress. Verify metered usage including startup, idle and failed work.

The [GPU selector](https://modal.com/docs/guide/gpu) includes 48 GB L40S. Model support does not establish available concurrency. Check account limits and region before launch. Use a single pinned model per trial. [Scale controls](https://modal.com/docs/guide/scale) include max_containers and scaledown_window. Limit to one container, no warm minimum, explicit timeout and bounded retries. Measure cold and warm runs separately.

Reuse proxy authentication patterns only for HTTP, keep SDK credentials local. Existing docker/modal-* apps serve particular models. Test a dedicated Blender Function with a bounded batch and per-frame signed object writes. Track call IDs, cancellation and scaledown. Never depend on container affinity between calls. Verify graphics libraries and OptiX independently. Require allowed placement and deletion of staged assets. The initial desk review had no measurements. Compare short bursts against Pod startup before choosing it.

## 17 December pilot

The [public comparison](../benchmarks/PILOT.md) used SDK 1.5.0, an ephemeral app, one single-use L40S container, zero warm minimum, CPU and RAM limits of 2 and 8192 MiB, disabled network and restricted Modal access. No deployment. First return exceeded the SDK inline limit of 2 MiB. The traceback reached blob_upload with HTTP 401. A generator returning 512 KiB chunks then a frame digest worked under the same restrictions. Hardware reported a 350 W limit and driver 620.70.10. Blender reported OptiX configuration. Its process context probe returned no entries, so verify utilisation separately before ranking. Both ephemeral apps stopped with zero tasks. The original workspace report exposed app totals.

## 18 December billing check

The [Workspace report](https://modal.com/docs/sdk/py/latest/Workspace) returned hourly cost_by_resource for both exact app IDs using isolated SDK 1.7.1. The toolkit environment stayed on 1.5.0. Retrieved at 09:16 UTC for 17 December UTC. Each app had one row in the 11:00 interval. Each component sum matched the saved app total exactly.

| Attempt | L40S USD | CPU USD | Memory USD | Metered USD |
|---|---:|---:|---:|---:|
| Failed output transfer | 0.02473937 | 0.00133484 | 0.00082230 | 0.02689651 |
| Streamed retry | 0.03316663 | 0.00157900 | 0.00106667 | 0.03581230 |

Neither row included a separate transfer charge. Leave transferred bytes and any invoice adjustments unknown. [Granular billing](https://modal.com/docs/guide/billing) precedes credits and allowances. The [machine-readable record](../benchmarks/results/fireside-1080.json) excludes account and app identifiers. Use the private exact receipts to repeat attribution. Do not select by app name alone.
