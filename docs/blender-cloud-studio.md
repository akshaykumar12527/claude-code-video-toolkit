# Blender cloud studio

Experimental. A cloud account is optional. Two commands here rent a GPU and cost money: `blender_session.py start --cloud runpod`
with `--authorize-spend`, and `blender_render.py batch submit` with `--approve-start` and the digest of a preview you approved.

## Which path for a slow render

| Your scene | Use | What you get |
|---|---|---|
| Any scene, and the first choice | Your own machine, `blender_render.py render`. EEVEE by default. `--engine cycles` uses your GPU when Blender finds one, and the CPU when not. Draft with `--res 640x360`, redo one shot with `--clips --shots ID` | A film with sound, or clips with their sound in separate files (`--with-sound` puts it in the clip) |
| Trying poses, lenses and light | A [local session](#operating-the-first-version), `blender_session.py start`. Cycles on four CPU threads, so use it for stills and short ranges | PNG files |
| Cycles frames that must resume after a stop | [Local batch](projects/cloud-rendering/QUICKSTART.md), `blender_render.py batch`. Cycles on four CPU threads, so it is slow | Checked frames, then a film with sound |
| Private, and too slow here | [One RunPod Secure Pod over SSH](#runpod-rehearsal-and-limits), `blender_session.py start --cloud runpod` | PNG files copied back. You join them and add the sound |
| Approved for the public, Cycles, each frame independent | [One supervised marketplace worker](projects/cloud-rendering/OPERATIONS.md#submit-one-supervised-public-worker), `batch submit`, on SaladCloud. Someone stays with it to the end. Do not start Vast.ai workers: that route has not passed a live test, and the command does not refuse `"provider": "vast"`, so check the request file. Unattended use is deferred | Checked frames, then a film |

Marketplace hosts can read your files, so send no private scene there. For a few frames a rented GPU often loses to
your own machine once startup is counted. Compare [whole sessions](blender/benchmarks/workloads.md) first.

**Both rented paths, sessions and batches render Cycles only.** A spec defaults to EEVEE, so its colours, glow and shadows will differ.
A session switches the scene to Cycles without asking. Batch refuses a scene that is not set to Cycles.
Compile for Cycles and look at the stills before you pay:

```bash
uv run tools/blender_render.py check path/to/spec.json --engine cycles
```

**`check` never saves the scene at delivery size.** It scales the long side to 960 pixels, even with `--res`, so a 1080p film
is saved as 960x540. The `production` mode of a session renders the size in the file, so it would return 960x540 frames and
charge you for them. Set the size in a copy first, in the spec's own shape (`1080, 1920` for a vertical film), and start the session from it:

```bash
blender -b --factory-startup path/to/out/scene.blend --python-exit-code 1 --python-expr \
  "import bpy; r = bpy.context.scene.render; r.resolution_x, r.resolution_y = 1920, 1080; r.resolution_percentage = 100; bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath('//delivery.blend'))"
```

Render one frame and check its width before a range. The `review` mode is 1920 pixels wide whatever the file says.
`batch prepare` does not need this: it compiles at the spec's own resolution.

`--engine cycles` also sets 64 samples. A scene compiled for EEVEE keeps Blender's default of 4096 Cycles samples, which the `production`
mode of a session would then use. The other modes set their own width and samples.

**Limits the code enforces**

| | RunPod session | Marketplace `batch submit` |
|---|---|---|
| Scenes | Private or public | Job marked `public`, Cycles, PNG |
| Worker | One RTX 4090 or 5090, OptiX, no CPU fallback | One RTX 4090, CUDA, on the image pinned in `tools/blender_channel.py` |
| Time | 60 to 14400 seconds, 1000 frames a request | 600 seconds at most, approval valid for up to an hour |
| Money | `--budget-usd`, `--project-budget-usd`, `--max-hourly-usd` and `--authorize-spend` | A preview first, then `--approve-start` with its digest |
| Blender | The Pod must match your local version | The job must match the pinned version and build |
| Assets outside the `.blend` | `.blend .png .jpg .jpeg .exr .hdr .webp .mp4` | Those except `.mp4`, plus `.tif .tiff .ttf .otf .abc .vdb .mdd .pc2 .bphys .obj .ply .stl` |
| Refused | Image sequences, tiled (UDIM) images, symbolic links, absolute paths, anything above the scene's folder | The same, plus movie textures, embedded scripts, unbaked simulation |

**Moving pictures on a Pod.** A texture that is an MP4 travels with the scene: keep it beside the `.blend`, because Blender does not
pack movies. A session refuses an image sequence, since only its first file would be sent. Make it a video. A transparent one becomes
two, colour and mask (Non-Color, into the mix that hides it). Convert the colour to BT.709 and tag it. A test frame then matched its
PNG within one level of 255.

**What a furnished room costs.** A living room with 19 lights, a fitted character and a fire on video took 8.1 s a frame at 1920x1080 and
64 Cycles samples on an RTX 4090 at USD 0.89 an hour, with the transfer. With the denoiser on the GPU as well
(`scene.cycles.denoising_use_gpu = True` in the saved file) the same room took 3.2 s a frame over 400 frames: about USD 0.80 for 1,000.
The shots differ, so read that as a large gain and not an exact ratio. An M4 Mac's GPU took about 22 s a frame, and 4 s in EEVEE. In a
40 frame test, still surfaces moved by 0.06 levels of 255 at the median.

**Pictures on a screen, a phone or a card.** `check` saves `out/scene.blend`, and those pictures sit one folder above it. The Pod
upload and `batch prepare` both refuse them. Save a packed copy of the delivery file above and start the session from that:

```bash
blender -b --factory-startup path/to/out/delivery.blend --python-exit-code 1 --python-expr \
  "import bpy; bpy.ops.file.pack_all(); bpy.context.scene.render.image_settings.color_mode = 'RGB'; bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath('//packed.blend'))"
```

For a batch, pass the copy to [`batch package`](projects/cloud-rendering/OPERATIONS.md#authored-cycles-scenes) with a `shots` list in the config.
That film has no sound. A batch refuses a scene that plays a video. For a session, copy the
MP4 beside the `.blend`, point the image at it and save.

## What success means

Measure the time from asking for a change to opening the new PNG. Hold a checked scene in memory while a director and an agent compare twenty readings of a moment. Keep the shot spec as the source for the film. Desktop streaming, distributed final encoding and automatic artistic judgement can wait.

```
director + agent -> shot spec -> blender_render check -> scene.blend
                                      |                     |
                             cameras, rig, stills           v
CLI -> private session directory -> controller -> local Blender or SSH to Pod
             ^                        |                     |
             +--- PNG, timings, edits, sheet <--- main thread + Cycles
```

## Delegating creative decisions

Agree on the intended reading, baseline, maximum minutes, maximum takes and acceptable spend before exploring. Use the [performance review loop](blender/performance-review.md) to preserve the strongest take and stop on acceptance, a limit, three consecutive misses by default, or a decision that needs the director. A comparison can contain several matched frames. Measured speed and passing technical checks cannot select the best performance. The director or agent must look at it.

## Boundaries and phases

1. Reuse the compiler output. It saves the scene before rendering checks. Existing camera placement, acting verbs, cast files and contact checks remain authoritative. A new process per frame loses that investment. Run a blocking command loop in background Blender, with no Python threads touching bpy. Apply absolute offsets after evaluating animation. Keep render quality temporary. Save named versions and recover from source plus edits.
2. Run independent variants, inspect a labelled sheet, record a choice and repeat. Keep frame and seed fixed to isolate a lighting or pose change. Use frame sweeps for timing. Test neck pitch and turn on Mara, inspect chin, eyes, collar and hand contact. Then try the existing walk, sit, reach, sip and expression beats. Recompile accepted changes and check again. Existing checks catch sliding, penetration, missed touches and sleeve stretch. Next compare evaluated joint angles and velocity between adjacent frames, then add face and finger limits, retargeting and multi-character contact tests.
3. Compare local CPU with one dedicated Runpod Secure GPU over full SSH. Existing tools/cloud_gpu.py sends independent serverless jobs and estimates per call. A Pod needs a wall clock lease that includes setup and idle time. Use [catalog availability](https://docs.runpod.io/api-reference-v2/catalog/get-a-gpu-type), [create](https://docs.runpod.io/api-reference-v2/pods/create-a-pod), set stopAt on creation and [confirm the schedule](https://docs.runpod.io/api-reference-v2/pods/update-a-pod), check returned rate and GPU, then [terminate](https://docs.runpod.io/api-reference-v2/pods/terminate-a-pod) on exit. A lost create response can still leave an orphan with storage charges. Reconcile by unique name before retrying.
4. Later compare [Modal functions](https://modal.com/docs/guide/gpu) for independent batches (L4, A10, L40S). Measure cold image load, scale down and billed idle time before choosing batch size. Existing Modal HTTP endpoints serve specific models. They cannot own this session without a Blender image and routing to the same worker.

## Session contract and risks

Start, discover dependencies, synchronise a trusted scene, report readiness, accept one operation at a time, expose progress and memory, return results locally, release on idle, deadline or failure. A cancel may sacrifice the worker. Source, accepted edits and results must survive locally. Keep a single active reservation per project, reject unknown rates and over-budget starts. Require explicit financial authorisation even with credentials. Include ephemeral disk in estimates and avoid retained volumes. See [storage charges](https://docs.runpod.io/pods/pricing). Provider billing is authoritative.

Private local files and [key based SSH](https://docs.runpod.io/pods/configuration/use-ssh) carry data. Never publish a Python endpoint, forward cloud credentials or send a project tree to a public transfer service. R2 can hold private immutable assets later. Start with a self-contained blend, hash its contents, diagnose unpacked dependencies and keep the original locally. Trust the scene and renderer as executable inputs even with auto execution disabled.

## Quality and measurement

Use the [workload comparison](blender/benchmarks/workloads.md) for measured session times from startup through cleanup, including returned files and posted charges. The table below gives targets for an already running worker.

| Profile | Size | Warm target per frame |
|---|---|---|
| inspect | 640x360 | 1 to 3 s |
| draft | 960x540 | 3 to 10 s |
| preview | 1280x720 | 10 to 30 s |
| review | 1920x1080 | 30 to 120 s |
| production | source | measure per scene |

Compare the first render separately from repeated edits (median and nearest rank p95). Include transfer and image availability, report setup separately, record versions, scene hash, settings, memory and estimated spend. Shader work inside render and simulation inside evaluation need profiler traces to separate. Does persistent data help after deformation? Can headless EEVEE match the local look on a Pod? Does a closer region outweigh a faster GPU? Compare like scenes and settings before recommending hardware.

## Acceptance and knowledge

Require a visible pose change in the same process, a range, an independently restored control, reproducible measurements, malformed request recovery and mocked billing failures before review. Live GPU claims require an authorised run with device evidence and a reconciled receipt.

Read [the Blender index](blender.md) before work. Record a significant finding in docs/blender/discoveries/ or the relevant method page in the same change. Give objective, environment, revision, attempts including failures, explanation, reproduction, evidence, limits and next practice. Mark a single run observed, a repeatable check verified, advice recommended and replaced advice superseded with a link. Promote repeated findings to a test and helper or preset, then teach the skill. Private critique and assets stay with the project. Completion includes this record.

## Operating the first version

Start with the [kitchen walkthrough and two sheets](../examples/blender-studio/README.md), [M4 results](blender/benchmarks/kitchen.md) and [pose findings](blender/discoveries/iterating-on-a-pose.md). The existing renderer remains the way to compile, check, encode and deliver. This is a working session in the toolkit catalog. For a video job, use the resulting approved clip as a file scene.

```bash
# Terminal one, after a successful check
uv run tools/blender_session.py start scratch/studio-kitchen/out/scene.blend --idle-timeout 600 --max-seconds 1800

# Terminal two
uv run tools/blender_session.py status
uv run tools/blender_session.py render --frame 450 --edits '{"mara_neck.turn":-18}'
uv run tools/blender_session.py render --frames 450-452 --mode draft --edits '{"T6_sip.lens":55}'
uv run tools/blender_session.py checkpoint look-v1
uv run tools/blender_session.py reset
uv run tools/blender_session.py restore look-v1 --restart
uv run tools/blender_session.py stop
```

* Both tools use JSON. Set `--session NAME` before the subcommand for independent runs. Keep the controller in the foreground. Local transport uses a private directory, advisory locks, atomic rename and a single writer. No listening port. Requires Python 3.10+ and local Blender even for remote preflight. Use a local filesystem. On Windows, use a private checkout with access limited to your account. The controller uses byte locks there and reports peak memory as unavailable. Windows execution still needs verification. The shell examples use Bash.
* Status shows the current frame during work, worker PID, startup, peak RSS, controls, revision and accepted edits. A dead worker restarts, checking the manifest first. Automatic recovery and explicit restart both end the session if the Blender version, build or configured device changes. A broken pipe gets one render retry. A dead controller leaves an orphaned status. Restart and restore a named version. With a live controller, `restore NAME --restart` verifies the checkpoint, restarts Blender on the same host and loads the edits. A startup failure ends the session. Ordinary restore leaves the process warm. Keep source and dependency files unchanged. Results and logs are under scratch/blender-sessions/NAME. Copy selected work to the private project before clearing scratch.
* A successful render keeps the merged edit map. `--base` starts from empty. Each frame evaluates animation and applies that map temporarily. A range is inclusive, at most 1000 frames. Request fewer frames to subsample. A failure keeps earlier accepted edits. Stop when ready. Use `cancel` during work to end the whole session, checking between provisioning calls or while waiting for Blender. A blocked call can delay cleanup. Wait for closed and check receipts.
* Keys are Blender object names followed by a dot and a field. Euler turn, pitch and roll offset local Z, X and Y in degrees. x, y and z offset translation in scene units. lens is absolute mm, energy is a light's native value, roughness targets the first Principled node of the active material and shape:Smile targets an existing shape key. Shared data users also change. Drivers, constraints, linked sockets and keyframes can mask changes. Use trusted scenes and verify visually.
* The four diagnostic widths preserve aspect ratio and use 2, 4, 12 and 32 Cycles samples with denoising, adaptive sampling and motion blur off. For a matched denoising comparison, `review-raw` keeps the review settings and disables Cycles denoising. Production keeps the file's dimensions, percentage and Cycles quality settings. A check usually saved a reduced scene, so prepare a full size source for 1080p or 4K. All profiles use Cycles, PNG and persistent data. They leave texture, subdivision and simulation settings alone to preserve silhouettes and contact. EEVEE remains available through the existing renderer. Workbench and headless EEVEE need separate device tests.
* Experiments set a fresh map per candidate. Reports include individual PNG paths, errors and timings. Use a fresh start for cold measurements. Each experiment leaves the last successful edits active. Replay selection.json with its recorded mode and a matching scene. Save the choice and critique in the project.

## Runpod rehearsal and limits

A [live RTX 4090 trial](blender/benchmarks/secure-pod.md) used the adapter with an ephemeral key and a cold Ubuntu bootstrap. A second trial pulled the prebuilt image by digest on Secure Cloud and tested fresh process recovery, matched 1080p frames and shutdown. The tests substitute the API, verify the reservation, stop timer and cleanup, and simulate cached SSH uploads.

The [portrait benchmark](blender/benchmarks/portrait.md) compares Apple Metal with a Secure RTX 5090 at 1080 × 1920. It includes startup time, failed leases and the time to return each frame to the editor.

1. Review the current [pricing](https://docs.runpod.io/pods/pricing), select a trusted Secure Cloud region if required outside this tool (automatic placement here can cross borders), and check rights to upload each asset. Set RUNPOD_API_KEY in the root .env with catalog and Pod read, create, update, exec and delete access. Either register the account SSH public key and load its private key into the local agent or pass `--temporary-key` with the supplied image. This runs ssh-keygen locally, supplies the public half as PUBLIC_KEY and removes the local identity on normal exit. Check the provider account keys too. Use a dedicated account with trusted keys.
2. Run `uv run tools/blender_session.py quote --gpu 4090 --max-seconds 600` or use 5090. This reads the catalog without provisioning. Report model, stock, price, disk allowance, duration and total estimate to the director. Agree the total budget, session limit, hourly ceiling and upload scope before proceeding. No approval means local only.
3. For an approved trial use the public image pinned as `IMAGE` in [blender_channel.py](../tools/blender_channel.py), or prepare your own vetted Linux amd64 image. Your local Blender must be the same version. The [Pod recipe](../examples/blender-studio/Pod.Dockerfile) downloads Blender 5.3.0 with a [pinned checksum](https://download.blender.org/release/Blender5.3/blender-5.3.0.sha256). Build from the toolkit root with `docker buildx build --platform linux/amd64 -f examples/blender-studio/Pod.Dockerfile -t "$TAG" --load examples/blender-studio`. Test the image locally and publish only with permission. Use the resulting registry digest in IMAGE. Never include a project or secrets in the image.
4. Only with approval and the agreed variables set, use the command below. The controller checks relative dependencies locally, queries stock again, locks one worker across the checkout and reserves the full duration at the approved rate plus an allowance for 30 GB of ephemeral storage. Allowed duration is 60 to 14400 seconds. The reservation warns at 80 percent of the session limit. Reservations for allocated Pods count toward the project cap across this checkout, even after early termination. Other checkouts and account spending are outside that lock.

```bash
uv run tools/blender_session.py start scratch/studio-kitchen/out/scene.blend \
  --cloud runpod --gpu 4090 --image "$IMAGE" --temporary-key --max-seconds 600 --idle-timeout 120 \
  --budget-usd "$SESSION_LIMIT" --project-budget-usd "$TOTAL_LIMIT" \
  --max-hourly-usd "$GPU_CEILING" --authorize-spend
```

**Allow time for a cold start.** Two trials reached the four minute limit while the provider still reported an image download. Neither returned a frame. Check the Pod events before choosing a longer wait. The optional `--provision-timeout 360` allows up to six minutes from the create request through host key verification. The default is 240 seconds. The session clock starts earlier, so a 600 second session with a six minute wait leaves at most four minutes for upload, Blender startup and rendering. The provider stop time and spending limits stay fixed. A call in progress can delay cleanup.

Run `uv run tools/blender_session.py status` with the same session name. After allocation the `provision` field shows the last observed stage, elapsed seconds, effective limit and whether startup timed out. The controller prints changes and refreshes the receipt roughly every 15 seconds while polling. The final stage remains in the receipt after termination.

| Stage | What to check |
| --- | --- |
| `confirming_stop_timer` | The provider must confirm a stop time within the session limit. |
| `waiting_for_direct_port` | Look at the Pod events for image download or container startup messages. The missing port alone cannot distinguish them. |
| `waiting_for_host_key` | The direct port appeared. The controller is waiting for the host key before transferring files. |
| `connected` | The host key is pinned. Wait for the session to report `ready` before sending render requests. |

The Pod exposes only SSH. A direct port can appear while the container is still starting. Retry Pod exec conflicts and missing host keys within the startup deadline. Fail closed on malformed keys. The controller reads the host public key via [Pod exec](https://docs.runpod.io/api-reference-v2/pods/run-a-command-in-a-pod), pins it and uses full SSH for cache, stdin and stdout. It uploads SHA256 misses and links the files into a relative tree. Uploads can use the remaining session time. Other SSH commands have a 120 second ceiling. Reuse lasts for the Pod's lifetime. Remote dependencies must be simple relative paths inside the scene directory. Supported extensions are blend, png, jpg, jpeg, exr, hdr and webp. Pack other images. Movies and image sequences cannot be packed. See [the limits above](#which-path-for-a-slow-render). Nested libraries, external caches and simulations require a separate audit. Use factory settings. Do not rely on add-ons.

Only OptiX devices are enabled remotely. Startup checks the Blender version and GPU name. A post-render nvidia-smi sample records Blender compute contexts where visible. A context alone cannot prove which kernels ran. Treat acceleration as unverified until cross-checked with Cycles logs or a profiler. No CPU fallback is offered on the Pod.

**When creation fails.** A definite rejection such as HTTP 400 closes the receipt as `rejected` and releases its reservation. The ledger keeps the attempted amount in `released_usd`. Reconciliation skips these entries. An ambiguous response, timeout or lost reply keeps the reservation pending and blocks another start. Check every page of the [Pod list](https://docs.runpod.io/api-reference-v2/pods/list-pods) before resolving it. The controller records an allocated ID before confirming the stop timer.

**Closing a terminal.** On systems with SIGHUP, a hangup requests shutdown. During creation the controller first waits for the ID so it can delete the Pod. It also handles SIGTERM and Ctrl-C. Transient deletion failures get up to two retries. An unresolved deletion leaves a `cleanup required` receipt. A forced kill or machine failure can still bypass cleanup.

**Cleanup matters.** Stop ends the session and requests Pod deletion, as do timeout, cancel and errors after allocation. There is no paid pause. The provider timer stops compute if the controller dies after scheduling. It does not delete the Pod. The creation request includes the stop time in case its reply is lost. A network fault, price mismatch, storage or delayed cleanup can exceed estimates. The local reservation cannot cap the provider invoice.

Check `uv run tools/blender_session.py pods` and the provider console after any interruption. Match the unique name and ID in scratch/blender-sessions/pod-receipts.json. Terminate only the matching orphan in the console, verify billing and absence, then record the reconciliation and set its receipt status to terminated under exclusive access. An unresolved receipt blocks new leases. Never retry a lost create blindly. The ledger contains estimates and reservations. Reconcile against provider billing before further trials.

**If creation is uncertain**, an empty list alone cannot rule out a delayed create or an earlier charge.
Verify the account, console history and settled billing with the provider. Only when you have
confirmed that no Pod was ever created, use the exact pending name from the ledger in
`uv run tools/blender_session.py resolve studio-EXAMPLE --confirm-no-creation`.
Under the lease lock this checks every Pod page and refuses if any studio Pod remains.
It marks the named pending receipt without an ID as `rejected`, records the confirmation
time and releases the reservation. It never deletes a Pod. Leave uncertain cases pending.

Run `uv run tools/blender_session.py reconcile` with billing read access after cleanup.
It queries each terminated lease by ID and UTC date range under the ledger lock.
If the controller died before recording elapsed time, recover the matching ID
and confirm deletion before marking the receipt terminated. For an allocated Pod
without a verified ID, leave it unresolved. For a recovered ID without a duration, the query includes
the current UTC day and reports controller elapsed time as `null`.
An empty bucket yields `null`. The first charge can cover only part of the lease.
Compare `billed_s` with controller `elapsed_s` and refresh after charges settle.
The clocks cover different work and need not agree exactly. The command records
posted totals locally and leaves reservations intact. The budget check counts the
higher of billed and reserved for each lease. Inspect the invoice for late charges.
