# Distributed Blender rendering

## Accepted scope on 18 December 2026

D75 accepts the [supervised public controller](FINAL.md) against the criteria below. An operator approves each start, monitors cleanup and initiates recovery. The optional native queue, final financial settlement and unattended qualification are separate milestones. Preserve unresolved commitments and report historical uncertainty. The broader design below remains the target for future work.

This is the project contract. [Assessment](ASSESSMENT.md) describes the checkout. The design below is proposed. [Roadmap](ROADMAP.md) defines delivery gates and [backlog](BACKLOG.md) holds evidence.

Optimise total attributable USD per unique validated frame and elapsed time through local delivery, subject to quality, trust and spending limits. Preserve local rendering, studio sessions, existing cloud endpoints, audio and clip consumers. Start with one provider per run and allow sequential fallback with explicit authorisation. Exclude concurrent mixed fleets, deadline scaling, local or hybrid pools, Unreal, interactive workstations, generative tasks, dashboards and new marketplaces from this release.

## Job v1

A controller on the user's machine resolves the existing shot spec into an immutable JSON document. Keep it alongside a private SQLite database under a persistent project directory outside disposable scratch space. Separate three parts.

* Identity includes schema version, job UUID, UTC creation time, project, scene, toolkit revision, compiler version, source and compiled SHA256, dependency manifest and Blender build plus worker image digest.
* Picture includes named scene and camera per inclusive shot span, explicit required frame numbers, FPS, resolution and scale, Cycles, samples, adaptive threshold, seed policy, denoiser, colour settings, alpha, motion blur, output format and depth. Start with PNG. Record baked or independent status. Hash canonical resolved picture and content together. Bind each output to that hash, shot and absolute frame. Reject unknown versions, duplicate keys, invalid ranges, missing inputs, unsupported scripts and unbaked state. Do not silently convert EEVEE.
* Execution includes destination, acceptable GPU backends, minimum VRAM with headroom, CPU/RAM needs, sensitivity, provider and region allowlists, optional model, policy, maximum workers, batch size, hourly GPU ceiling, total and project USD limits, maximum wall time, provisioning and idle limits, lease duration, retry limit and optional UTC deadline. All cloud vendors are optional. Empty provider and region lists together with zero USD caps disable cloud use. Otherwise validate finite positive caps and nonnegative retries. Keep approval and actual hardware in separate attempt records. A provider change preserves the picture hash. A picture change creates new work.

## Control and recovery

1. Add opt-in batch operations to the existing Blender CLI. Plan offline with dated snapshots or report missing inputs. Show exclusions and uncertainties in text and JSON. Only explicit submission with approved providers, transfer scope, spend and time may create resources. Never infer consent from configuration.
2. Use a single local scheduler and transactional SQLite updates. Persist job, frames, lease generations, attempts, workers, provider handles, reservations, price snapshots, costs and redacted events. Jobs move from created through validation, packaging, queued, provisioning, rendering and finalising to completed, failed or cancelled. Track cleanup independently until verified.
3. Adapters report capabilities, quotes, status, logs, usage, cancellation and reconciliation. Distinguish managed calls from rented workers with explicit create, ready, dispatch and destroy. Declare model selection, effective concurrency, interruption, regions, scaling, container, storage, price and timer support. Unknown capabilities cannot satisfy a hard requirement. Keep account authentication on the controller.
4. Lease small batches dynamically to available workers. Renew by heartbeat or bounded provider polling. Persist pending, leased, rendering, uploading, validating, completed, retry pending and failed states. Expire stale leases, increment generation and retry only outstanding frames with bounded backoff. Count provider retries too. Pause on ambiguous allocations. On OOM reconsider fit within approval. Never lower quality.
5. Verify the input tree on arrival. Check Blender build, backend, device and driver. Reject CPU fallback. Set absolute frame and camera, verify resolved settings, emit timing, memory and diagnostics and return one image per completed frame. Isolate attempts. Clean temporary data and exit on cancellation or expiry.
6. Only the controller publishes. Decode each staged file fully under size limits, verify format, dimensions, channels, frame identity and digest. Keep immutable blobs. Commit the winning pointer only for the current lease in a transaction. Rebuild local sequence links from committed pointers. Recover valid interrupted transfers before issuing new work. Ignore stale or duplicate receipts. Revalidate on restart and before assembly. Requeue missing or corrupt outputs. Require exact ordered coverage, preserve FPS, audio, alpha and QC.
7. Cancel by stopping new leases, invalidating outstanding writes, draining or cancelling calls, deleting owned rentals and checking absence. Reconcile all pages by unique name and ID on restart. Keep unresolved reservations and expose cleanup errors even after cancellation. A timer may leave disk charges.

