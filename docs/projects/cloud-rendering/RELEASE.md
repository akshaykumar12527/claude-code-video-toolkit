# Blender cloud rendering release review

**Supervised release accepted on 18 December 2026.** [Final report and scope](FINAL.md) under D75 supersede the earlier core hold. The following dated reviews preserve historical evidence. General unattended operation and new Vast starts remain on hold. Only Salad passed live CLI submission. CR-TEST-010 tracks Vast CLI qualification. The conditions below govern wider release.

17 December 2026. Runtime reviewed at aca8b51, after PR 412. CR-TEST-007 covers this assessment. CR-TEST-002 remains open for release qualification.

**Keep the marketplace controller in supervised public trials. Hold the general production release.** Use existing local, RunPod studio and Modal workflows as before. The batch tools support offline preparation, reference rendering, advisory planning, inspection, recovery checks and assembly. The [supervised CLI](OPERATIONS.md#submit-one-supervised-public-worker) now covers one approved trial worker. One [live Salad trial](benchmarks/SUPERVISED.md) passed. Keep Vast on hold. No new spend or transfer of private assets follows from this review.

## Evidence by release criterion

| Area | Finding | Evidence and remaining work |
|---|---|---|
| Job portability and quality | Pass for the tested fixture | [Job v1](SPEC.md) separates picture identity from execution. The trials used pinned Blender 5.3.0, independent Cycles frames, PNGs and a public Fireside scene. Do not extrapolate to unbaked simulations, arbitrary scripts, other builds or other GPU families. |
| Provider coverage | Partial | [RunPod Secure and Modal](benchmarks/PILOT.md) delivered three frames each. Community timed out waiting for a direct port. [Salad and Vast](benchmarks/SCALE.md) each delivered 30 frames on four overlapping 4090s. They are viable for supervised trials. Modal remains a research path in batch planning. No live vendor queue or automatic cross-provider recovery was qualified. |
| Scale and recovery | Pass within the trial | Ten Salad workers had simultaneous first leases for 8.78 seconds. The film used ten workers then four on the same journal. The controller retained 281 frames, finished 67 on recovery and delivered 348 distinct frames in 358 attempts. An operator started the second wave. |
| Assembly and output | Pass with audio warnings | All 348 stored PNGs passed format, dimensions, decode and digest checks against the journal and [film record](benchmarks/results/scale-film.json). All 281 earlier digests matched. Each of 30 sampled comparisons passed SSIM at least 0.999 and per-channel mean error at most one. The other 318 frames lack independent visual references. |
| Cost and policy | Partial | Four ranking policies, placement, memory, capacity, time and commitment checks have offline tests. [Live discovery](../../../tools/blender_discovery.py) targets 4090s and requires an offline snapshot for Modal. Scale records are excluded from prediction. Automatic selection, estimate accuracy and savings against a matched existing backend remain unproven. |
| Failure isolation | Partial | Controller loss, cancellation, delayed uploads and limited alternate offers have evidence. [Recovery](OPERATIONS.md#recover-transfers-without-renting-a-worker) retries verified cleanup on restart. The watchdog shares the controller host. Snapshot recovery was simulated. Losing that host or its network can leave paid resources active. |
| Security and retention | Restricted | The controller checks placement, hashes, signed grants, ownership and image output. Marketplace hardware sees plaintext and can fabricate a plausible frame. An absence check cannot prove erased copies. No approval for confidential inputs, regulated data or unrestricted geography on sensitive jobs. |
| Operator experience | Partial | [Operations](OPERATIONS.md) covers setup, dry runs, reports and recovery. Batch status, logs and report accept a journal and job ID. Batch cancel also supports supervised marketplace jobs. Resubmission requires a fresh scope and approval. See the fresh checkout follow-up below. Independent live reconciliation remains open. |

## Film and fault checks

The retained MP4 decoded with H.264 and AAC, 1920 by 1080 at 30 fps, 348 video frames and 11.6 seconds on each stream. The benchmark records deliveries in attempt order. To verify assembly, index by absolute frame number. Frame 278 followed 283 in the record. A separate local check comparing all decoded video frames to the numbered PNGs at 160 by 90 gave a worst mean channel difference of 2.496 on an 8-bit scale. This reduced-size check supplements the PNG checks.

Toolkit QC reported zero errors and two warnings. Integrated loudness was -26.8 LUFS against the -14 target. True peak was -0.99 dBTP against the -1 limit. The opening frame is background only. Keep the original benchmark unchanged. Review the mix and opening before publishing a delivery copy.

The [release tests](../../../tests/python/test_blender_release.py) recompute coverage, overlap, sampled image gates and compute totals from committed records. A second test runs an independent six-frame CPU animation with audio. It injects worker loss, memory exhaustion, timeout and transfer failure at the worker interface, reopens SQLite between restarts, removes a completed blob and verifies selective repair. Unchanged frames keep their hashes. Repaired PNG bytes varied across sessions while decoded RGB pixels matched exactly. The drill checks zero active workers and unfinished attempts, decodes both streams and runs toolkit QC on the repaired one-second film. A separate cancellation journal for the same fixture rejects a stale lease and starts no further render. No rentals are involved. Live inventory evidence is separate.

```sh
export UV_CACHE_DIR="$PWD/scratch/uv-cache"
export BLENDER_USER_CONFIG="$PWD/scratch/cr-clean-config"
mkdir -p "$BLENDER_USER_CONFIG"
uv run --offline --no-sync python -m unittest discover -s tests/python -p test_blender_release.py -v
uv run --offline --no-sync tools/blender_render.py batch providers
uv run --offline --no-sync tools/studio_storage.py audit
```

Local test revision 080e2d9 on 17 December 2026 used Blender 5.3.0 and a clean configuration. Both named release tests passed, two run and zero skipped. The repaired film passed toolkit QC with zero errors, measured loudness and sampled frames. Warnings are advisory. The separate Fireside warnings above refer to the full trial film. The providers command reads the static capability catalogue offline.

Check for skipped tests. The local animation requires Blender, FFmpeg and FFprobe. Private trial files are outside Git. Only rerun QC against a retained local film. The [handoff](HANDOFF.md) records its location.

## Spend and reconciliation

At 22:08 to 22:09 UTC the read-only review found all 43 trial journal rows closed. All 34 recorded Salad group names were absent. Vast returned an empty account inventory with no next page. All 15 project prefixes had zero listed current objects. This covers the two scale-stage journals and their prefixes. It cannot establish historical absence, deleted versions, all account storage or independent expiry. RunPod and Modal status comes from the earlier pilot.

| Scope | Observed | Interpretation |
|---|---|---|
| Salad film | USD 0.606169, USD 0.001742 per valid frame, 927.33 seconds through closure | Quote-based compute including recovery. Missing final provider bill, storage, requests, network and tax. |
| Four successful Vast rentals | USD 0.226 posted versus USD 0.164807 compute model | Posted total is about 37% above the model. The charge scope may differ. This is not a matched pre-render forecast accuracy test. |
| Earlier Vast starts | USD 0.001 posted for one partial launch, no charge found for the other | A separate unmatched create still had no matching charge label or provider receipt. Preserve uncertainty and all reservations. |
| Retained scale-stage holds | Salad USD 7.730068, Vast USD 6.142720 | Separate commitments, never add them to charges or use a missing receipt as zero cost. No new approval inferred. |

For the [matched 30-frame trials](benchmarks/FINALISTS.md), Salad had lower modeled USD per valid delivery including failed attempts. Vast had a shorter median complete run. Four Salad workers took 347.85 seconds on the sparse set and ten took 702.20 seconds including manual closure. More workers can increase end-to-end time. There is no comparable 30-frame RunPod or Modal result. Neither the 30 to 60 percent savings target nor the 20 percent estimation target is established.

## Follow-up after the review

PR 414 adds [resource audit](OPERATIONS.md#audit-marketplace-resources) and [offline billing comparison](OPERATIONS.md#compare-a-private-billing-statement-offline). Two live read-only checks found empty Vast and Salad inventories. The unmatched Vast receipt remained flagged. These checks cover one selected account or project at a time. The operator must confirm identity and statement completeness. The general release decision stands.

PR 415 added offline operator controls. The [host loss drill](OPERATIONS.md#rehearse-controller-loss-offline) exercised receipt checks and deletion outcomes on a temporary copy. The [second inventory check](OPERATIONS.md#check-for-late-workers) detects simulated late arrivals and reappearing workers. Independent fencing, actual provider absence and live listing delays still require evidence.

## Conditions to change the decision

1. **Independent cleanup.** Reconcile each controller journal with complete provider inventory under separate authorised credentials. Exercise controller host loss, delayed creation, stale backups, denied termination and deadline enforcement while the original host is unreachable. Prove exact ownership and verified absence or surface unresolved spend. Keep unattended dispatch disabled.
2. **Billing.** Match final provider statements to individual rentals, ancillary charges, failed starts and transfers. Record unresolved items separately, including the missing Vast receipt and any unallocated transfer charges. Reconcile attributable totals before releasing holds or promoting timing profiles.
3. **Operational safety.** Keep marketplace jobs public and explicitly approved. Account secrets stay on the controller. Check provider, endpoint, bucket, transfer rights and residency before every upload. Audit legacy staging separately and retain shared assets until all owners agree. Follow [risks](RISKS.md) and [snapshot limits](OPERATIONS.md#save-a-recovery-copy-before-a-host-outage).
4. **Routine use.** Provide a tested end-to-end operator path for approval, submission, monitoring, cancellation, recovery and resource audit. Confirm the guide on a clean checkout. Rehearse with simulated providers before any further paid trial. Require separate authorisation for external recovery infrastructure, paid work or private transfers.

## Operator qualification on 18 December

At 8358184 a fresh local clone installed the frozen dependencies in its own environment. The [quickstart](QUICKSTART.md) ran without vendor extras. The local plan excluded cloud offers. The CPU reference returned six valid frames and zero commitments. FFprobe counted six video frames and 45 audio frames. A new process resumed and assembled the film again.

The [operator test](../../../tests/python/test_blender_release.py) runs each CLI step in a separate process. It checks matching picture identity, two synthetic offers, approval, simulated Salad recovery and Vast cancellation. Only the CPU reference writes real frames. The test reopens an exported journal, removes a blob, verifies assembly refusal, resumes and verifies both streams. Expiring the window before another repair exposed an exit code of zero for FAILED on the earlier branch. D49 corrects this and tests terminal cancellation separately. A clean checkout proves the local operator path only.

At 09:14 UTC, read-only marketplace audits found zero visible workers on both providers. Salad matched 34 closed rows. Vast still reported one UNCONFIRMED row among nine. Four matching scale charges totaled USD 0.226. The unmatched label had no charge match. Preserve the full hold. [Modal components](research/modal.md#18-december-billing-check) now reconcile for both pilot apps, including the failed attempt.

### Next independent exercise

1. Obtain permission for the recovery machine, transfer destination and exact scope. Keep the primary and recovery hosts independent. Start with a synthetic journal and no cloud credentials. Repeat [the offline drill](OPERATIONS.md#rehearse-controller-loss-offline) there and verify the snapshot digest against a separately retained record.
2. Before a live exercise, agree on provider, permitted public fixture, duration, maximum committed cost and abort authority. Reconcile all existing holds. Check the recovery account independently. Use a project with no unrelated workers. Do not copy controller secrets to a GPU.
3. Prove the recovery operator can disable primary restart and access independent inventory before simulating loss. Record the last confirmed receipt, deadline, primary isolation time and two complete inventory times. Stop on any uncertainty. No automated replacement.
4. Require verified absence, output integrity, signed transfer expiry and a billing review. Record unresolved costs separately. Keep primary dispatch disabled until both sides agree on the authoritative journal. No unattended release follows from an offline pass.

## Recovery handoff and billing evidence on 18 December

CR-TEST-002 exercises the CLI across processes in [the isolated handoff test](../../../tests/python/test_blender_audit.py). A writer commits a new hold to SQLite in WAL mode and leaves a release uncommitted. A separate process exports the snapshot. After removal of the temporary source directory, a receiver with a separate working directory and home verifies the digest, recovers the committed amount and simulates cleanup. Replacing the export with another valid journal fails before cleanup. This uses synthetic identities and inventory. Running on the same host cannot qualify independent credentials, physical host loss or live termination. The [earlier Linux run](https://github.com/digitalsamba/agent-video-toolkit/actions/runs/50265393712) exercised the preceding eleven simulated recovery cases.

* SaladCloud showed 2.441 on the usage chart for 17 December. The draft for 17 December through 1 January UTC shows 2.44 units of RTX 4090 medium at [USD 0.347 per GPU-hour](https://salad.com/pricing/). The project subtotal is USD 0.85 before credits. The draft combines trials. Do not assign the whole subtotal to the 348-frame film or infer final charges by worker.
* Vast's ten visible instance IDs matched USD 0.365 of API charges across stages for 17 December. At 09:42 UTC on 18 December the controller journal alone matched seven exact names and receipts for USD 0.272. That subset includes USD 0.226 for the four successful scale workers. Do not add these overlapping figures. One worker has no matching charge and one submission lacks a receipt. No finality was asserted. All commitments remain unchanged.

Neither observation resolves CR-VAST-002 or final settlement under CR-TEST-004. Keep account records private.

## Independent host rehearsal on 18 December

CR-SEC-002 passed its synthetic stage on a separate Ubuntu host running Python 3.12.3. The [fixture](../../../tests/python/test_blender_recovery_host.py) created a synthetic BUSY worker with a receipt and submission marker for each marketplace. The source journals were disposable. The receiver checked the two standalone exports against SHA256 values supplied separately from the archive over the same authenticated transport. Only the test code, required Python modules and synthetic snapshots were transferred. No private scenes, real journals, credentials or provider requests.

Both deadlines were set 45 seconds ahead on the source. A bounded detached receiver started with 43.403 seconds remaining. SSH disconnected at 09:58:29 UTC. The receiver wrote the result at 09:59:13 UTC before reconnection at 09:59:27 UTC. The watchdog held its local pipe open, so the deadline triggered cleanup. The results below measure the watchdog loop with an in-memory marketplace. They exclude provider API latency. The source set the UTC deadline and the receiver measured closure against it. Cross-host timing assumes synchronised clocks. No precise offset was measured.

| Simulated provider | Seconds past deadline at closure | Replacement receipt refused | Synthetic hold retained |
|---|---:|---|---:|
| SaladCloud | 0.690 | Yes | USD 0.25 |
| Vast.ai | 0.690 | Yes | USD 0.25 |

Each identity refusal ran separately on a fresh copy using receipt-required reconciliation. Both left CLEANUP_REQUIRED. The exports stayed unchanged. Removal of the temporary host directory was verified. No system service was installed.

This verifies a disconnected SSH session and independent execution. The source machine stayed powered on. The [live follow-up](#salad-recovery-on-18-december) covers a single authenticated termination. Keep general live access disabled pending the [independent exercise](#next-independent-exercise).

## Salad recovery on 18 December

CR-SEC-002, D50. The owner authorised one public SaladCloud group for up to ten minutes with a USD 0.50 limit inside the USD 10 ceiling. Both hosts checked an empty project. A simulated inventory mismatch stopped the receiver before mutation. The launcher verified the temporary receiver files against local hashes. Only the recovery process received the approved Salad credential through SSH standard input. The public Blender image received a version check and bounded sleep command. No project assets, transfer grants, provider credentials or frame assignments went to the GPU.

The controller reserved USD 0.120000 in the existing journal. The medium RTX 4090 quote was USD 0.347 per hour. This lifecycle check contributes no frames or performance samples. A single submission marker and a one-shot launch guard prevented automatic replacement. The launcher saved the provider receipt at 10:17:36 UTC, cancelled dispatch and handed off the exact name, ID and deadline. SSH closed and the launcher exited at 10:17:36 UTC. The separate local supervisor waited without issuing provider commands.

| UTC | Receiver or controller observation |
| --- | --- |
| 10:20:09.000 | Detached receiver reached the deadline |
| 10:20:10.498 | Complete inventory and direct lookup agreed on the single name and ID |
| 10:20:16.773 | Receiver recorded the delete acknowledgement |
| 10:20:32.874 | Five absence checks passed and the full project inventory was empty |
| 10:20:38 and 10:20:43 | Local supervisor independently confirmed absence and empty inventory twice |

The supervisor closed the row without fallback deletion. Receiver exit and removal of the temporary directory were verified. The receiver reported no running replica before its polling cutoff. Readiness, Blender execution and active frame interruption remain unproven here. At the quoted rate, 189 seconds from submission to remote confirmation would cost about USD 0.0182 if billed throughout. Keep the entire hold pending final billing. Salad exposure rose from USD 7.730068 to USD 7.850068. Vast holds were unchanged.

This private one-shot harness exercised the marketplace adapter on a different host. The primary computer stayed online and the receiver used the same provider identity. A cancelled job and an exited launcher establish process isolation only. Keep CR-SEC-002 in review pending restricted recovery authority, host-level fencing and a repeatable operator path. No approval carries forward to another live drill.

## Separate Salad member on 18 December

CR-SEC-002 after PR 422. The owner approved one public Blender worker for up to 15 minutes within USD 0.50. At 10:31:17 UTC the controller checked distinct keys in separate sessions. Both listed an empty project. A temporary Linux receiver then checked its own access and refused a simulated ownership mismatch. Only the dedicated recovery key travelled over verified SSH in memory. The primary key stayed local. No secrets or private assets went to the GPU.

The existing journal reserved USD 0.150000 for the full duration and incidentals at a maximum of USD 0.36 per hour. The quote was USD 0.347 per hour for a medium RTX 4090. The private one-shot launcher submitted the pinned public image at 10:34:53 UTC. It saved the receipt, cancelled dispatch, handed off the exact name and ID and exited at 10:34:55 UTC. The receiver detached from SSH. A local emergency supervisor polled the receiver's event file over new connections. The laptop remained online.

The receiver used the earlier of seven minutes from launch or 80 seconds after first observing a running replica. The container command used Blender's factory scene with an animated cube, CUDA restricted to a 4090, Cycles at 960 by 540, eight samples for warmup and 512 thereafter. It printed a marker after each successful render. No output was published. The journal's public fixture supplied budget metadata only. Exclude these frames from benchmark and film totals.

| UTC | Evidence |
| --- | --- |
| 10:35:53.357 | Receiver observed one running replica |
| 10:37:13.230 and 10:37:13.947 | Frames 114 and 115 bracket the receiver deadline of 10:37:13.357 |
| 10:37:14.880 | Complete inventory and direct lookup agreed on exact name and receipt |
| 10:37:17.603 | Recovery member received deletion acknowledgement |
| 10:37:18.952 | Last observed frame marker, number 122 |
| 10:37:33.766 | Five absence checks passed and the receiver listed an empty project |
| 10:37:59 and 10:38:04 | Local supervisor independently verified direct absence and empty inventory twice |

The [log query](https://docs.salad.com/reference/saladcloud-api/logs/query-log-entries) returned HTTP 400 with a text filter. Filtering locally by marker after querying only the trial group in two overlapping windows yielded 27 and 100 markers. Five identical pairs overlapped. All 122 unique numbers were consecutive with increasing timestamps. The markers support active rendering near teardown. Host clocks and log delivery can differ. The final marker after acknowledgement illustrates why the receiver still checked absence. These self-reports do not establish image quality, exact GPU utilisation or the instant execution stopped.

No local fallback deletion ran. Receiver exit and removal of the temporary directory were verified. All 36 Salad rows closed. The 161 seconds from submission to remote confirmation would cost about USD 0.0155 at the quoted rate if billed throughout. Keep USD 8.000068 held on Salad pending settlement. Vast exposure is unchanged. The earlier Salad draft predates both recovery trials.

CR-SEC-002 remains in review. Independent authentication and teardown passed for this group. The launcher exited and automatic restart was disabled in the private harness. Host-wide isolation, exclusive recovery control after loss of the primary and a reusable operator workflow remain unverified. Separate membership does not establish a provider-enforced limit on permissions. No further live starts or credential transfers are authorised by this exercise.

## Disposable primary loss on 18 December

CR-SEC-006 after PR 423. The [offline exercise](OPERATIONS.md#remove-a-disposable-primary-offline) removed a local network-disabled Docker controller with two open SQLite journals before starting recovery. The receiver verified the exported hashes. Each provider double had one synthetic completed frame and one live lease. The receiver held the watchdog pipe open so the 35-second deadline triggered cleanup.

| Simulated provider | Seconds left on receiver start | Closure past deadline | Synthetic hold retained |
| --- | ---: | ---: | ---: |
| SaladCloud | 33.425 | 0.735 s | USD 0.25 |
| Vast.ai | 33.424 | 0.746 s | USD 0.25 |

Both recovered copies kept frame one's original digest and generation, reissued frame two once, refused stale completion and reached FINALISING. Separate copies refused replacement receipts. Tests blocked recovery on a still-present container, inventory failure and engine mismatch. The Docker host stayed up. The receiver used simulated APIs and synthetic digests. No cloud requests, credentials or spend were needed.

D53 keeps CR-SEC-002 in review. The previous live drill verified remote cleanup while the primary laptop stayed available. This separate rehearsal verifies removal of the sole synthetic controller. Combined live recovery after verifiable primary loss still requires an approved exercise and a repeatable handoff.

## Combined Salad controller loss on 18 December

CR-SEC-002 after PR 424. The owner authorised one public worker for up to 15 minutes under USD 0.50 within the existing USD 10 Salad ceiling. Separate members saw an empty project at 11:17:45 UTC. The disposable primary also passed a read-only inventory and quote check before removal in a dry run. The temporary Linux receiver refused a simulated identity mismatch and verified access independently.

The local budget supervisor held the journal lock and reserved USD 0.150000. The primary ran in an unprivileged disposable Docker container with a read-only root, no restart policy, no Docker socket and no provider settings file. It received the primary key through standard input. The Linux receiver received only the separate recovery credential over verified SSH. Neither key went to the GPU. The single medium RTX 4090 ran the [public cube exercise](#separate-salad-member-on-18-december) with the same pinned image and render settings.

The primary submitted one request at 11:19:32 UTC. The supervisor saved the receipt and cancelled further dispatch at 11:19:35. The receiver checked the exact name and ID, armed its independent timer and detached from SSH at 11:19:38. The deadline was the earlier of seven minutes from launch or 80 seconds after the receiver observed a running replica.

| UTC | Observation |
| --- | --- |
| 11:21:22.655 | Primary observed a running replica |
| 11:21:28.311 | Independent receiver observed a running replica |
| 11:21:38.657 | Supervisor initiated forced removal of the primary |
| 11:21:39.330 | Docker confirmed the full container ID absent on the original engine |
| 11:22:48.312 | Detached receiver reached the deadline |
| 11:22:49.197 | Full inventory and direct lookup agreed on exact name and receipt |
| 11:22:51.096 | Receiver recorded deletion acknowledgement |
| 11:23:07.758 | Five absence checks passed and the full project inventory was empty |
| 11:23:11 and 11:23:16 | Local supervisor independently confirmed absence and empty inventory twice |

The initial log query returned HTTP 400 and a shorter query reached the 100-entry limit. Overlapping 12-second windows across the active interval stayed below the limit. After deduplication, 182 consecutive completion markers had increasing timestamps. Markers 34 and 35 bracketed confirmed removal. Markers 169 and 170 bracketed the deadline. The last marker arrived at 11:22:54.760. The 148 markers dated after removal support continued rendering. Provider logs and host clocks can differ. These self-reports do not prove output quality. No frame files were published or counted toward benchmarks.

The independent receiver completed cleanup without fallback deletion. Its process exited and the temporary directory was removed. All 37 Salad journal rows were closed. At USD 0.347 per hour, 216 seconds from submission to remote confirmation would cost about USD 0.0208 if billed throughout. Keep the entire hold pending settlement. Salad exposure rose to USD 8.150068. Vast exposure is unchanged.

D54 closes CR-SEC-002 for the supervised single-worker Salad exercise. The disposable primary was the sole submitter. The one-shot supervisor held the journal lock, recorded a single submission intent, cancelled dispatch and verified removal. The receiver enforced its own timer independently of the observer. It had no dependency on Docker or proof of primary removal. The laptop stayed online to record evidence and provide emergency cleanup. This private harness cannot prevent another client using the account, cover loss before receipt handoff or establish standard operator recovery, live Vast isolation or fleet safety. Keep general release on hold under CR-TEST-002.

## Usage update and missing receipts on 18 December

The owner supplied a Salad RTX 4090 medium chart showing 0.025 for 18 December UTC. Interpreted as GPU-hours using the earlier project draft, that represents 90 GPU-seconds or about USD 0.0087 at the recorded USD 0.347 hourly rate. The chart has no per-worker receipts or final invoice. The journal contains three closed Salad groups for the day with USD 0.42 of reservations in total. Two receivers each observed 80 seconds from readiness to deadline. The chart alone cannot reconcile those intervals. Keep this observation separate from full-lifetime estimates, prior drafts and settlement.

Vast had zero journal submissions on 18 December. At 11:30 UTC a read-only check found no visible instances or instance charge rows for the day. The 17 December query still matched seven exact journal receipts totalling USD 0.272. No charge carried the missing submission label. A later empty day cannot establish what happened to that request. CR-VAST-002 and CR-TEST-004 remain in review. No holds were released.

CR-TEST-008 exercises the [receipt gap report](OPERATIONS.md#loss-before-a-provider-receipt) offline. Each provider fixture snapshots an open SQLite transaction with a receipt awaiting commit. The test removes the original database, checks snapshots with and without a committed submission marker and simulates a late name match. Both paths retain the full hold and perform zero deletions. A second test covers a due peer alongside an unresolved worker. These checks cover investigation after loss. The production path still needs an independent handoff before a request can leave the controller.

## Operator handoff rehearsal on 18 December

CR-CORE-009 after PR 426. The [operator rehearsal](OPERATIONS.md#rehearse-marketplace-controls) now requires confirmation that another local process can read the pending reservation before every simulated submission. The replacement uses a new reservation and snapshot. Timeout, replay of the first acknowledgement and a reservation change during handoff all blocked the affected launch. Preview skips the reader. Both provider simulations completed the recovery scenario.

This checkpoint covers the period before submission. An affirmative reply cannot establish that the provider received a later request. Continue to treat [missing receipts](OPERATIONS.md#loss-before-a-provider-receipt) as unresolved. No independent storage, live credentials or provider requests are involved.

## Durable handoff on 18 December

CR-CORE-010 after PR 427. The [synthetic exercise](OPERATIONS.md#rehearse-a-durable-handoff-with-synthetic-reservations) used a disk-backed private directory on a separate Linux host with Python 3.12.3. The sender verified the receiver code and opened 11 SSH connections per simulated provider, each running a fresh process. Only test code and synthetic snapshots crossed the connection. No account keys, cloud requests or paid resources were involved.

Both Salad and Vast fixtures discarded the reply after the first complete intent transfer. The controller had no submission marker until an identical retry succeeded. The receiver refused truncated copies, a receipt with a different hold, a conflicting replay and an intent replay after receipt publication. An identical receipt retry passed. After removal of the source journals, fresh processes reopened and verified both phases on the independent host. Temporary host files were removed. Local fault injection verified refusal on file and directory sync failure, including recovery when publication preceded the failed directory sync.

D57 covers process restart and loss of the source directory. The receiver host stayed online. The lost reply was simulated at the sender. The exercise cannot prove power-loss durability, recovery from storage loss, provider acceptance or safe live dispatch. The separate Linux operator path still needs authenticated, minimal live records and a policy for unresolved submissions.

## Minimal handoff on 18 December

CR-CORE-011 after PR 428. The approved independent Linux receiver repeated the synthetic exercise with compact JSON. The primary verified the reader digest. Each provider used 13 fresh SSH connections. The Salad fixture transferred 212 bytes for intent and 259 for receipt. The Vast fixture transferred 211 and 258 bytes respectively. Counts exclude SSH overhead and repeated attempts.

Both trials rejected truncated transfers, changed job bindings, deadlines and held amounts, invalid synthetic receipts and an intent replay after receipt publication. Lost acknowledgement blocked simulated dispatch. Exact retries passed. Fresh processes verified both records after removal of the local test databases. Temporary remote files were removed. No journal, asset, account credential or project document went to the receiver. Local tests also blocked rendering on a missing receipt acknowledgement and rejected unexpected fields, malformed amounts and duplicate keys.

D58 supersedes the earlier snapshot format for this private rehearsal only. No live provider launch or deletion was exercised. Real account scope, receipt provenance and scheduling still require independent checks.

## Allocation checks on 18 December

CR-CORE-012 exercised the single worker controller with both HTTP doubles. Acknowledgements ran outside SQLite transactions. Submission followed intent confirmation and dispatch followed local receipt persistence and confirmation. A lost intent reply prevented creation. Cancellation invalidated a valid reply. A committed marker prevented release. A stale receipt triggered cleanup with the hold retained. Denied deletion blocked a second rental. All 160 focused tests passed. No remote delivery, billing or provider access was involved. Independent authenticated delivery remains open.

## Private delivery on 18 December

CR-CORE-013 used the single worker controller and HTTP doubles against an independent Linux receiver over SSH. A temporary verified command substituted for the permanent toolkit-checkpoint command. The receiver had a separate private directory per fixture. After local journal removal, fresh SSH reads matched the two transmitted records exactly. Salad used 259 and 280 bytes, Vast 257 and 273. Temporary files were removed. All 166 focused tests passed including replay, wrong destination, changed scope and lost reply. Storage audit showed no warnings.

No actual account mapping, permanent installation, paid request, credential transfer or independent deletion was tested. Before using a real receipt, confirm the recovery identity, access restriction and provider account mapping. Keep normal backups and explicit cost approval.

## Restricted receiver on 18 December

CR-SEC-007 installed the reviewed delivery code and a restricted entry point on the approved independent Linux host. Each provider has a separate forced command and dedicated identity. The first strict host check failed because the separate profile lacked the existing trust file. Using that verified file resolved it. Extra arguments and wrong destinations failed. Both provider doubles completed through the installed command. Fresh administrative connections verified the private records after controller fixture disposal. Temporary evidence was removed and both slots were left empty. No live scope, provider credential, project asset or rental was sent to the receiver.

At 12:22 UTC both Salad members independently listed the same empty configured project from the controller. Vast inventory was empty. Ten historical IDs matched USD 0.365 including USD 0.226 from four scale rentals. One other ID matched zero. One of twelve known IDs still lacked a charge. A separate request without a receipt still had no matching label. No 18 December instance charges were visible. These checks corroborate controller account selection only. They do not prove independent Vast access, settlement or recovery authority. Keep all holds. 168 focused tests passed and the storage audit reported no warnings.

## Vast recovery preflight on 18 December

CR-SEC-008 extended the existing optional [access check](research/setup.md#optional-vast-recovery-access). The primary key returned a valid numeric ID at the canonical trailing slash URL. The slashless request returned HTTP 301 and the controller refused the redirect. Two-key success and mismatch were simulated. The independent key was unavailable during validation. No live dual access or deletion claim follows. 171 focused tests passed and the storage audit reported no warnings.

## Journal loss audit and independent Vast read on 18 December

CR-CORE-014 checked records copied back from both installed slots after local fixture removal. Against synthetic inventories both returned MATCH and NOT_VISIBLE in separate observations, retaining 176667 micro USD of simulated exposure in each case. Both slots were emptied and disabled. All 175 focused tests passed. No storage warnings.

At 12:32 UTC CR-SEC-008 passed live comparison for two distinct keys and complete empty inventories. With explicit operator approval only the separate Vast recovery key was copied over verified SSH to a private 0600 file outside the receiver directory. An independent HTTPS user and inventory read from Linux agreed with the controller account and returned zero instances. Both run under the approved host account. Directory separation is not OS user isolation. The receiver receives no credential in checkpoint payloads. No deletion rights were tested. Historical settlement and the missing receipt remain unresolved.

## Marketplace cancellation on 18 December

CR-CORE-015 exercised batch cancel from a separate Python process against the controller's writable journal. The Vast double rejected lease renewal after cancellation. The Salad double retained the first accepted frame and stopped before the next. Failed deletion left an active cleanup record and positive hold. Repeated cancellation preserved the first terminal event, reported pending storage and left completed jobs unchanged. Missing paths stayed absent. An initial regression when callers omitted the journal argument was fixed. All 208 focused tests passed and the storage audit reported no warnings.

These checks used HTTP doubles and simulated storage. A cancelled job can have outstanding cleanup. The CLI relies on a running controller or watchdog to terminate rentals. Independent recovery and provider settlement remain separate release gates.

## Transfer recovery CLI on 18 December

CR-STOR-009 exercised bucket-scoped recovery with simulated R2. Preview made no client calls. Changed account, endpoint, bucket, wait or recorded work prevented cleanup. A failed delete and retry preserved shared inputs. Replaying a completed fixture verified four attempt keys. The focused run passed 212 tests. One subsequent test separately recovered an interrupted delivery and left its future sweep pending. No storage audit warnings. No live R2 reads or deletes were issued. Legacy journal bucket hashes cannot establish historical account ownership.

## Storage binding on 18 December

CR-STOR-010 tested endpoint persistence before the first upload, failed staging, rollback, restart, a competing controller and old journals. The wrong account failed before remote cleanup and the preview showed whether the independently supplied R2 endpoint matched durable evidence. All 217 focused tests passed. Storage audit showed no warnings. These tests used simulated clients and do not certify live placement, retention or residency.

## Supervised submission on 18 December

CR-CORE-016 exercised the new [single worker interface](OPERATIONS.md#submit-one-supervised-public-worker) with provider and storage doubles. One simulated interruption preserved frame 1. A fresh approved scope rendered only frame 2001. Replay, changed terms, wrong account, unavailable recovery access, excessive rate and previous ambiguous exposure blocked further starts. A separate exercise used real SSH delivery to the installed receiver with HTTP, Blender, watchdog and R2 doubles. Both providers returned two accepted synthetic images each. The private intent and receipt survived fixture disposal. Both slots were emptied and disabled. All 228 focused tests passed. No storage warnings.

The controller can now initiate an explicitly approved supervised rental. At this stage verification used doubles. See the later live trial below. It requires the authoritative journal, a trusted operator controlling the SSH configuration, correct ancillary limits, explicit coverage of uploads and an independent emergency cleanup plan. No paid launch or provider mutation was part of this verification. Keep the general release hold.

Review follow-up corrected earlier guidance about the paid CLI. All 14 submission tests passed, including three added cases covering terminal cancellation, prior commitments, private file handling and a competing journal change. Fixed operator errors now identify refusal reasons without returning account data.

## Supervised Salad submission on 18 December

CR-TEST-009 verified [three Fireside frames](benchmarks/SUPERVISED.md) through the merged CLI at 9702797. The independent receiver matched the creation receipt during execution. After controller teardown both account members found no groups. The receiver slot was archived and disabled. All six expired targets were absent and the isolated prefix was empty on two reads after scene cleanup. Five release tests and 17 Modal tests passed. Storage audit showed no warnings.

Keep the USD 0.12 reservation against the existing Salad ceiling. Estimated compute was USD 0.0108234 for three validated frames. Final cost remains unknown. This consumed the single trial approval. No Vast rental or credential transfer. General release still requires independent cleanup qualification, resolution of the unmatched Vast submission and settlement.

## Hosted queue transport on 18 December

CR-SAL-004 exercised [Salad job operations](research/saladcloud.md#hosted-queue-probe-on-18-december-2026) with HTTP doubles. All 160 focused tests passed, including 16 queue tests. No provider request, group or queue creation, new credential or paid run. The outbound controller remains unchanged. CR-SAL-003 remains blocked for live verification.

## Local compatibility on 18 December

CR-TEST-002 verified 448 Blender tests with no skips and 17 Modal tests. The Blender run started on the supervised trial changes before the hosted probe was added. The six new hosted tests passed separately within the 160 focused tests for PR 440. These counts overlap. Both PRs passed all GitHub checks. The local storage audit had no warnings.

Use a clean Blender configuration and a session with local Metal access on this Mac. The sandboxed attempt produced 50 errors and one assertion failure. A representative failing check reported no default Metal device. Running the full suite with device access passed in 2408.735 seconds. Check the unittest summary because negative fixtures can print their own failure diagnostics.

```sh
export BLENDER_USER_CONFIG="$PWD/scratch/cr86/metal-config"
mkdir -p "$BLENDER_USER_CONFIG"
.venv/bin/python -m unittest discover -s tests/python -p 'test_blender*.py' -v
.venv/bin/python -m unittest discover -s tests/python -p 'test_modal*.py' -v
```

This confirms local compatibility for the tested checkout. The independent receiver stored evidence but had no automatic teardown role. Require external resolution of the outstanding Vast request, final billing and a separately authorised independent recovery exercise before lifting the release hold.

## Scheduled expiry on 18 December

CR-STOR-011 adds [a single scheduled expiry pass](OPERATIONS.md#schedule-one-expiry-check). After closing the test controller, one child process verified four targets. A second process used the same journal and opened no storage client. An injected deletion failure preserved three receipts and retried just one target. Early calls and unapproved changes made no storage requests. 164 focused tests passed. The scheduler example has not run on a live controller. No timer was installed and no real credentials or paid services were used. This does not resolve provider cleanup or settlement.

## Worker accounting on 18 December

CR-COST-006 passed 227 focused tests, including the text and JSON views, concurrent batches, delayed expiry, replacement waves, aborted reservations, insufficient remaining time and teardown. [Journal replay](benchmarks/SCALE.md#worker-time-from-the-controller-journals) reproduced USD 0.606169 of estimated film compute and USD 0.0108234 for the three supervised frames. Verified costs remain unavailable. At 13:58 UTC the read-only Vast inventory was empty and the unresolved label still had no charge on either trial day. Keep holds unchanged.

## Local queue delivery on 18 December

CR-SAL-005 passed 234 focused tests. The [local worker](research/saladcloud.md#loopback-delivery-on-18-december-2026) rejected invalid requests and stale triggers. A dropped HTTP response followed by redelivery made one mocked render call. Separate tests packaged the worker and exercised one upload with Blender and storage doubles. The normal worker continued polling. No SDK installation, hosted queue, group, new credentials or storage activity. CR-SAL-003 remains blocked for live verification.

## Hosted cancellation on 18 December

CR-SAL-003 did not qualify hosted delivery. [Two attempts](benchmarks/HOSTED.md) produced no frames. On the second attempt a separate host verified and deleted the exact running group while the primary remained online. Earlier absence review lacked a deletion acknowledgement. Retain USD 8.510068 on Salad and USD 6.142720 on Vast. All 49 journal rows are closed. Final billing, the missing Vast receipt and routine independent cleanup remain open.

CR-CORE-017 fixed the stale RENDERING state observed after the final failed lease. The live journal was refreshed manually after closure. The offline regression failed before the change and passed afterwards. The controller now refreshes after unwinding allocation even when the transfer raises. Valid frames and holds survive. Retryable work still needs fresh approval. CR-SAL-006 verified the [SDK filter](research/saladcloud.md#private-sdk-diagnostics) offline. 243 focused tests passed including release evidence, interrupted submission and cleanup.

## Queue membership on 18 December

CR-SAL-003 remains blocked. The [instrumented retry](benchmarks/HOSTED.md#diagnostic-retry) reached SDK readiness and confirmed cancellation and independent cleanup. No frame arrived. CR-CORE-017 persisted FAILED automatically on the live timeout. CR-SAL-007 passed 245 focused tests including refusal before submission and cancellation after detachment. The new guard has only run offline. All 50 primary journal workers are closed. Preserve USD 8.630068 on Salad and USD 6.142720 on Vast pending reconciliation.

Vast confirmed receipt of the missing contract inquiry through its contact form. Salad confirmed the membership inquiry through its portal. Both confirmations acknowledge receipt only. Keep the release on hold pending responses, settlement and the remaining operational gates.

The signed-in Vast audit view on 18 December covered 11 through 18 December GMT. Filtering only by Create instance returned all 12 entries on one page. Eight fell in the same minutes as the eight receipted primary journal launches on 17 December, including four in one minute. No creation appeared between 14:05 and 18:40, spanning the unresolved 14:36:04 reservation. Minute-level correlation cannot identify an exact contract or establish whether all failed requests appear. Keep the reservation until the provider confirms the outcome.
