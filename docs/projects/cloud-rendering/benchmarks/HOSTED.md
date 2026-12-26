# Salad hosted queue trial

18 December 2026 UTC. CR-SAL-003 remains blocked. Across three attempts the provider accepted two jobs. Both recorded creation and cancellation only. See the [diagnostic retry](#diagnostic-retry). No validated output arrived. Use the existing [supervised controller](SUPERVISED.md) for approved public trials. Keep the queue path experimental.

## Conditions

The first two attempts targeted public Fireside frame 181 on one medium RTX 4090, two CPUs, 16 GiB RAM and the pinned Blender 5.3.0 image. CUDA was requested. No worker measurement establishes device, driver, peak memory or render time. The [record](results/hosted-salad.json) includes the scene, image and SDK hashes. No private inputs.

A temporary harness used the supervised submission checks at a09b5b5 with a dedicated queue, one replica, no restart and a signed worker bundle. It connected the [official Linux SDK v0.7.0](https://github.com/SaladTechnologies/salad-cloud-job-queue-worker/releases/tag/v0.7.0) to the loopback handler on port 8080 at `/render`. The trigger carried only a correlation marker. The harness would return HTTP 500 after the first successful upload routine and acknowledge a repeated request from cache. Local isolated container tests with simulated delivery confirmed the two responses and one mocked invocation. They did not exercise the hosted service.

## Observations

| Attempt | Controller outcome | Reservation to close | Estimated compute | Group deletion |
| --- | --- | ---: | ---: | --- |
| First | Cancelled before lease | 326.8684 s | USD 0.03150648 | Absence reviewed, no acknowledgement |
| Second | One failed lease | 219.7322 s | USD 0.02117974 | Acknowledged, inventory empty |

* The first recovery package lacked two imports needed to validate a receipt. The controller stopped before dispatch. The primary watchdog could not confirm deletion. Two series of five exact absence checks and separate inventory checks supported manual closure. No output grant was issued. The corrected package passed remote validation against the archived evidence before the second launch.
* On the second attempt the independent host matched the receipt to one live group. The controller observed readiness and submitted once. The job remained pending. The controller timed out and confirmed cancellation 114.457 seconds after submission. No metadata reply or frame upload grant followed. Eight provider log entries included no container entries. The cause remains unknown. The intended HTTP failure and redelivery were never observed.
* The recovery timer fired 100.001 seconds after independently observing running state. It checked the exact group, obtained deletion acknowledgement 5.543 seconds after the deadline and confirmed absence 16.596 seconds later. The primary stayed online. The separate member key was used in memory over verified SSH. Both receiver slots were retired and both temporary monitor directories removed.
* Both queues were removed after checking ownership, disconnected groups and job state. Two subsequent reads per queue found no groups or queues. The second run issued one metadata grant. Its target passed the post-expiry sweep with nothing pending. Both isolated scene objects were removed after ownership and checksum checks. Both prefixes were empty on two reads each. Preserve all reservations. No inference about permanent erasure on third-party hosts.

## Cost and decision

Both medium GPU class quotes were USD 0.347 per hour. The reservation model allows 600 seconds at USD 0.36 per hour plus USD 0.06 ancillary per attempt. Retain USD 0.24 in total. Multiplying each quoted rate by reservation-to-close hours gives USD 0.05268622 combined estimated compute, including manual review delay. Actual compute and ancillary charges remain unknown. Cost per valid frame is undefined. Exclude both runs from predictions.

For any future paid probe, verify the entire recovery bundle against a synthetic receipt before provisioning. Retain the [stage filter](../research/saladcloud.md#private-sdk-diagnostics) used in the diagnostic retry and verify first request handling. Avoid logging SDK payloads, tokens or exception text. Check that the job reaches the worker before injecting a failed response. Repeat only with an approved bounded scope and independent cleanup. Require replay, validated output, expiry checks and final billing before qualification.

## Diagnostic retry

18 December 2026 UTC, controller at 993c112. The [third attempt](results/hosted-diagnostics.json) used the same frame, image, SDK, rate ceiling and one-worker limit. The harness piped both SDK streams through the stage filter. An isolated container rehearsal with simulated delivery verified one invocation, a failed acknowledgement and a cached reply. The independent timer allowed 190 seconds from running state within the original 600-second limit.

The SDK reported started and ready at 16:09:23. The controller submitted at 16:09:27. Three read-only checks found the expected queue name, port and path on the running group. All three queue detail reads and one queue list read returned zero attached groups. This discrepancy warrants investigation. The evidence cannot establish whether the SDK registered a consumer or why dispatch stalled.

The only job events were creation and cancellation. The controller confirmed cancellation after 144.136 seconds. No upload grant, fault injection or replay was observed. The independent host acknowledged group deletion 15.029 seconds after its timer fired and confirmed absence 16.32 seconds later. Two reads confirmed queue removal. The monitor used only the separate member key in memory. Its temporary files were removed and the receiver slot disabled.

At USD 0.347 per hour for 313.6025 seconds from reservation to closure, estimated compute was USD 0.0302278. Across all three attempts retain USD 0.36. Combined estimated compute is USD 0.08291402 for zero valid frames. Billing and cost per valid frame remain unknown. No further rental is authorised by this result.

The single metadata target passed verification after grant expiry with nothing pending. The controller checked sole ownership and the scene checksum before removal. Two subsequent listings found the isolated prefix empty.
