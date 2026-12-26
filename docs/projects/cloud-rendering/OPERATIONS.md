# Blender batch operations

Try the [six-frame quickstart](QUICKSTART.md) for a complete local film. Run from the root with a trusted shot spec. The quickstart runs locally. **The supervised submit command can rent a GPU and transfer assets.** See [optional setup](research/setup.md) for separate read-only checks. The [accepted scope](FINAL.md) covers supervised public use only. The existing studio remains available. Check stock and obtain spending approval before dispatch. Keep Vast starts on hold pending live CLI qualification. Read [submission safeguards](#submit-one-supervised-public-worker) before any approved trial.

```sh
uv run tools/blender_render.py batch providers
uv run tools/blender_render.py batch prepare examples/blender-disk-panic/spec.json \
  --engine cycles --res 320x180 --out scratch/demo-batch --config config.json
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json
uv run tools/blender_render.py batch gpus offers.json
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json --offers offers.json
```

Preparation uses the final compiler settings, stores the blend, checks, still points and sound events, reopens it locally and records the external files. Use a new directory. Use a durable private location instead of scratch for real work. A check failure or unsupported dependency leaves diagnostics but no job. A spec with a picture or a video on a screen, phone or card is unsupported here, because the file sits outside the job folder. [Pack a copy](../../blender-cloud-studio.md#which-path-for-a-slow-render) for pictures. Videos have no route. Remove the frames field for a full timeline. Configuration example for an offline comparison with a placeholder image digest follows.

```json
{
  "project": "demo", "toolkit_revision": "example", "independence": "independent",
  "image_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "frames": [1, 2, 3],
  "execution": {
    "providers": ["runpod"], "regions": ["EU"], "sensitivity": "public",
    "destination": "frames", "strategy": "balanced", "backends": ["OPTIX"],
    "vram_gib": 16, "ram_gib": 16, "cpu_cores": 2, "batch_size": 1,
    "max_workers": 2, "max_seconds": 600, "provision_seconds": 180,
    "idle_seconds": 60, "lease_seconds": 120, "max_retries": 1,
    "max_hourly_usd": 1, "budget_usd": 2, "project_budget_usd": 8
  }
}
```

For **local only**, change the example to `"providers": [], "regions": []` and set max_hourly_usd, budget_usd and project_budget_usd to 0. Keep the placeholder digest and the other fields. This rules out every cloud offer. No account, vendor SDK or uploaded image is needed.

Offers are a local JSON array. Use sanitised snapshots without credentials. The example uses synthetic USD rates and a short validity interval. An expired example will be rejected. Use a fresh measured snapshot for a real estimate. The extra hourly rate includes CPU, memory and disk. Fixed costs cover the entire job. Transfer seconds are per worker. The retry fraction estimates wasted frame time. Worker estimates conservatively include idle time through the slowest batch.

```json
[{
  "provider": "runpod", "gpu": "4090", "backend": "OPTIX", "region": "EU",
  "vram_gib": 24, "ram_gib": 32, "cpu_cores": 4, "capacity": 2,
  "gpu_usd_h": 0.9, "extra_usd_h": 0.01, "fixed_usd": 0.02,
  "currency": "USD", "source": "synthetic",
  "retrieved": "2026-12-17T00:00:00Z", "expires": "2026-12-17T00:15:00Z",
  "startup_s": 50, "load_s": 5, "transfer_s": 10, "idle_s": 5,
  "retry_fraction": 0.1, "seconds_per_frame": 7
}]
```

All plans are provisional. No supplied offers means unknown prices. Inspect rejected entries, especially missing rates, placement, capacity and time limits. Manual mode requires one provider and an explicit gpu. The planner makes no network requests.

## Local reference and recovery

With the example above, substitute a full timeline before attempting film assembly. Use Blender 5.3.0, FFmpeg and ffprobe. Pass the same immutable job path to every command.

```sh
job=scratch/demo-batch/job.json
uv run tools/blender_render.py batch benchmark "$job"
uv run tools/blender_render.py batch reference "$job"
uv run tools/blender_render.py batch status "$job"
uv run tools/blender_render.py batch logs "$job"
uv run tools/blender_render.py batch resume "$job"
uv run tools/blender_render.py batch report "$job"
uv run tools/blender_render.py batch assemble "$job"
```

For local reference and resume, exit zero requires COMPLETED. A failed or cancelled render exits 2 and still reports its state. Status, logs and report remain available for diagnosis.

Benchmark records fresh, persistent and reverse CPU passes separately. Reference uses reference.sqlite and a blobs directory beside job.json. Keep these together on a private local filesystem. Resume checks stored hashes and repairs missing outputs within retry and time limits. After a crash wait for outstanding leases to expire. Use `batch cancel "$job"` to stop the reference permanently. Start a new job after cancellation. Sparse pilots cannot produce a complete movie. Use `assemble "$job" --clips` for whole selected shots. Sound and frame timing use the compiler metadata.

Use only trusted, independently renderable scenes. Local package support does not authorise upload. Keep marketplace trials restricted to the approved public fixture. Object storage uses simulated S3 in tests. Revocation prevents accepting a returned attempt, but already issued signed links remain usable until expiry. For durable cleanup pass the submitted job's Journal as the journal argument to PrivateStore. Use that same journal, job and bucket across restarts. Call revoke on each completed or abandoned attempt before discarding its lease. It records a fence before remote deletion. Call sweep_revoked on restart and at least 660 seconds after revocation. Check that pending is zero. Repeat on errors and after any in-flight writes finish. A verified HEAD absence is a point-in-time check. Keep the journal for later sweeps. Without the journal, revocation is in memory only. This helper covers attempt PNGs. Input retention and other staging keys require separate cleanup.

Never put tokens or signed URLs in offer snapshots. Use plain source labels. The studio allocation lock still permits one live Pod at a time. Do not run studio lease tests during a rental. Failed termination or an ambiguous create requires reconciliation before another rental. See the [pilot](benchmarks/PILOT.md).

## Authored Cycles scenes

Use the configuration above with a new output directory. This operation is local. It reads a trusted blend with automatic script execution disabled. Review the files in job.json before considering any transfer.

```sh
uv run tools/blender_render.py batch package path/to/scene.blend --out scratch/authored --config config.json
uv run tools/blender_render.py batch plan scratch/authored/job.json
uv run tools/blender_render.py batch reference scratch/authored/job.json
```

* Use a saved active camera, a timeline starting at 1 with unit steps, integer fps and the supported Cycles PNG settings, with RGB colour unless the background is transparent. For multiple cameras supply a config shots array of objects with id, camera and inclusive frames covering the timeline. Assembly uses silent metadata for authored files. It does not import Blender sequencer audio or generate still-surface probes. Toolkit specs keep the existing sound and assembly path.
* Keep all unpacked assets below the blend directory. Use Blender relative paths, including inside linked libraries. Blender resolves each library base. The controller copies only discovered files, preserves layout and checks SHA256 after reopening. Supported extensions are in blender_job.ASSET_SUFFIXES. Symlinks, missing assets and paths outside the package fail preparation. Use simple ASCII filenames for Pod transport.
* Use independent for stateless scenes. For supported point caches set independence to baked, bake every frame to Blender's local disk cache and keep the original filename. The controller expects the blendcache directory and BPHYSICS header for every required file. This verifies presence and transfer integrity. Check representative frames for correct simulation behaviour. External cache directories, fluid, dynamic paint, ocean, simulation nodes, tiled textures and file sequences need conversion first. All particle systems require disk bakes, including static hair. Prefer a single geometry cache where suitable. Embedded executable text and external scripts are unsupported. This is a trusted-input workflow and cannot prove that arbitrary add-ons or procedural scenes are self-contained.
* Both prepare and package check every requested frame without rendering. Animated exposure is captured in the picture hash. Unexpected changes to other tracked settings or cameras stop the job. The Pod adapter repeats the check locally before reservation. The local check allows 120 seconds plus one second per selected frame. Failed attempts can leave diagnostics in the output directory. Retry in a new directory. Existing v1 jobs keep their original interpretation.

## Recover a queued upload

The offline controller contract in tools/blender_queue.py expects an existing Journal lease and a PrivateStore backed by that same journal. No live vendor queue is connected. Keep account credentials on the controller. Authenticate the worker and bind its callback to the assigned lease before invoking this API.

1. Call QueueTransfers.issue with the lease, PNG SHA256 and byte count. Persist the declaration before returning the scoped PUT URL. Allow four grants per lease including the initial one. The worker must retain the exact bytes for retries.
2. Use lib/blender/frame_upload.py with a monotonic deadline. It retries transient failures twice with the same conditional write. A 412 response can follow a lost acknowledgement. Only collect on the controller can accept the stored frame. Never log the URL. Socket timeouts apply per operation. Use an external worker watchdog for a wall-clock limit, including DNS and stalled uploads.
3. Call collect with the original lease. Acknowledge accepted deliveries. Poll pending transfers within the lease. Discard fenced results. Do not retry a create operation in response to a transfer failure.
4. Call recover after a restart or cancellation and before claiming new work. Investigate local io_failed and remote cleanup_failed and repeat the call. A completed frame remains committed even if deletion fails. Expired work consumes the normal retry budget on the next claim. Sweep revoked objects after grant expiry as described above. Live integrations still need a service timer, authenticated message handling and provider resource reconciliation.
## Read-only discovery and selection

These commands query catalogues and print JSON. They never reserve workers or upload inputs. Replace the job path with a prepared job. The original positional offer file and offline plan commands remain available.

```sh
uv run tools/blender_render.py batch gpus --live --providers vast salad
uv run tools/blender_render.py batch gpus --live
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json --live
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json --live --scenario fireside
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json --live --history reviewed.json
```

Set the following execution fields in the configuration above for an approved public example. Keep the existing budget, memory, CPU and time limits. Choose a strategy before preparing the job.

```json
{
  "providers": ["salad", "vast", "runpod", "runpod-community"],
  "regions": ["ANY"],
  "sensitivity": "public",
  "backends": ["CUDA", "OPTIX"],
  "strategy": "balanced",
  "gpu": "4090"
}
```

* Omitting the provider filter on gpus checks all supported configured accounts. Live plans contact only the job allowlist. Missing configuration or a failed catalogue appears under skipped. Empty provider and region lists disable live queries. Keep projects private unless every included asset has public trial approval.
* Live discovery covers desktop RTX 4090, one GPU per worker. The two marketplace pilots used CUDA. RunPod uses OptiX. ANY permits all locations for public jobs. Marketplace placement is unknown, so specific location lists exclude it. Private jobs require explicit Secure placement. Modal and other GPU models still use priced offline snapshots. See [setup](research/setup.md).
* Compare best, fallback, choices and rejected. The fallback is the highest-ranked qualifying alternative provider. It does not create a replacement. A provider with missing timings cannot win by price alone. Cheapest minimises total USD. Fastest minimises elapsed time within limits. Balanced gives equal weight to relative cost and time. Manual pins one provider and GPU. The plan includes the busiest batch, cold starts, retry allowance, worker count and transfer estimates.
* Bare live mode reports inventory and missing data. The explicit fireside scenario applies [benchmark](benchmarks/FINALISTS.md) timings to the selected frame count for illustration only. It also uses the three-frame Secure pilot. Community lacked usable results. The scenario includes the pilot R2 allocation per marketplace worker, and for Vast, 0.003 GB down per worker and 0.2 GB up per 30 frames. Actual mailbox transfers and polling differ. Do not treat this as a forecast or spending authority.
* For a workload-specific model use a reviewed report with eligible_for_prediction true, the exact picture_hash, gpu (for example 4090), backend, frames and runs in the finalist format. Each complete run must provide elapsed_s and passing ordered frames with render_s and optional upload_s. Supply ancillary entries per matched provider with nonnegative USD estimates named fixed_usd, worker_usd and output_usd. The latter is per frame. Use a single backend per report. No committed pilot is eligible for automatic prediction. Do not change eligibility solely to bypass this check.
* The timing model takes medians across full runs and within each run. Residual time includes provisioning, asset download, load, polling and teardown. It adds elapsed time from incomplete runs per valid delivery as a conservative allowance. Salad estimated billable time excludes initial allocation and download when running events are present. All estimates remain provisional. Quotes expire after two minutes. Host counts and successful placement can change.

## Submit one supervised public worker

This is a supervised trial interface. **Applying approval can upload assets and incur charges.** General release and unattended operation remain on hold. Obtain explicit authority for this exact public job, account, storage location, cost, recovery host and cleanup plan. Keep an independent operator available to terminate the rental. Checkpoint delivery stores evidence only. Never send private assets.

1. Prepare an independently renderable public job with [the pinned image](../../../tools/blender_channel.py), CUDA, GPU 4090, region ANY, max_workers 1 and max_seconds at most 600. Use a single private controller directory (0700) and authoritative journal per provider for the entire spending period. Never replace a ledger or use another path to bypass holds.
2. Verify membership and [recovery access](research/setup.md#optional-vast-recovery-access) for the selected provider. Check [R2 placement](#recover-transfers-without-renting-a-worker). Configure a fresh private [receiver slot](#restrict-receiver-access) with a new random scope, fixed provider and trusted SSH profile. Keep the profile and request private (0600). Independently record account, bucket, job ID and scope.
3. Use a request file like this synthetic example. Replace the expired timestamp with a UTC expiry covering the maximum job duration and no more than one hour ahead. For Salad use provider salad and the organisation/project string for account. For Vast use provider vast and the positive integer user ID. Never put API keys in the request.

```json
{
  "provider": "salad", "account": "example-org/example-project",
  "ceiling_usd": 1, "expires": "2026-01-01T10:00:00Z",
  "storage": {"account_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "bucket_name": "example-render"},
  "recovery": {"scope": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "alias": "checkpoint-salad",
               "profile": "/absolute/private/ssh-profile"},
  "terms": {"startup_s": 90, "load_s": 5, "transfer_s": 8, "idle_s": 2,
            "seconds_per_frame": 6, "retry_fraction": 0.1, "fixed_usd": 0.06, "bounded_extras": true}
}
```

Use measured timings for the specific workload. Independently bound all ancillary costs in fixed_usd, including retries, bandwidth, disk, requests and cleanup. Do not set bounded_extras unless verified. The ceiling applies cumulatively to the whole journal. Limits are best effort when termination or billing lags.

```sh
uv run tools/blender_render.py batch submit "$JOB_JSON" --request "$REQUEST" --journal "$JOURNAL"
```

Review the offline hold, existing commitments and job identity. A successful preview makes no network requests and cannot confirm available capacity, ownership or sufficient runtime. With explicit spending and upload approval only, apply the reviewed digest once.

```sh
uv run tools/blender_render.py batch submit "$JOB_JSON" --request "$REQUEST" --journal "$JOURNAL" --approve-start "$DIGEST"
```

Stay online. The controller checks both access keys, empty inventory, account, live offers and the R2 destination. It consumes the scope before staging. A failed call may already have uploaded data or started a worker. Never blindly retry. Inspect [status and logs](#read-controller-journals), [cancel if needed](#cancel-a-supervised-marketplace-job), [audit](#audit-marketplace-resources) and [recover transfers](#recover-transfers-without-renting-a-worker). Even a completed render can have pending expiry sweeps and unsettled costs. Confirm absence independently and archive receiver evidence before retiring the slot.

To resume a recoverable partial render, use the same job file and journal with a fresh receiver scope and fresh approval. Reconcile open workers and uncollected transfers first. Pending sweeps of already revoked grants on the bound endpoint can coexist with a new lease. The controller revalidates committed images and reuses the remaining job time and budget. A cancelled job is terminal. A missing receipt with positive exposure blocks further submission on that ledger.

## Marketplace controller boundary

The internal run_worker entry in tools/blender_market.py handles one supervised public allocation. It requires a submitted job, matching explicit approval, aggregate Budget, fresh provider quote, independently bounded ancillary total and Channel bound to a private store with the same Journal. The supervised submit command shares its single worker loop and dispatch lock. A plan alone cannot start a rental. The controller checks placement, local preflight, quote terms and budget before creation. Only a pinned Blender 5.3 image is supported. Input assets use project-scoped content hashes. The controller distributes scoped links and immutable worker code, never account credentials.

The disposable process reads a controller task object over HTTPS. It checks hashes, Blender build and CUDA device. It declares the digest and size of each result before receiving a conditional PNG upload URL. The controller validates the upload and commits it under the lease. Polling, startup and transfer consume the ten-minute channel limit. Set lease_seconds to cover a frame and initial worker loading. A longer job needs another approved worker. The runtime limit inside the container cannot terminate a rental.

On interruption inspect the worker journal. Use blender_market.reconcile with the original journal and provider. Match the exact name and recorded provider ID. For a lost receipt, only a durable market_submissions entry permits adopting one exact match to the random name checked free before submission. Ambiguous, renamed or invisible workers keep the hold and block another start. Never repeat the create. For Vast, delete the recorded ID even during inventory lag unless ownership conflicts. For Salad, wait for the exact group identity before deletion. Confirm five consecutive absent polls after the deletion request. After confirmed termination use Channel.clear for its task, code and input-link objects, recover pending outputs and sweep expired grants. Keep the private input cache under project retention policy. The POSIX watchdog in tools/blender_watchdog.py starts in a separate session before submission. It monitors the controller pipe and the reservation deadline and reopens the same durable SQLite journal. Keep the workstation powered, online and awake. A local watchdog cannot survive a host outage. If it reports a failure, check the provider console and the journal before exiting. Keep the reservation until cleanup is verified. Record posted charges separately. Never infer zero spend from absence. Keep vendor queues, unattended fleets and private workloads disabled.

## Read controller journals

Pass a job UUID from the controller and the matching local SQLite file. Without --journal the original job.json commands still use reference.sqlite. These three commands work offline and never contact a provider. Omit --text for JSON.

```sh
uv run tools/blender_render.py batch status "$JOB_ID" --journal "$JOURNAL" --text
uv run tools/blender_render.py batch logs "$JOB_ID" --journal "$JOURNAL"
uv run tools/blender_render.py batch report "$JOB_ID" --journal "$JOURNAL" --text
```

### Interpret worker time and projections

The JSON report and status views include estimated_gpu_hours, unleased_s and failed_only_s per worker and for the job. The text view shows the totals. Each worker reserves one GPU. Hours sum the intervals from reservation to confirmed closure or the observation time. An unused, released intent contributes zero. Missing allocation evidence leaves the time unknown. These measurements cannot establish GPU utilisation, provider billing duration or the exact time spent idle.

* unleased_s covers time outside assigned frames, including provisioning, gaps and teardown. Lease time stops at expiry even when the controller notices a lost worker later.
* failed_only_s counts time with failed leases and no concurrent successful or still open lease on that worker. The existing estimated_failed_lease_usd prices the union of failed leases, including overlap with successful work. Both are subsets of the reservation. Never add either to the total.
* estimated_compute_per_frame_usd divides the job's compute estimate including failed workers by the validated frame count. Combine separate failed jobs once for campaign comparisons. A job report cannot infer related attempts in other jobs. A priced intent awaiting a receipt contributes to the running reservation estimate but leaves compute per frame unknown.
* projected_compute_usd adds the current ready and busy worker rates over the throughput ETA to the compute estimate to date. Assume unchanged capacity and speed. Future teardown, new workers, retries beyond the observed rate and ancillary charges are outside this projection. A closed worker with prior leases invalidates the throughput assumption for a replacement wave. Missing throughput, unpriced workers, expired open leases, terminal failures, pending cleanup or insufficient remaining time prevent a live projection. Completed jobs with closed workers show the final compute estimate. Use only settled_per_frame_usd for verified final costs.

### Cancel a supervised marketplace job

Use the active controller's original writable journal and job UUID. Never use an exported copy. This command applies to public Salad and Vast jobs after the first reservation. Verify the target with status first. Cancellation is terminal.

```sh
uv run tools/blender_render.py batch cancel "$JOB_ID" --journal "$JOURNAL"
```

Cancellation ends outstanding leases and blocks further reservations. Valid completed frames and cost holds remain intact. The controller and local watchdog handle provider teardown. The command itself performs no network calls. Keep the controller running through cleanup. If it is lost, use [host loss recovery](#if-the-controller-host-is-lost).

Exit 2 with CANCELLED means the journal still has active workers, unconfirmed rentals or pending storage cleanup. Inspect worker status, check the [provider inventory](#audit-marketplace-resources) and complete outstanding transfer recovery and expiry sweeps. Repeat the command to check the journal after cleanup. Exit zero confirms only journal cancellation with no recorded outstanding cleanup. It cannot certify provider absence or billing. A terminal COMPLETED or FAILED job stays unchanged and returns 2.

### Read job costs

Open workers include cleanup holds. Check the last journal update and deadline before reconciling. This view cannot confirm provider inventory. ETA extrapolates from completed frames and elapsed job time. It excludes later cleanup. Failed and cancelled jobs have no ETA.

Committed USD sums the larger of each hold and posted amount for this job. Compute estimates apply the quoted hourly rate including hourly extras to the full reservation interval through closure or now. This can include nonbillable preparation, waiting and cleanup. It excludes fixed charges, object storage and network traffic. Failed lease estimates are a subset, excluding startup. Unknown rates, including earlier journals, remain unknown. Posted totals require a receipt from every worker. Record verified final attributable amounts with Budget.settle after closure. A later higher bill invalidates settlement. Settlement never frees a hold. Cost per valid frame includes failed allocations. A zero denominator has no price.

## Supervised pairs

The internal blender_pair.run_pair accepts one approval, a public job with max_workers set to two, two fresh quotes from the same provider, per-worker terms and a Channel. Use the same private journal for all trials under one provider cap. Use a thread-safe storage client. Keep batch_size small enough for two available batches. Check the [paired drill](benchmarks/PAIR.md) before considering a repeat.

The controller locks the journal for marketplace dispatch and rehearses both reservations on a snapshot. Each actual start must independently pass a fresh quote and the real budget transaction. The first receipt unlocks the second request. Provisioning can overlap. A changed offer can still leave one billable worker to clean up. One worker waits at most idle_seconds for its partner after readiness. Both claim a batch before either renders. Later claims are dynamic. Only the coordinator finalises after both return. No automatic replacement is authorised by a failure.

On interruption, check both workers and reconcile by exact name and receipt. Preserve all holds. Queue recovery skips active owners. Wait for worker teardown before recovering abandoned uploads. Inspect completed frames and outstanding leases, then choose a single worker if only one batch remains. A missing creation receipt and empty inventory still require operator review. Never invent a receipt or change an uncertain hold to zero. A console check must include the correct provider account, time range and exact private label from the journal.

If a worker fails after both have started rendering, the survivor may claim pending work within its existing reservation, deadline and retry limits. A failed call can leave a completed job. Inspect status and worker cleanup before resuming. A worker that already ran out of work will not restart. Locks and holds cover one journal on one host. Separate provider journals require separate approval limits and independent checks.

## Reservation headroom

Use the original single-provider controller journal. This offline calculation opens it read-only and needs no credentials. Supply the actual approved ceiling. The example uses the [rehearsal assumptions](benchmarks/FLEET.md).

```sh
uv run tools/blender_render.py batch headroom --journal "$JOURNAL" --provider salad \
  --ceiling-usd 5 --workers 10 --seconds 600 --hourly-usd 0.90 --fixed-usd 0.60
```

The hourly argument includes all hourly extras. Fixed USD covers one worker's bounded ancillary costs. Each full-duration hold rounds up to micro-USD. The journal contribution sums the larger of each hold and posted charge, including closed rentals. Settlement does not release a hold. Never pool journals, substitute an empty journal or raise a ceiling to make a plan fit.

The JSON fields fits_budget and requires_reconciliation are independent. Check both even when the command exits successfully. A positive shortfall indicates the additional ceiling needed under those assumptions. This calculation cannot grant approval, validate a job deadline, check capacity or launch workers. The supervised marketplace controller accepts two or four live workers.

## Review shared input retention

For a project with several controllers, supply each authoritative journal once. Use the retention period agreed for the project. Seven days is an example.

```sh
uv run tools/blender_render.py batch retention --retain-days 7 \
  --journal "$SALAD_JOURNAL" --journal "$VAST_JOURNAL"
```

The report reads local journals only. It never lists or deletes remote objects. Each entry groups references to one logical project cache key across all supplied journals, regardless of provider or bucket. key_sha256 is the SHA256 of the UTF-8 object key. references counts job records, with repeated file content in one job counted once. Keep the report private. It contains stable identifiers.

One protected reference protects the whole key. The report flags active and failed jobs, missing times, open workers, outstanding cleanup and older journals without cleanup tables. It measures age from the latest job end, worker end or worker deadline. Only completed and cancelled references older than the chosen window can reach review_only. A missing input journal fails the report. An omitted journal or an independent project sharing a cache is invisible. The report cannot infer staging from a manifest or prove that legacy files have been cleared. Opening an old journal for writing can create empty cleanup tables. Verify historical staging separately.

Treat review_only as a shortlist for manual review. Before any retirement, stop writers, recheck all authoritative journals, confirm actual ownership, retention and backup requirements and obtain deletion approval. Never apply an age rule to a shared prefix or purge inputs as a side effect of worker cleanup.

## Recover transfers without renting a worker

After provider reconciliation, use the original trusted journal with the controller output store beside it. The CLI supports the toolkit's private R2 configuration only. It never uses public upload fallbacks. For other storage clients use the Python helper below.

New staging and dispatch with an HTTPS client exposing meta.endpoint_url commit its SHA256 fingerprint per job and bucket before transfer. Use the same endpoint string on restart. A failed initial upload can leave the binding in place. Never edit or remove it to retry. Check provider selection, region and asset rights before the first transfer. The fingerprint detects changes. It cannot certify the original placement or the identity of the current credential holder.

A preview with endpoint_verified true matched the expected R2 endpoint to the recorded fingerprint. False indicates unbound evidence such as a legacy journal or a test client without endpoint metadata. Do not infer the original account from today's settings. Use independent evidence for supervised recovery. Automatic dispatch refuses to attach an endpoint to historical transfers without a binding. Preserve the old job for recovery and use a new reviewed job for new work.

Create a private file (0600) from the independently recorded placement for the job. Include only these three fields. This example uses synthetic values.

```json
{"job":"00000000-0000-4000-8000-000000000001","account_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","bucket_name":"example-render"}
```

Preview one bucket locally. Check the target, job, recorded work and applicable request or transfer costs before approving. The preview does not load R2 credentials or connect to a provider. Older journals may store only the bucket name hash. If historical account or placement evidence is missing, stop and investigate.

```sh
uv run tools/blender_render.py batch recover-transfers "$JOB_ID" --journal "$JOURNAL" --scope-file "$SCOPE_FILE" --wait-seconds 660
```

To apply an approved preview, set R2_ACCOUNT_ID, R2_BUCKET_NAME, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY using the existing private toolkit settings. Use access restricted to the approved bucket. The configured account, bucket, standard HTTPS endpoint and client endpoint must match the placement file. Never put secrets in that file. Use the same options and supply the reviewed approval digest.

```sh
uv run tools/blender_render.py batch recover-transfers "$JOB_ID" --journal "$JOURNAL" --scope-file "$SCOPE_FILE" --wait-seconds 660 --approve-recovery "$DIGEST"
```

This can commit recovered frames and delete recorded worker files and attempt objects, including a repeat check on previously swept keys. It leaves shared assets intact. Exit 2 indicates pending work, another outstanding bucket or an error. Recheck status and preview again after an interruption or changed work. Use the independent placement for each remaining bucket. The digest checks consistency and does not establish access rights or spending authority.

### Schedule one expiry check

When only revoked upload targets remain, preview a separate sweep on the original controller. Use the same private scope and absolute paths. All workers must be closed, all attempts ended and all pending deliveries and worker files reconciled. The endpoint must already be bound. Resolve other outstanding buckets first. No additional wait is allowed.

```sh
.venv/bin/python tools/blender_render.py batch recover-transfers "$JOB_ID" --journal "$JOURNAL" --scope-file "$SCOPE_FILE" --sweep-only
```

Record run_after_unix and approval privately as RUN_AFTER and DIGEST. The timestamp rounds the latest expiry plus grace up to a whole Unix second. Check the controller clock. Set a single external invocation at or after this time. The digest covers this mode, the canonical journal path, the job, placement and every revoked token and expiry. It cannot approve the broader recovery command. Use the same trusted checkout and authoritative journal. Account for up to one delete and one absence check per outstanding target per pass, plus client retries.

On Linux with a running user service manager, one option is a [transient timer](https://man7.org/linux/man-pages/man1/systemd-run.1.html). Run from the repository root with the approved private R2 configuration available to that user. Keep paths and job metadata private. Never pass access keys to the timer. Use a valid numeric timestamp from the reviewed preview.

```sh
delay=$((RUN_AFTER - $(date +%s)))
if [ "$delay" -lt 1 ]; then delay=1; fi
systemd-run --user --on-active="${delay}s" --working-directory="$PWD" --unit="render-expiry-$JOB_ID" \
  "$PWD/.venv/bin/python" "$PWD/tools/blender_render.py" batch recover-transfers "$JOB_ID" \
  --journal "$JOURNAL" --scope-file "$SCOPE_FILE" --sweep-only --approve-recovery "$DIGEST"
```

Scheduling success only confirms registration. Inspect the service result with `journalctl --user -u "render-expiry-$JOB_ID.service"`. Require exit zero, ok true and pending zero. This transient timer can be lost on logout, reboot or host loss. On other platforms use an existing scheduler or invoke the same CLI directly. No scheduler is installed by the toolkit.

An early invocation exits 2 with pending work and makes no storage requests. Changed work or a busy journal also fails closed. Inspect failures before repeating within the approved request allowance. The same approved sweep skips successful receipts on restart. A complete replay makes no storage calls. Use a fresh full recovery preview for suspected writes after verification. The timer never collects frames, removes shared assets, launches workers or qualifies independent provider teardown.

### Recovery with a configured storage client

After provider reconciliation, use the internal Python helper with the original trusted Channel, writable authoritative journal, controller output directory and private storage client. Keep the same bucket, account and endpoint. Verify the endpoint fingerprint where recorded. Keep the controller online while waiting.

```python
from blender_channel import recover_transfers

result = recover_transfers(channel, wait_seconds=660)
if result["sweep"]["pending"]:
    raise RuntimeError("Repeat cleanup after expiry")
```

This helper takes the marketplace dispatch lock and requires every worker in the journal to be closed. It retries this job's recorded worker files, collects outstanding frame deliveries and sweeps eligible output and reply keys. The default wait is zero. Pass an integer up to 660 seconds for one additional pass after the earlier of the wait limit or the last recorded expiry plus grace. This limits sleep only. Storage requests take additional time. Check pending after every call, including after clock changes. The lock prevents dispatch while waiting. Interrupting the helper releases the lock and retains the work records. Repeat after interruption, storage errors or late writes. Reconcile any provider charges independently.

Single and group dispatch check outstanding keys before admission. A successful post-expiry DELETE and absence check records a receipt in sweep_checks for that job, bucket and token. Dispatch skips those keys while revocation remains permanent. The cleanup helper runs a full audit. It invalidates earlier receipts before making requests and saves only verified results. An interruption leaves unsaved checks due on restart. A failed transfer or a surviving object needs another pass. A copy or read-only journal cannot update the controller's receipts.

For a job with records in multiple buckets, reconstruct the trusted Channel for each original account, endpoint and bucket using the same authoritative journal and local output store. Use the following call separately for each recorded bucket.

```python
result = recover_transfers(channel, bucket_only=True, wait_seconds=660)
print(result["sweep"]["pending"], result["other_buckets_pending"])
```

Check every bucket with outstanding work. Repeat until both counts are zero. Scoped recovery never provisions a worker. It refuses an unrecorded bucket. The bucket name hash alone cannot distinguish accounts or endpoints with identical bucket names. Stop and investigate if ownership is uncertain. New dispatch still refuses unresolved records elsewhere.

Run the full cleanup pass before acquiring fresh quotes for a large restart. An unresolved deletion, an uncollected delivery or a bucket mismatch blocks provisioning. A revoked key still inside the grace period stays fenced and allows new work with fresh tokens. No timer runs after exit unless the operator schedules the [expiry check](#schedule-one-expiry-check). Run the helper after the last wave even if no more work is planned. Each eligible key costs a DELETE and normally a HEAD per pass, including repeat audits. Allow for request costs and refresh quotes if a sweep outlasts them.

The controller records cleanup before writing a worker task, input manifest or code. It attempts all three deletions and confirms absence before removing that record. Older journals gain an empty channel_cleanup table on writable open. For workers predating that change, review the original storage prefix and use Channel.clear with the exact worker name and original bucket. Inspect any in-flight writes separately. Never purge the shared input cache as part of worker cleanup. Retain the journal until storage and billing review is complete. Signed links already issued may remain usable until expiry. The controller checks remaining time before issuing links and rejects responses that arrive past the deadline.

## Save a recovery copy before a host outage

Use a private local directory on a filesystem that supports hard links. For a trusted current journal, capture a new copy after worker receipts arrive and again after cleanup. Choose a fresh name each time.

```sh
uv run tools/blender_render.py batch snapshot --journal "$JOURNAL" --out "$PRIVATE_DIR/wave-01.sqlite"
```

This offline command saves the whole project journal, including worker handles, jobs, budget holds and transfer records. Treat the unencrypted file as confidential. It excludes external frame files, project inputs and provider configuration. Use separate backups for those. The command creates a private temporary file, checks SQLite integrity, foreign keys and required columns, then publishes without overwriting. A missing table, stale destination sidecar, timeout or unsupported filesystem requires investigation. Use another clean filename after correcting the problem.

Keep the JSON report separately in a trusted location. Compare sha256 before opening a transferred copy. Record the capture time separately. last_event is the highest event sequence at capture and cannot prove freshness. open_workers counts journal rows still open. missing_receipts counts those without a handle. Check missing receipts manually. Even zero open rows cannot rule out a later rental. Arrange authorised secure off-host storage before relying on this procedure. The command does no replication, monitoring, cleanup or billing reconciliation. Retire obsolete copies under the project's retention rules.

A crash can leave a private temporary directory behind. Cleanup can also fail after the destination appears. Treat both as sensitive and verify a fresh export after any error. The command does not flush the parent directory after publication. A power loss can lose the new filename. For host loss, rely only on a copy already transferred to independent storage and verified against the trusted digest.

## If the controller host is lost

The watchdog runs separately on the same host. It cannot cover a power loss, a network outage or unavailable credentials. The following is an operator procedure for a supervised incident. Only simulations have exercised the separate recovery copy.

1. Stop dispatch and prevent the original controller from restarting. Confirm the provider account, organisation and project independently. Check the provider console for current rentals and pending starts. An old copy can omit recent workers.
2. Use a trusted, access-controlled SQLite backup made with the SQLite backup API. Never rely on a raw copy of a running database. A journal contains private project metadata. Keep it off public storage and use independent authorised credentials on the recovery machine. Do not copy a credentials file into a job package.
3. For each confirmed worker compare its exact provider ID and full random name with the original receipt. When using the internal blender_market.reconcile function on a recovery copy, set require_receipt=True. This mode refuses to adopt by name. A missing receipt, a renamed worker, an unavailable inventory or a different provider ID requires direct account review. Do not issue speculative deletes or replacement rentals.
4. Verify absence and billing independently, retaining the original holds. Save the evidence privately. A recovery copy cannot update the original journal. Keep the original fenced until reconciled. Never run two schedulers on divergent copies. Inspect pending transfers and completed frames against the authoritative journal and repeat the expiry sweep.
5. Without an accessible backup, check the provider account directly and escalate uncertain ownership. No off-host replication, independent monitoring, automatic failover or provider-side expiry is installed. Before unattended operation, verify a separately authenticated recovery path and external deadline enforcement under a real host outage.

## Intermediate trial and unmatched Vast requests

For a supervised public benchmark, blender_pair.run_four requires exactly four offers and max_workers set to four. Apply the pair procedure to every worker. Require four pending batches. Use distinct Vast offers. Keep the two barriers for measured overlap and include waiting for the slowest peer in the model. A slow allocation can exhaust the earliest worker's idle limit before any frame starts. Do not retry an uncertain create. Ten remains offline only.

For a same-day Vast request with no receipt, retain CLEANUP_REQUIRED during investigation. Use the original account with complete inventory and billing visibility. Check the console and exact journal label independently. Confirm earlier receipt files against private trial records. Only after the deadline plus three hours, a controller operator may call Vast.review_absence with the authoritative journal, exact worker name, reviewed_receipts as a set of decimal instance ID strings and prior_receipt_files for earlier stages. The waiting period is a trial safeguard, with no provider settlement guarantee.

The method acquires the exclusive marketplace lock. The check requires two complete empty inventories around a matched UTC-day instance charge ledger. A different day, a partial response, any unexplained instance charge, a competing open worker or frame activity blocks closure. Escalate unresolved cases to the provider. A successful review records VAST_ABSENCE_REVIEWED_HOLD_RETAINED. CLOSED here means no current resource to retire. The original hold stays committed. Creation outcome and billing remain unknown. Repeat the inventory and receipt checks before further dispatch. Investigate any late match even on closed rows.

For Vast only, run_four accepts an optional alternates sequence of separately reviewed quotes. Preapprove every candidate under the same GPU and transfer limits and include the largest ancillary allowance in the per-worker terms. Detailed discovery requests 100 listings, while setup still samples 50. Before any create the controller rehearses each spare in the fourth slot under the same per-worker hold. At each admission the controller requires the original or an unused alternate listing to match a fresh API response on address, rate, transfer prices, backend, GPU and region. It rechecks capacity, duration, approval and budget. Only a withdrawal or change before reservation permits another candidate. A failed create stops the group.

## Assemble controller frames

Use the trusted prepared job.json and its checks.json, events.json and still_points.json. Keep blobs beside the original controller database. Run after worker cleanup and job completion.

```sh
uv run tools/blender_render.py batch assemble scratch/demo-batch/job.json --journal "$JOURNAL"
```

This checks the exact job, copies journal state into memory and revalidates frame digests before using the existing audio and FFmpeg path. The result names a new film in the prepared directory. Use --clips for complete shots. A sparse benchmark cannot produce a full film. Corrupt output fails the export. Use the original controller for recovery. Assembly never repairs or changes its source journal. Omit --journal for the existing reference workflow.

## Supervised Salad scaling

The internal run_salad_wave entry takes ten reviewed Salad quotes, a matching public job and an explicit approval. It uses the same lock, journal and channel as run_four. Keep the existing setup and allowlist checks. A free replica count is only a snapshot. Allow headroom because discovery is repeated after each receipt and concurrent reservations count against placement. There is no live ten-worker Vast entry point.

For an overlap test use the default barriers. Each worker waits for the others within its idle limit before claiming. In supervised mode each thread starts its provisioning timeout when it begins waiting for its predecessor. The timeout includes the wait for earlier submissions in the chain. For a long timeline, staggered=True lets each ready group start immediately. If peers have claimed all remaining work at reservation time, skip that rental and all later submissions. Workers already reserved can still arrive after the final claim and shut down. For a smaller remainder, pass two or four offers with staggered starts while retaining the original max_workers of ten. Use the same job, journal, project ceiling and deadline. Check pending batches first. A later startup error can leave useful frames. Wait for every watchdog, inspect the job and retry pending work separately within the original cap. A longer job deadline never extends the worker's signed grant. Restrict each wave using approval expiry. Include idle time, failed starts, late workers and cleanup in reporting.

If a controller reports unconfirmed removal, stop new starts. Check every journal row, fresh provider inventory and object cleanup even if the job is complete. A watchdog may have finished the deletion independently. Never resubmit the whole animation in response to that error. Repeat revoked output checks after expiry.

After an acknowledged DELETE, the journal stores the exact handle in market_deletions. A restart can confirm removal with five fresh absence reads even when a group name can no longer be deleted. A visible group must still match its original identity. If the process lost the response before recording it, the marker will be absent. Preserve the hold and use the exact receipt and inventory procedure. This applies to the authoritative journal. The separate host recovery procedure still requires a visible, matching resource.

Ten-worker dispatch performs the full Blender preflight once per call, before replaying reservations. Each worker verifies the job, resolved root and file digests again before the fresh quote. A changed input aborts admission. The controller does not persist this optimisation across calls. Single workers, pairs and four-worker dispatch keep their original preflight path.

For large jobs PrivateStore.sweep_revoked accepts concurrency from 1 to 8. Use a thread-safe client for parallel deletion and confirmation. The default is serial. Each sweep selects only this job and bucket, checks eligibility before dispatch, verifies each deletion, reports failures and leaves revocations in the journal. Run again for pending or failed keys.

For a sweep concurrent with a different job, take a short SQLite backup into a separate in-memory Journal and close the read transaction before network operations. Use a fresh snapshot after all workers close. Assembly releases its source read lock after the backup. The staggered scheduler stops claiming when estimated per-frame render plus transfer time no longer fits. This is a forecast. Inspect pending frames after every wave.

## Audit marketplace resources

Use a trusted single-provider journal with at least one worker record. Verify the configured account and Salad organisation and project first. A valid key for the wrong account can return an empty list. The audit never creates, stops, adopts or deletes workers. It cannot change a reservation or prove settlement.

```sh
uv run tools/blender_render.py batch audit --provider vast --journal "$VAST_JOURNAL" --live
uv run tools/blender_render.py batch audit --provider salad --journal "$SALAD_JOURNAL" --live
uv run tools/blender_render.py batch audit --provider vast --journal "$VAST_JOURNAL" --inventory "$PRIVATE_SNAPSHOT"
```

Choose one source explicitly. Live reads use [Vast instance pagination](https://docs.vast.ai/api-reference/instances/show-instances) up to 50 pages or the configured [Salad project collection](https://docs.salad.com/reference/saladcloud-api/container-groups/list-container-groups). Inconsistent totals, repeated IDs, incomplete results and unexpected Salad collection fields fail closed. Keep live requests separate from rendering. If workers change during a scan, repeat the check.

For offline replay supply a private JSON file like this synthetic example. Use the actual observation time, all pages, string IDs and exact names. Use exactly id and name for each resource. Vast name means label and can be null. Never include credentials or full provider responses. A snapshot only describes the capture period. The controller rejects captures older than the journal's worker updates.

```json
{"provider":"vast","captured":"2026-12-17T22:33:26Z","complete":true,"total":1,
 "resources":[{"id":"123","name":"studio-0123456789abcdef"}]}
```

Exit zero requires no findings and no untracked resources. Exit two means review the findings or the error. A failed read never counts as absence. ACTIVE is a visible exact match still within limits. DUE is an exact match requiring cleanup review. CLOSED_VISIBLE means a closed row matched a visible resource. MISSING is an open row without a visible match. UNCONFIRMED means ownership lacks a receipt, including closed holds. AMBIGUOUS and MISMATCH require manual comparison of IDs and labels. worker_row is the current local SQLite rowid, useful for private lookup in the same journal only. untracked counts other resources and untracked_studio counts the subset with toolkit-style names. They can belong to unrelated jobs. Never infer ownership from a name alone.

On 17 December 2026 at 22:33 and 22:41 UTC, both inventories were empty. Salad checked 34 rows with zero findings and exit code 0. Vast checked nine rows with one UNCONFIRMED finding and exit code 2 for an older submission without a receipt. Both journal hashes were unchanged. Keep that hold. Follow the recovery procedure before authorising another start.

## Compare a private billing statement offline

```sh
uv run tools/blender_render.py batch billing --provider vast --journal "$VAST_JOURNAL" --statement "$STATEMENT"
```

This command reads a private, normalised statement for one provider and the matching controller journal. It does not retrieve invoices or change the journal. Keep the statement outside Git. Only use verified evidence for the original account, project and period. The following example is synthetic.

```json
{
  "provider": "vast",
  "currency": "USD",
  "captured": "2026-12-17T22:33:26Z",
  "charges": [
    {"id": "123", "name": "studio-0123456789abcdef", "amount_usd": "0.051234", "final": false}
  ]
}
```

Use one cumulative nonnegative USD cost string per rental, up to six decimal places, with its exact receipt ID and worker name. Verify the source, sign convention, currency and attribution privately. Include startup, failed work, storage, requests and transfer charges once where attributable. Do not mix earlier cumulative snapshots with newer ones. Do not round a more precise bill or silently discard credits. Unsupported amounts require separate review. Keep final false until every attributable charge is confirmed. Leave unidentifiable rentals out of the input and retain their holds. An aggregate usage graph or estimated price cannot establish a final charge.

Exit zero means all applicable workers have consistent, operator-marked final matches within their holds. This checks the supplied evidence only. Exit two indicates an error or review item. Repeated receipt IDs invalidate the statement. MISSING, UNCONFIRMED, MISMATCH and AMBIGUOUS require identity review. OPEN means the worker is still open locally. STALE predates closure. CONFLICT contradicts recorded charges. PARTIAL and OVER_HOLD require updated evidence or investigation. Findings show one reason per worker. Recheck after resolving it.

matched_statement_usd sums exact identity matches including provisional and disputed amounts. unmatched_charges counts entries that could not be assigned. final_matches counts only consistent final entries. over_hold_usd sums positive excess per matching rental. committed_usd comes from the existing journal and does not include any new statement adjustments. Never add those totals together or use the result to authorise more spending. No receipt is settled and no reservation is released. Missing final Salad charges, the unconfirmed Vast creation and the partial Vast launch remain open.

## Rehearse marketplace controls

Use a public fixture. Before preparing the example above, set providers to ["vast"] or ["salad"], regions to ["ANY"] and backends to ["CUDA"]. Keep one retry. Save the single object inside the example offers array as scratch/offer.json. Set provider to the chosen marketplace, backend to CUDA, region to ANY and bounded_extras to true for this synthetic exercise. Set retrieved to current UTC and expires to 15 minutes later. Use the same expiry for both commands below.

```sh
expiry=$(date -u -v+15M +%Y-%m-%dT%H:%M:%SZ) # macOS
rehearse_batch() {
  uv run tools/blender_render.py batch rehearse scratch/demo-batch/job.json \
    --offer scratch/offer.json --ceiling-usd 1 --expires "$expiry" --scenario recover "$@"
}
rehearse_batch
rehearse_batch --approve-simulation REVIEWED_REQUEST_SHA256
```

Check the job, offer, first hold and limits before substituting the preview's request_sha256. The digest confirms the exact inputs for this exercise. It grants no rental authority. Changing the scenario, job, offer, expiry or ceiling requires another preview. On Linux use date -u -d '+15 minutes' +%Y-%m-%dT%H:%M:%SZ.

After approval, each simulated submit or resume requires a separate local reader to acknowledge the worker and record digest. Look for intent_acknowledged before simulated submission and receipt_acknowledged before rendering in the corresponding progress event. The reader gets ten seconds. An unavailable reader, stale acknowledgement or changed reservation blocks the simulated launch and exits 2. A replacement needs its own acknowledgement. Preview skips the reader.

The temporary rehearsal records share the host with the simulation and disappear when the rehearsal ends. Acknowledgement establishes that the local copy was readable. It gives no authority to create or remove a worker. For a real loss, follow the [controller loss procedure](#if-the-controller-host-is-lost).

The recover scenario loses a worker after one frame, or before the only frame. It closes the worker, reopens SQLite and reserves a replacement with the first hold still counted. A refused replacement exits with code 2. Check progress for completed and outstanding counts, retries and cleanup. Use cancel to stop during a lease or complete to finish normally. Execution requires COMPLETED or, for cancel, CANCELLED and zero active workers. Other outcomes exit with code 2. Simulated closure verifies journal bookkeeping only. Ambiguous provider deletion requires a separate drill.

This single invocation uses a fresh temporary journal and freezes time at entry. It tests control flow without measuring throughput, reading accounts, validating assets or producing frames. Simulated holds exclude existing commitments in other journals. Never use them as available funds. Live operation still requires the [release checks](RELEASE.md).

## Rehearse controller loss offline

Run the self-contained exercise for both providers without account access.

```sh
uv run --offline --no-sync python -m unittest discover -s tests/python -p test_blender_audit.py -k RecoveryDrillTests -v
```

For a custom drill use a trusted standalone [snapshot](#save-a-recovery-copy-before-a-host-outage), a complete simulated [inventory](#audit-marketplace-resources) and a private fence record. The example fields below illustrate the format. Replace the digest with the independently saved snapshot SHA256. Use current UTC times for the drill.

```json
{"provider":"vast","sha256":"REPLACE_WITH_TRUSTED_DIGEST",
 "snapshot_at":"2026-12-18T08:00:00Z","fenced_at":"2026-12-18T08:01:00Z",
 "restart_disabled":true,"account_verified":true}
```

```sh
uv run tools/blender_render.py batch recovery-drill --provider vast \
  --snapshot "$PRIVATE_DIR/wave-01.sqlite" --inventory "$PRIVATE_DIR/inventory.json" \
  --fence "$PRIVATE_DIR/fence.json" --deletion success
```

Use salad for a SaladCloud fixture. The record attests that the original controller cannot restart and that the operator checked account scope. The tool cannot enforce or independently prove either assertion. Supply snapshot completion, fencing and inventory capture times in that order, all within the last five minutes. This short window is a drill constraint. Never change historical evidence to make it pass.

Only an exact receipt and name match due for cleanup at inventory capture can enter simulated reconciliation. Any active, missing, ambiguous, untracked or previously acknowledged open resource stops the whole pass. Compare before and after counts and retained_micro_usd. Exit zero requires a clean simulated inventory and unchanged exposure. An already clean inventory gives zero attempts. Use --deletion failed to simulate refusal or --deletion unknown for acknowledgement without confirmed absence. Either stops at the first affected worker with exit 2. Invalid evidence also exits 2. Review the incident privately.

All worker updates occur in a disposable copy. The drill never contacts providers, changes the exported journal, releases funds or starts a replacement. A single inventory cannot detect later arrivals. Use the [host loss procedure](#if-the-controller-host-is-lost) for a real incident.

### Loss before a provider receipt

Inspect receipt_gaps in the offline drill and follow_up.receipt_gaps when a later inventory is supplied. Each item lists the local worker_row, submission_marker, name_matches and retained_micro_usd. Match row numbers only within the same snapshot. A missing submission table invalidates the snapshot.

A true marker means the controller committed its intent before the API call. Delivery and provider acceptance remain uncertain. A false marker means the snapshot has no committed marker for that row. A later commit may be missing from the copy. A matching name can belong to a replacement. Even an empty listing cannot resolve an unconfirmed hold.

Keep dispatch paused. Check the original journal, provider receipts and later inventory under independent supervision. Preserve the hold and avoid resubmission or deletion by name. Any initial gap blocks all simulated cleanup, including due peers. An unresolved follow-up exits 2 without a second deletion.

### Check for late workers

Add a second simulated inventory to the recovery drill. Use the same provider and account scope. Capture both complete inventories in the five minute drill window, with the second strictly later. Either file failing validation stops the drill before cleanup.

```sh
uv run tools/blender_render.py batch recovery-drill --provider vast \
  --snapshot "$PRIVATE_DIR/wave-01.sqlite" --inventory "$PRIVATE_DIR/inventory.json" \
  --fence "$PRIVATE_DIR/fence.json" --deletion success --follow-up "$PRIVATE_DIR/later.json"
```

Compare before and after for the simulated cleanup. The separate follow_up report reads the resulting journal without making changes. The changes.late count covers new pairs with no previous ID or nonempty name match. The changes.changed_identity count covers new pairs that reuse either. An identical pair returning after simulated deletion appears as CLOSED_VISIBLE in follow_up. A delayed worker missing at the first check can appear as DUE later. Check untracked for resources outside the journal.

Any unresolved observation exits 2. A later empty listing cannot clear an earlier failure. No second deletion runs, even when a worker reappears. Preserve the holds and investigate independently. Two clean observations cannot establish permanent absence.

### Repeat the synthetic watchdog test

On a POSIX checkout run the local form first.

```sh
uv run --offline --no-sync python -m unittest discover -s tests/python -p test_blender_recovery_host.py -v
```

For a separately authorised host, use only the synthetic fixture. In a private temporary directory call stage from the test module on the source with a delay in seconds. Allow enough time for transfer and startup. The receiver requires a pending deadline within 120 seconds. Copy only the two synthetic exports to a fresh directory on the test host. Supply the returned digest mapping separately. Use the same toolkit revision at both ends. Never include a provider profile or real journal.

Run receive from the test module with the receiving directory and digest mapping. Capture its return value in a private file. Use a detached process with a timeout longer than the delay, no forwarded agent, no inherited provider environment and no dependency on the SSH connection. Disconnect before expiry. Reconnect afterwards and check both results, the output timestamp and any errors. Remove the test files and verify removal. The socket and credential guards apply only in the receiver Python process. Keep the environment free of keys. The normal single-machine test uses the same helpers with a shorter deadline. See [the recorded rehearsal](RELEASE.md#independent-host-rehearsal-on-18-december) for its limits.

## Remove a disposable primary offline

Use a trusted local Docker context on a POSIX host with the [local studio test image](../../../examples/blender-studio/README.md) already built as `toolkit-blender-studio:5.3.0-test`. The drill never pulls an image. Keep the Docker context stable. Run from the repository root.

```sh
uv run --offline --no-sync python tests/python/blender_primary_loss.py
```

The [runner](../../../tests/python/blender_primary_loss.py) starts one unprivileged container with networking disabled, a read-only copy of eight source files and temporary memory-backed journals. It passes no account settings, media, real journals or Docker socket. It takes two synthetic exports while the source holds open connections. It kills only the full ID returned by that launch. Automatic removal is enabled and the source exits on its own after a bounded wait if the runner disappears.

Recovery needs a successful all-container listing with that ID absent and matching engine IDs. A failed kill, listing error, persistent container or engine change stops the exercise. If interrupted, inspect the original local Docker context before repeating. Never remove unrelated resources. This check covers the disposable controller only. It cannot revoke account access or prevent a different controller from starting.

Expect primary_removed and simulation to be true. Both provider results must retain 250000 synthetic micro-USD, refuse an identity change, preserve frame one, recover frame two and reject the stale lease. The receiver uses real watchdog time, then advances the synthetic journal clock for lease expiry. No images are generated. See the [recorded result](RELEASE.md#disposable-primary-loss-on-18-december).

## Rehearse a durable handoff with synthetic reservations

Run the [fixture](../../../tests/python/test_blender_durable_recovery.py) locally first. It needs POSIX file and directory sync and hard links. It uses no cloud accounts.

```sh
uv run --offline --no-sync python -m unittest discover -s tests/python -p test_blender_durable_recovery.py -v
```

For an approved independent host, use only the generated fixture and a trusted copy of [the reader](../../../tools/blender_intent_reader.py). Verify the host identity and the reader digest. Use a new private directory on local disk per simulated provider, owned by the receiver and mode 700. Use a single writer. Keep provider settings, project files and real journals out of this exercise.

Call the test module's exercise function once for each of salad and vast. Its transfer callback takes phase, digest and data. For a byte payload run the following command over authenticated SSH from the private directory, feeding exactly those bytes on standard input. For data equal to None replace store with check and send no payload. Accept only the fixed phase names intent and receipt and a lowercase 64-character hexadecimal digest. Use a fresh process per call, a bounded timeout, strict host verification and no agent forwarding. Return stdout bytes on success and propagate nonzero exits with captured stderr.

```sh
env -i PATH=/usr/bin:/bin HOME="$PWD" python3 -ISB ../reader.py store "$phase" "$digest"
```

The receiver accepts canonical simulation-v1 JSON up to 1024 bytes per record. Use matching sender and reader versions with fresh directories. Older rehearsal database exports cannot be replayed. It syncs the staged file, checks the digest and reservation, publishes without replacement and syncs the directory before answering. A matching receipt needs the same worker, hashed job binding, provider, hold and deadline plus the expected synthetic handle. The sender checks its local submission marker. The receiver never needs the project document. Full journal backup remains separate. Identical retries are safe. After receipt publication a new intent transfer is refused. A check can still read either phase.

Require lost_reply_blocked and two verified phases from each run. Remove the temporary exports and receiver after collecting the result. The ordinary batch rehearsal still uses a local reader. These test helpers give no authority to send real data or launch workers.

## Single worker checkpoints

The internal run_worker keyword checkpoint accepts a trusted callback for supervised testing. It receives a phase (intent or receipt) and canonical marketplace-v1 JSON bytes. Scope the transport to one authorised account and project. Authenticate both endpoints, enforce a ten second round trip limit and return the lowercase SHA-256 hex digest of the bytes only after durable storage and readback. A digest alone cannot establish identity. The caller checks elapsed time on return and cannot interrupt a hung callback. The simulation reader refuses this format.

If intent fails, check the submission marker before releasing a hold. If receipt fails, the controller attempts cleanup before any frames run. Inspect CLEANUP_REQUIRED and reconcile against provider evidence. Never retry a create based on a missing acknowledgement. No transport is installed by default. Keep the watchdog and private journal backups.

## Private receiver setup for tests

Use one empty private POSIX directory per reservation, owned by a trusted receiver with mode 0700. Keep reviewed copies of blender_checkpoint.py and blender_intent_reader.py together outside that directory. Configure the receiver independently with a file named scope containing exactly the provider (salad or vast), one space, a random 32 character lowercase hex identifier and a newline. Generate the identifier with secrets.token_hex(16). Record its mapping to the approved account, project and reservation privately at both ends. Never use an API key as the identifier.

For a supervised test, delivery(alias, provider, scope) in blender_checkpoint returns the run_worker checkpoint callback. Use a dedicated SSH profile with a verified host key and a restricted receiver command. The only requested command is toolkit-checkpoint. The trusted launcher must select its own directory, use a private umask and clean environment, then exec python3 -ESB with the absolute receiver script path. Keep the script directory free of untrusted modules. Do not select a directory from incoming data. No service installation, key changes or credential transfer is part of the test suite.

Each .record contains a header line with provider, scope and phase followed by the canonical JSON. A fresh process verifies both records before acknowledging a receipt. Preserve both files for recovery. Never change a directory's scope or delete it to retry a launch. A lone intent needs investigation. The identifier detects routing errors. It cannot verify which account an API key controls or grant authority to delete a worker.

## Restrict receiver access

For an approved POSIX installation use an operator-owned directory (0700) containing the reviewed blender_checkpoint_receiver.py, blender_checkpoint.py and blender_intent_reader.py files, with no untrusted writers. Create private salad or vast subdirectories only for enabled providers. No daemon is needed. Leave scope absent until a specific reservation is approved.

Give each provider a dedicated SSH identity. Keep the private key only on the controller. An example public key entry for a server with a trusted installation under /opt/receiver follows. Substitute the absolute path and actual public key. Preserve existing administrative access.

```text
restrict,command="/usr/bin/python3 -ISB /opt/receiver/blender_checkpoint_receiver.py salad" ssh-ed25519 PUBLIC_KEY_HERE
```

Use a dedicated config file with one identity per alias, IdentitiesOnly yes, IdentityAgent none, BatchMode yes and StrictHostKeyChecking yes. Point UserKnownHostsFile at the independently verified host file. Pass that config path as the profile keyword to delivery. Test the exact command, reject extra arguments and crossed destinations and independently read back both synthetic records. Do not copy any account credentials to the receiver.

Remove the scope to disable new writes after fencing the controller and waiting for in-flight calls to exit. Preserve evidence separately before rotating a slot. To revoke access remove only the dedicated public key entry, confirm it no longer works and retire its local identity. The receiver neither lists nor terminates rentals. A separate authorised operator must verify the provider account and immutable receipt before cleanup.

## Audit without the controller journal

After fencing the controller, retrieve a trusted, stable copy of intent.record and any receipt.record through an authorised administrative channel. Keep the directory private (0700). Obtain the expected non-secret scope from independent operator records. Confirm the provider account separately. Do not derive the expected scope from the records under review.

```sh
uv run tools/blender_render.py batch audit --provider vast --checkpoint "$COPY" --scope "$EXPECTED_SCOPE" --inventory "$PRIVATE_SNAPSHOT"
uv run tools/blender_render.py batch audit --provider salad --checkpoint "$COPY" --scope "$EXPECTED_SCOPE" --live
```

These examples use different providers. Select one matching the reservation. Live mode reads the configured controller account. It does not silently select a recovery key. Every checkpoint result requires human review and exits 2. MATCH means the observed name and receipt agree. NOT_VISIBLE is only an observation at the reported capture time. Recheck after listing delays. UNCONFIRMED means no receipt survived. AMBIGUOUS and MISMATCH require investigation. Do not adopt or delete by name. Check error before interpreting status. Deadline information refers to capture time, even for an old snapshot. Compact records do not establish when the provider accepted a request. Preserve the hold and verify billing independently.