## Economics and operations

Filter by trust, geography, backend, memory, capacity, rate, deadline and remaining budget before ranking. Compare worker counts using measured batch makespan, startup, loading, transfer, idle tails and observed failure overhead. Cheapest minimises expected total cost, fastest minimises elapsed time, balanced initially gives equal weight to cost and time divided by their respective best feasible values with failure overhead included. Manual restricts candidates without relaxing limits. Explain provisional inputs. No feasible plan means no launch.

Reserve worst permitted worker time at capped rates plus bounded CPU, RAM, disk, requests, network, retry and cleanup exposure before dispatch. Include outstanding commitments and prior failed attempts. Refresh stale quotes, recheck allocated terms, stop early with a cleanup margin and require fresh approval to raise any limit. Caps are best effort where termination or billing lags. Keep estimated, reserved and posted amounts distinct. Replace matching estimates as charges settle. Never add a reservation to its own charge.

Status, logs, report, resume, cancel and resource audit must work from durable IDs. Show worker health by provider and GPU, completed, outstanding and failed counts, retries, throughput, ETA, GPU hours, idle and wasted time, elapsed time, projected and incurred costs versus budget and settled cost per valid frame. Zero valid frames means unavailable. Attribute shared charges once. Retain currency, timestamp, source and billing assumptions.

## Release criteria

Demonstrate an assembled animation, recovery without manual frame tracking, complete validated coverage, preservation of every still-valid frame, no unresolved orphan, automated regression and fault tests, and documented operation and security review. Compare matched workloads including failures and explain savings or limitations. Require one viable new provider or evidence rejecting both. Record decisions, validation, costs and handoff before closing required tasks. Aim for 10 workers, 30 to 60 percent savings and estimates within 20 percent on comparable established jobs. Ten overlapping workers were demonstrated on the public sample. Savings and estimate accuracy remain unproven. See the [release review](RELEASE.md).

## Implemented offline interface

[RenderJob](../../../tools/blender_job.py) implements the v1 document. See [fixture()](../../../tests/python/test_blender_job.py) for every field. The resolver accepts the compiler report plus project, inputs, settings, execution and optional ascending absolute frames. Pass final render-mode metadata. Existing review presets cannot supply it.

```python
from blender_job import RenderJob

job = RenderJob.resolve(checks, project=project, inputs=inputs, settings=settings,
                        execution=execution, frames=[49, 181, 334])
restored = RenderJob(job.json_text)
assert restored.picture_hash == job.picture_hash
```

The example assumes the tools directory is on the Python path. Use the JSON text for persistence and to_dict() for a detached view. The complete source timeline must start at one with no holes. Omitting frames selects all renderable shots. An explicit subset may be sparse. A built_only span occupies timeline space and cannot be selected. A missing camera name defaults to the compiler's shot ID. Preserve an explicit camera name when available.

The batch files field maps relative asset paths, including the compiled blend, to SHA256 digests. The optional picture.exposure_by_frame map uses canonical decimal frame numbers as keys. Values override the base exposure for those frames and participate in picture identity. Existing v1 jobs without overrides keep their hash. The controller must supply actual hashes and an independence declaration. The validator checks the document only. It cannot verify file bytes, baking, effective runtime settings, account permissions or available funds. The stored USD limits are constraints and confer no approval. Worker preflight, storage verification, budget accounting and dispatch remain separate tasks.
