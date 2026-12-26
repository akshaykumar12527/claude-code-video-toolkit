# Reproduce the U9 warm series

Use the repository root and the [supervised studio rules](../../unreal-cloud-studio.md). This is a fixed benchmark. It depends on the private U2 snapshot, all 300 verified cold1 source images, the private engine volume and existing lease ledger. Keep those, every receipt, movie, packet, log and frame outside Git. Do not copy credentials into worker inputs. The operator owns cleanup through deletion verification.

## Admission

Run tools/unreal_cloud.py with reconcile, pods and quote in turn. Use a 3600 second limit and repeat --data-center for EUR-IS-1 and EUR-IS-2. Recheck account usage, other providers, storage costs, approved placement, asset rights and spending authority. The U9 ledger cap of USD 8.45 sets aside USD 1.05 for prior Salad attempts and USD 0.50 for ancillary costs. Do not reuse the original approval. Require an empty active inventory, ample private local space and an unused projects/unreal-studio/u9 directory name. Preserve prior evidence.

Only after approval, with the correct private volume selected in the operator shell, run the following commands individually. On error stop the Pod with warm_client.py stop immediately. If job.json is missing use the receipt recovery procedure below. The restore grant includes the verified snapshot and a table of tile checksums. No new public service or storage credential is needed.

```bash
client=examples/unreal-studio/warm_client.py
.venv/bin/python "$client" start --volume "$VOLUME" --authorize-spend --allow-upload
.venv/bin/python "$client" run 10
.venv/bin/python "$client" run 30
.venv/bin/python "$client" run 60
.venv/bin/python "$client" stop
```

At each milestone run the corresponding local delivery in another terminal. It can overlap subsequent shots or run after shutdown. The trial polled every five seconds for each final shot receipt. Finish local encoding independently of lease cleanup.

```bash
.venv/bin/python examples/unreal-studio/warm_delivery.py 10
.venv/bin/python examples/unreal-studio/warm_delivery.py 30
.venv/bin/python examples/unreal-studio/warm_delivery.py 60
.venv/bin/python examples/unreal-studio/warm_report.py
```

## Interruption and shutdown

Each attempt gets one random token saved before dispatch. Run the same milestone again after controller loss. It checks completed PNG digests and reads pending results under their original tokens. A claim alone proves no dispatch. Never blindly resubmit a missing or failed result. Inspect the private log and exit flag. The published worker already incorporates the [corrected lead-in](../../unreal/discoveries/warm-series.md). A new run should have no rejection entry.

To interrupt a running batch create projects/unreal-studio/u9/cancel. The controller checks between operations. Stop the Pod explicitly even on cancellation or failure. Stop waits for the controller lock. If startup lost its response, use the existing unreal_cloud.py receipt recovery and stop procedure. Verify direct lookup returns 404, run pods and reconcile, keep reservations for delayed billing and verify a private studio_storage.py archive. The worker idle timeout, process timeout and provider deadline are backstops. A lease ending loses unpublished work. This benchmark does not resume across leases.
