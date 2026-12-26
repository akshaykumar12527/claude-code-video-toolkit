# SaladCloud feasibility

Public [rates](https://salad.com/pricing) checked 2026-12-17 in USD per GPU-hour.

| Desktop GPU | VRAM GB | Lowest | Low | Medium | High |
|---|---:|---:|---:|---:|---:|
| 3090 | 24 | .090 | .127 | .163 | .200 |
| 4090 | 24 | .160 | .253 | .347 | .440 |
| 5070 Ti | 16 | .100 | .157 | .213 | .270 |
| 5080 | 16 | .150 | .207 | .263 | .320 |
| 5090 | 32 | .250 | .367 | .483 | .600 |

[Billing](https://docs.salad.com/container-engine/explanation/billing-pricing/billing) tracks running seconds, including idle running replicas, with vCPU and RAM included for GPU groups. Distinguish free allocation and image download from asset fetching after the process starts. [Availability](https://docs.salad.com/container-engine/explanation/infrastructure-platform/availability) is a changing online count by priority. Nodes can be unavailable for reassignment. Allow for Windows host VRAM. Query List GPU Classes, priority and quotas, select one class and log actual allocation. No live count verified.

## Proposed experiment

Use one replica with an HTTP wrapper around the pinned Blender loop, no SSH. Bind queue_connection on creation. [Job Queues](https://docs.salad.com/container-engine/explanation/job-processing/job-queues) dispatch to healthy servers and can retry immediately three times, even on the same host. Reserve up to four executions or reject the plan. Return success only after durable upload. Stop submissions first because old replicas can still accept work during shutdown. Verify jobs, group, replicas and charges after deletion. Test [autoscaling](https://docs.salad.com/container-engine/explanation/infrastructure-platform/autoscaling) to zero only after fixed replica tests.

Prove CUDA and OptiX visibility separately. Measure loading, cold allocation, repeated requests, interruption mid-upload and duplicate delivery. Never assume a persistent disk. Treat consumer hosts as untrusted even with encryption in transit. Public fixtures only. Reject if driver support, region, hard retry bounds, teardown or integrity cannot be established. Attractive listed rates justify a trial only. No deployment, compatibility result or savings claim.

## Authenticated preflight

On 2026-12-17 at 11:35:02 UTC the configured organisation quota and project container list both returned HTTP 200 after the key update. The replica quota was 50 with zero used. No resource created. Read access does not prove deployment permissions, funded balance or dispatch success.

Queried [GPU classes](https://docs.salad.com/reference/saladcloud-api/organizations/list-gpu-classes) and [GPU availability](https://docs.salad.com/reference/saladcloud-api/organizations/get-gpu-availability) with the exact RTX 4090 (24 GB) class, 2 vCPU, 8192 MiB memory, 30,000,000,000 bytes storage and no country filter. Availability is a read-only POST. Exclude the separate Laptop and 4090 D classes.

| Priority | USD/hour | Reported GPUs |
|---|---:|---:|
| Batch | 0.160 | 0 |
| Low | 0.253 | 387 |
| Medium | 0.347 | 501 |
| High | 0.440 | 513 |

Counts overlap across priorities and do not guarantee placement. Requote before testing. Low priority is a candidate at about $0.0422 for ten running minutes if capacity holds. Keep medium as the planned baseline. Compare valid deliveries including interruptions, transfer and cleanup.

## Blender result

The [marketplace pilot](../benchmarks/MARKETPLACE.md) returned three validated CUDA frames on a desktop 4090 at medium priority. OptiX selection did not succeed on that worker. The API rejected a 30,000,000,000-byte disk during creation after accepting it in availability. Use default storage for both calls. Multiple starts appeared on the failed group even with restart_policy set to never. Bound the group externally. Keep as a candidate for throughput trials. Test queue interruptions separately.

## Offline recovery trial

CR-SAL-002 simulated the four-delivery envelope. See [queue recovery](../OPERATIONS.md). Persisted declaration limits survived a controller restart. Duplicate completion, interrupted transfers and failed cleanup preserved committed frames. This tests the controller contract. No live queue or group was created. Verify actual delivery timing, authentication and termination separately before adoption.
## Controller trial

CR-ARCH-003 uses a desktop 4090 at medium priority, 2 vCPU and 16384 MiB. Live checks on 2026-12-17 included remaining replica quota and availability. HTTP doubles covered [create](https://docs.salad.com/reference/saladcloud-api/container-groups/create-container-group), readiness, stop and [delete](https://docs.salad.com/reference/saladcloud-api/container-groups/delete-container-group). One replica reads tasks over outbound HTTPS. This does not depend on the hosted queue. Keep CR-SAL-003 separate.

## Hosted queue probe on 18 December 2026

CR-SAL-004 checked the [queue identity](https://docs.salad.com/reference/saladcloud-api/queues/get-queue), [create job](https://docs.salad.com/reference/saladcloud-api/queues/create-job), [observe job](https://docs.salad.com/reference/saladcloud-api/queues/get-job) and [cancel job](https://docs.salad.com/reference/saladcloud-api/queues/delete-job) contracts. The controller sends the Salad API key only to the project API and rejects redirects. The input contains a random correlation UUID. No webhook, lease, asset URL or user payload. The internal transport has no CLI. Later supervised attempts are recorded below.

Use a dedicated, preverified queue, a private persistent journal, a trusted session with automatic retries disabled and one operator. Each queue name within its project and each immutable queue ID permit one submission attempt per journal. The journal must survive restart. A missing reply or mismatched input leaves an unresolved intent. Stop and reconcile privately before any further trial. Replacing the journal defeats this protection. A lookup and subsequent mutation are separate calls. Prevent concurrent replacement of the queue.

Check the returned status again after cancellation. A running job can outlive the request. A succeeded job cannot establish frame validity. [Queue limitations](https://docs.salad.com/container-engine/explanation/job-processing/job-queues) include immediate retries, delayed loss detection and workers continuing during shutdown. Deleting the queue can disconnect running groups and discard pending jobs. The probe never does that. Always account for the group independently.

CR-SAL-003 still needs hosted delivery and replay verification. Keep the existing outbound controller for supervised rendering. A hosted queue trial must test late delivery and cancellation against a public fixture before considering adoption.

## Loopback delivery on 18 December 2026

CR-SAL-005 tested the [Salad Job Queue Worker](https://docs.salad.com/container-engine/how-to-guides/job-processing/queue-worker) HTTP contract locally with a simulated SDK. The SDK itself has not run. It needs a compatible container and startup supervision. The production submission path continues to use outbound storage.

The internal probe generates a unique random marker before submission. Pass its delivery_digest() to Channel.prepare as delivery_sha for one public Salad frame. This packages the loopback entry point and passes only the SHA256 digest in CR_DELIVERY_SHA. Submit once using the same probe instance. A new instance has a different marker. Loss before submission requires operator review. Never start a second worker to test an uncertain receipt.

* The proposed SDK connects locally on port 8080. Check GET /ready before delivery only. The serial worker cannot respond while rendering. Never use this endpoint for liveness. Send the JSON input with Content-Length and Salad-Job-Id to POST /render. The first matching delivery binds the job UUID for subsequent replies. Verify actual SDK addressing, framing, readiness and retries before a trial. Keep ingress disabled and logs at error level. Higher SDK log levels can include job inputs.
* Only the matching marker can trigger the dedicated private task channel. The request cannot choose a frame, script, URL or output destination. Keep the marker private. This authenticates possession of the trigger within one process. It cannot establish the host's integrity or prove the caller is Salad.
* A serial server attempts one Blender invocation. The existing worker verifies inputs and device, renders one request and uses conditional uploads. A 200 reply confirms only that the upload routine returned. Controller verification remains mandatory even when a prior object already existed.
* Redelivery in the same process returns its cached result until expiry. An ambiguous failure stays failed. Never grant another lease based on a queue failure alone. A restart loses this cache. The controller must fence stale assignments, inspect prior uploads and retain the independent group deadline. The process timeout cannot stop provider billing.

No hosted deployment is enabled. Require separate approval for a live group, queue, public inputs, storage operations and spending. Confirm independent shutdown, late upload recovery, actual charge and resource absence before changing D20.

The pinned [SDK forwarding code](https://github.com/SaladTechnologies/salad-cloud-job-queue-worker/blob/73d7a3c80a73f26339194e024cb47c8501c67f75/internal/workers/workers.go#L115-L127) passes the input to localhost. Its [HTTP executor](https://github.com/SaladTechnologies/salad-cloud-job-queue-worker/blob/73d7a3c80a73f26339194e024cb47c8501c67f75/cmd/salad-http-job-queue-worker/main.go#L66-L94) supplies the JSON and job ID headers. It treats most 4xx responses as successful output. Return 503 for invalid or expired requests and 500 for uncertain render outcomes. Allow for all four delivery attempts even on permanent failures. Confirm the deployed SDK revision before use.

## Hosted attempt on 18 December 2026

The [supervised queue exercise](../benchmarks/HOSTED.md) verified connection configuration, job cancellation and independent group deletion on the corrected attempt. No queue delivery was observed. A running group and a successful submit are insufficient evidence of SDK readiness. The [SDK](https://github.com/SaladTechnologies/salad-cloud-job-queue-worker/blob/b788070320afda986fb58a281b9f8ecfd4ef8b3d/internal/workers/workers.go) checks instance readiness, acquires a workload token and opens a job stream. Never forward unfiltered SDK logs. The [provider logs](https://docs.salad.com/container-engine/explanation/container-groups/container-logs) did not establish which stage failed. Keep queue execution disabled in the CLI.

### Private SDK diagnostics

CR-SAL-006 adds a standalone [stage filter](../../../../lib/blender/salad_sdk.py). It accepts the combined standard output and error of the pinned SDK through a private binary pipe. Use `SALAD_LOG_LEVEL=info` only with both streams captured from process start. Never send the raw stream to container logs, a file or a second consumer. Drain the pipe continuously and supervise the SDK separately. Use the existing process deadline even if the filter exits. No cloud launcher enables this automatically.

The filter emits each recognised stage once and discards everything else. It handles long lines in bounded chunks. A disconnected pipe, changed SDK format, process restart or forged line makes these hints unreliable for accounting, image acceptance or deletion. The isolated Linux image with networking disabled returned only `started`, `status_failed` and `stopped`. Live readiness and redelivery remain unverified.

## Queue membership on 18 December 2026

The [Get Queue contract](https://docs.salad.com/reference/saladcloud-api/queues/get-queue) describes attached groups in `container_groups`. During the [diagnostic retry](../benchmarks/HOSTED.md#diagnostic-retry), this array was empty even though the group reported the expected connection. Await the [support](https://docs.salad.com/support/contact) response before another paid attempt.

CR-SAL-007 changes the internal probe call to `submit_once(group_id=handle)`. Supply the UUID from the trusted group creation receipt. Before recording intent, require the dedicated queue to list only that group with one replica, the expected queue name, port 8080 and path `/render`. If this fails, inspect attachment under the existing deadline. Do not create another group. A lost POST reply still requires reconciliation. Cancellation and observation still check the queue and job identities if the group disappears.
