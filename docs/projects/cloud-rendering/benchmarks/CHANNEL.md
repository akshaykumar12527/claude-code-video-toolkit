# Marketplace recovery drill, 17 December 2026

[Sanitised trial records](results/channel-drill.json) cover five single GPU starts in order Vast 1, Salad 1, Vast 2, Salad 2, Salad 3. These are reliability tests. Do not rank providers from them. Use [the matched trials](FINALISTS.md) for preliminary comparisons.

The owner authorised $5 per marketplace for this stage. No pooling. Each worker held $0.75 including a $0.60 ancillary allowance and ten minutes at a $0.90 hourly ceiling. Full holds remain against each limit. These include startup failures. No account identifiers, storage locations or signed links belong in this report.

## Conditions and evidence

Use the public Fireside scene from the previous trials. Resolve animated exposure locally before allocation. Request 1, 169 and 348 with the same picture hash. One RTX 4090, CUDA, Blender 5.3.0, 1920 by 1080, 64 samples, one persistent process, one frame per lease. Each attempt uses a new private storage prefix. No geography filter. Hash inputs and verify output digest, PNG decoding and dimensions before publication. Compare against the previous local references with compare_png. All eight deliveries passed. Lowest SSIM 0.999733, largest channel mean error below 0.025 on the 8-bit scale. These three frames cannot establish full animation parity.

| Trial | Valid | Reservation to closure, s | Model USD | Outcome |
|---|---:|---:|---:|---|
| Vast 1 | 0 | 251.393 | 0.030377 | Inventory interruption during startup. Rental absent, cleanup hold kept until five spaced successful absence checks. Increased polling intervals and added backoff. |
| Salad 1 | 3 | 154.989 | 0.014939 | Complete. Normal teardown. |
| Vast 2 | 3 | 173.715 | 0.019704 | Interrupted the controller after downloading the final upload before publication. Independent watchdog deleted the rental. Restart accepted the pending object, preserving the first two outputs with zero retries. |
| Salad 2 | 1 | 129.332 | 0.012466 | Cancelled after acceptance. Cleanup succeeded but a late BUSY update raised an error. |
| Salad 3 | 1 | 109.968 | 0.010600 | Repeated after the fix. Returned CANCELLED, preserved one output and cancelled both outstanding frames. |

The compute model multiplies elapsed seconds through journal closure by the quoted hourly rate divided by 3600. It includes time waiting for inventory and nonbillable preparation. [Salad billing](https://docs.salad.com/container-engine/explanation/billing-pricing/billing) includes CPU and memory for GPU groups. Transfer, request fees and taxes are unknown. The model gives $0.050080 on Vast ($0.016693 per delivery) and $0.038005 on Salad ($0.007601 per delivery). A provisional Vast charges read showed $0.031 and $0.014 respectively. These amounts can change. No settled total for either provider. Preserve $1.50 on Vast and $2.25 on Salad.

## Repeat under a separate approved plan

1. Use a private journal per provider and a single controller. Verify the recorded inputs and picture hash before signing. Use the same three frames, a fresh quote and the approval checks in [operations](../OPERATIONS.md).
2. For the loss test terminate only the controller after PrivateStore.fetch verifies frame 348 and before Outputs.publish. Leave the watchdog alive. Reopen the journal and call QueueTransfers.recover before lease expiry. Refresh and inspect outputs before completing. Verify each generation and resource independently.
3. For cancellation call Journal.cancel after the first Channel.render returns accepted. Verify the status after the allocation context exits. Reconcile all worker names, remove task, code, input and attempt objects, remove the isolated fixture cache and recheck after grant expiry.
4. Keep receipts private. Match provider receipts to the exact rental and compare them to the model. Driver, peak RAM and VRAM, worker-only render times and itemised billing are unavailable in this channel. Controller timings include transport and can include recovery.

No unattended launch, provider queue or live fleet was exercised. A local watchdog protects against controller loss only while the host, credentials and network remain available.
