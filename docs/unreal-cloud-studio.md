# Unreal studio

**Experimental.** Use an agent to stage a scene in Unreal Editor 5.9.0, compare cameras and lights, and render short
shots, on your own machine or on a rented RunPod GPU. Nothing else in the toolkit needs Unreal. A person still has to
watch the result and approve any spending. No unattended Unreal job is registered.

## What it can do today

| You can | Evidence | Limit |
|---|---|---|
| Change a camera or a light in an open editor and get a picture back | [Mac](unreal/discoveries/metal-stage.md) and [Linux on a rented 4090](unreal/discoveries/linux-stage.md). Six 960 by 540 views took 2.6 s on the Mac and 3.7 s on Linux | A script checks the file. A person, or an agent that can see, has to judge the picture |
| Render a move through Movie Render Queue | [HD](unreal/discoveries/hd-review.md) and [linear EXR](unreal/discoveries/linear-exr.md) locally, HD on [two RunPod sites](unreal/discoveries/second-host.md) that agreed within a set tolerance | The public commands render up to 150 frames at 30 fps, at 960 by 540 or 1920 by 1080. The cloud `render` returns movies, so use the local controller for EXR |
| Import a jointed character from Blender and edit its performance | [Steps and a touch on Mac and Linux](unreal/discoveries/managed-step.md#mac-and-linux-comparison), [head and focus keys](unreal/discoveries/native-takes.md) | The commands expect the example's rig and material names |
| Save a take, delete the machine and reopen it on another one | [Speaker](unreal/discoveries/speaker-leases.md), [performance](unreal/discoveries/portable-replay.md), [successive edits](unreal/discoveries/incremental-checkpoints.md) | Covers the example project's layout. Custom plugins and settings need their own check |
| Render ten seconds in 4K with scanned trees, wind and a cloaked character | [Oak wood](unreal/discoveries/oak-wood.md), [cloaked walker](unreal/discoveries/cloaked-walker.md), [recorded walk](blender/discoveries/recorded-walk.md#in-unreal) | Made with private shot scripts and licensed trees. The toolkit has the reusable helpers, no 4K command and no project to rebuild them from |

The street and coast films reached HD and 4K for USD 0.38 to USD 1.45 of rented GPU time each. They still read as
computer graphics, and their pages say so. No film here has passed as live action.

## What you need

| For | You need |
|---|---|
| Planning and tests | The toolkit and `uv sync`. No Unreal, no account |
| A local stage | Your own Unreal Editor 5.9.0 under [Epic's terms](#licence-and-release-boundary), about 45 GiB of disk for the engine on a Mac, plus Pillow and FFmpeg. Tested on Apple silicon. Windows has not been tested |
| Blender props and characters | Blender 5.3 for the example exports |
| A rented stage | A RunPod account with `RUNPOD_API_KEY` in `.env`, money, and Epic's private 5.9.0 image [staged once](../examples/unreal-studio/README.md#stage-the-pinned-private-editor) on a private RunPod global volume. That needs a GitHub account linked to Epic and about 25.2 GB on the volume. The laptop needs no Unreal |

## First run, no cost

Start without Unreal. This plans a three-setup edit and prints what one or two workers would cost at a made-up rate. It
contacts nobody.

```sh
uv sync
uv run tools/unreal_benchmark.py plan examples/unreal-studio/shot-plan.json \
  --project examples/unreal-studio --provider example --hourly 1 \
  --staging 600 --seconds-per-frame 1 --ancillary 0.01 --summary
```

With Unreal installed, open a disposable stage and change one light. `doctor` finds the usual install paths. Set
`UNREAL_EDITOR` to the executable if it reports none.

```sh
uv run tools/unreal_controller.py doctor
uv run tools/unreal_controller.py start          # stays attached; the first start compiles shaders
# In a second terminal, once the first prints ready
uv run tools/unreal_controller.py load
uv run tools/unreal_controller.py capture
uv run tools/unreal_controller.py set Key intensity 5
uv run tools/unreal_controller.py capture
uv run tools/unreal_controller.py stop --wait
```

Compare the two pictures. The [walkthrough](../examples/unreal-studio/README.md#start-a-private-stage) continues to a
Blender speaker, six camera views and a five second movie.

## The paid path

Only a RunPod Secure RTX 4090 has rendered Unreal here. The command rents one worker for 15 to 60 minutes, opens no
inbound ports and deletes it on `stop`. An agent must never start a rental unasked.

1. **Quote first.** These two commands read the account and rent nothing.
   ```sh
   uv run tools/unreal_cloud.py quote --max-seconds 1800
   uv run tools/unreal_cloud.py pods
   ```
2. **Agree a budget.** Tell the person paying what will run, the quoted total, the time limit and which files leave the
   machine. Get an amount back. At the rate quoted in December 2026, USD 0.89 an hour plus temporary disk, 30 minutes
   is about USD 0.46. Volume storage and requests are billed separately.
3. **Start with all three limits.** `start` refuses without `--budget-usd`, `--project-budget-usd`,
   `--max-hourly-usd` and `--authorize-spend`. Sending a local take also needs `--allow-upload`. The full command is
   under [operate a saved take](../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop). For a new
   shot use `--blank` and the [radio walkthrough](../examples/unreal-studio/README.md#direct-a-new-radio-shot).
4. **Save work before the time runs out.** Bring back accepted frames, movies and the snapshot. Whatever stays on the
   worker goes with it.
5. **Delete, check, reconcile.** Do this after a failure too.
   ```sh
   uv run tools/unreal_cloud.py stop
   uv run tools/unreal_cloud.py pods        # must be empty
   uv run tools/unreal_cloud.py reconcile   # repeat until the charge posts
   ```

`pods` lists only workers this toolkit named, so look in the RunPod console as well. The provider gets its own stop
time when the worker is created, which covers a lost laptop. The budget options are checks on the laptop and cannot cap
an invoice.

**Expect to wait.** Recorded starts took between 5 and 19 minutes, mostly unpacking the engine. Group several shots into
one session. The one-rental films from 19 December posted between USD 0.38 and USD 0.82 each. The one-rental shots of
21 to 23 December were estimated at USD 0.42 to USD 0.74, with bills still to be reconciled.

**Other providers**, as of 23 December 2026. [The full position](unreal/providers.md#where-this-stands) has the reasons.

| Provider | For Unreal |
|---|---|
| RunPod Secure | Works. Use this |
| RunPod Community | Not tried. It returned no site to pin |
| Vast | Untested. No Unreal has run there, because no stop time enforced by the provider was found |
| SaladCloud | Failed. The tested images could not reach the GPU through Vulkan |
| Modal, AWS, Google, Azure | Read about only |

These results are about Unreal. Blender rendering has its own [cloud guide](blender-cloud-studio.md), with
different provider results and separate approvals.

## Where to start

Every discovery page, by the job in hand. **Older** means a later page answers the open question, so read that one first.

### Set up, save and move a stage

| Job | Page | Note |
|---|---|---|
| Run the example on a Mac and learn its faults | [A camera loop on Apple silicon](unreal/discoveries/metal-stage.md) | Timings, cache and material fixes |
| Restore a saved stage into a new project | [Recovering a speaker take](unreal/discoveries/stage-restore.md) | What a snapshot holds and leaves out |
| Reopen a saved performance on another machine | [Portable replay](unreal/discoveries/portable-replay.md) | Includes the size limits for an upload |
| Keep the chosen frames after deleting the render folders | [Recover an edit](unreal/discoveries/portable-edit.md) | Draft and HD PNGs |
| Find what fills the disk | [Stage retention](unreal/discoveries/stage-retention.md) | With [studio storage](studio-storage.md) |

### Rent a worker and get the result back

| Job | Page | Note |
|---|---|---|
| Direct a new shot from a laptop | [Directing a radio](unreal/discoveries/managed-authoring.md) | Ten-minute study, idle expiry, interrupted saves |
| Know how long a start takes | [Starting a saved take](unreal/discoveries/managed-startup.md) | 389 s once. Later starts were often slower |
| Bring one edit home | [Cloud retake](unreal/discoveries/cloud-retake.md) | Stops the editor. For several edits use the next page |
| Bring home several edits from an open editor | [Incremental checkpoints](unreal/discoveries/incremental-checkpoints.md) | Replayed on a fresh worker |
| Share one set across several episodes | [Short series](unreal/discoveries/short-series.md) | Startup took 83 percent of that rental |
| Render many short shots in one session | [Warm series](unreal/discoveries/warm-series.md) | A lead-in of six frames failed. Start from frame zero to match a reference |
| Decide between one worker and two | [Two workers](unreal/discoveries/concurrent-delivery.md) | One warm worker is cheaper. Two were 1.45 times as fast |
| Repeat an edit and know what counts as equal | [Linux reference](unreal/discoveries/runpod-reference.md) | Tolerances and the exposure chart on Linux |
| Repeat it in another data centre | [Second host](unreal/discoveries/second-host.md) | Same provider, with recovery drills |
| Stage Epic's image privately | [Epic images](unreal/discoveries/epic-images.md) | Direct pulls failed. Use its serial staging section |
| Check that a Linux host has real graphics | [Offscreen Vulkan](unreal/discoveries/runpod-vulkan.md) | Do this before the engine arrives |
| See the first Linux movie | [Five seconds on a private editor](unreal/discoveries/linux-stage.md) | Older. Start times are in Starting a saved take |
| See the first recovery after deletion | [Speaker across two leases](unreal/discoveries/speaker-leases.md) | Older. The managed command now does this |
| Plan rendering with no editor | [Offline review](unreal/discoveries/offline-rendering.md) | Older. The two reference pages above hold the live results |

### Choose a provider

| Job | Page | Note |
|---|---|---|
| Get the current answer | [Providers](unreal/providers.md) | Start here |
| See the latest screen, 19 December | [Provider review for Rain Check](unreal/discoveries/rain-providers.md) | Costs with a real production |
| Know why SaladCloud was rejected | [SaladCloud Vulkan](unreal/discoveries/salad-vulkan.md) | Three machines, two images |
| Know what blocks Vast | [Private cache on Vast](unreal/discoveries/vast-cache.md) | Prices older than the 19 December screen. The missing stop time still holds |
| See the first eligibility screen | [Cheaper hosts](unreal/discoveries/provider-eligibility.md) | Older. Its transfer-budget exclusion was replaced |

### Plan cuts, resolution and colour

| Job | Page | Note |
|---|---|---|
| Cut several cameras from one action | [Performance ranges](unreal/discoveries/performance-ranges.md) | Two clocks, one-frame test |
| Render only the frames an edit needs | [HD ranges](unreal/discoveries/hd-ranges.md) | See Warm series before trimming the start of a move |
| Review in HD | [HD review](unreal/discoveries/hd-review.md) | ProRes colour tags. Linux HD is in Linux reference |
| Keep linear light above white | [Linear EXR](unreal/discoveries/linear-exr.md) | The chart also passed on Linux |
| Check the display view | [OpenColorIO chart](unreal/discoveries/ocio-chart.md) | On the CPU, no editor |

### Light and build a set

| Job | Page | Note |
|---|---|---|
| Colour a primitive set and cut on a light cue | [Night call](unreal/discoveries/night-call.md) | Surface names, H.264 colour tags |
| Give a character metal, enamel and glass | [Character finishes](unreal/discoveries/character-finishes.md) | Also a check for parts that cross |
| Plant scanned trees with wind | [Oak wood](unreal/discoveries/oak-wood.md) | `lib/unreal_studio/foliage.py` |
| Build a wet street at night | [Rain Check](unreal/discoveries/rain-check.md) | Older. The next three revise the same set |
| Light it with Lumen and fog | [After the Storm](unreal/discoveries/after-the-storm.md) | Older. The surfaces were replaced next |
| Add photographed surfaces | [Last Orders](unreal/discoveries/last-orders.md) | Older. The storefronts were rebuilt next |
| Add depth, wood and paper, and survive a lost worker | [Shelter](unreal/discoveries/shelter.md) | Latest of the street films |
| Build a rocky coast from scans | [Súil](unreal/discoveries/atlantic.md) | Its sea grid was replaced in the next page |
| Fly over open water in one shot | [The Borrowed Wind](unreal/discoveries/borrowed-wind.md) | The grid left holes. Use its second water method |

### Characters and performance

| Job | Page | Note |
|---|---|---|
| Bring a soft character and a cloak from Blender | [A cloaked walker](unreal/discoveries/cloaked-walker.md) | `lib/blender/skin_cloth.py`, `lib/blender/ground.py`, `lib/unreal_studio/skinned.py`. Its walk was replaced by the next row |
| Make a walk look like a person's | [A recorded walk](blender/discoveries/recorded-walk.md) | `lib/blender/recorded_walk.py`. Rendered in Unreal |
| Make a cloak keep its folds | [Folds that stay](blender/cloth.md#folds-that-stay-when-the-figure-stops) | Rendered in Unreal |
| Import a jointed figure | [Two readings of a wave](unreal/discoveries/beacon.md) | Feet planted. See the next two for steps |
| Check steps and a timed touch | [Four steps and a touch](unreal/discoveries/step-contact.md) | Mac |
| Check them again on Linux | [Managed step](unreal/discoveries/managed-step.md) | Compare movement as well as whole frames |
| Check eyes and expression in the picture | [Step face](unreal/discoveries/step-face.md) | No pupils. For gaze use the next page |
| Aim the eyes, and check contact between frames | [A moment of doubt](unreal/discoveries/focus.md) | 240 Hz |
| Hold two contacts on a moving object | [Physical acting](unreal/discoveries/physical-acting.md) | Includes a fault between frames |
| Change a head turn, focus or push after import | [Native takes](unreal/discoveries/native-takes.md) | Portable replay covers the one setting it left out |
| Carry a mug between stands | [Carry shot](blender/discoveries/carry-shot.md) | Blender only. Not yet imported |
| Repair part of an animated bird | [Gannet revision](unreal/discoveries/gannet.md) | Local, no rental. Revises the next page |
| Animate a bird over rendered plates | [The Living Coast](unreal/discoveries/living-coast.md) | Older |

### Dialogue, sound and delivery

| Job | Page | Note |
|---|---|---|
| Time a mouth to a line | [Step speech](unreal/discoveries/step-speech.md) | A mechanical mouth |
| Test when a listener understands | [Listening](unreal/discoveries/listening.md) | Two reaction timings |
| Move only the smile | [Smile timing](unreal/discoveries/smile-timing.md) | Follows Listening |
| Check voice sync across cuts | [Dialogue across cuts](unreal/discoveries/dialogue-scene.md) | Works with subtitles in the file |
| Render dialogue on a rented worker | [HD dialogue intervals](unreal/discoveries/dialogue-cloud.md) | Longer actions, recovery after import |
| Hide a prop from one character | [Sightlines](unreal/discoveries/sightlines.md) | Before rendering |
| Finish films from existing plates | [Season one](unreal/discoveries/season-one.md) | Its release schedule was paused on 21 December |

For Blender to Unreal formats, axes and units read [interchange](unreal/interchange.md). The offline rendering project
keeps its [status](projects/unreal-rendering/STATUS.md), [posted charges](projects/unreal-rendering/RELEASE.md) and
[handoff](projects/unreal-rendering/HANDOFF.md) separately. Everything below is reference.

## How it works

```
director -> agent -> CLI -> private project mailbox -> editor tick -> Metal, Vulkan or DX12
                        <- JSON + named PNG         <- camera capture
                       -> sheet -> human or agent choice -> checkpoint
```

Keep one editor open across changes and keep accepted work outside its lifetime. Never treat a successful CUDA test as a
rendered frame. DX12 on Windows has not been tested.

Use Remotion for titles, UI, charts and the final edit. Choose the [Blender route](blender.md) for existing rigs,
checked contact and offline assets, and [agree a goal and a limit](blender/performance-review.md) before refining a
performance. Choose Unreal for editable staging and quick camera tests. Combine them with baked assets and approved
clips. Run [QC](qc.md) before delivery.

## Controller contract

Only the controller launches an installed full editor. The generated private project includes its own Python startup module. No Python packages are installed into Epic. The supervisor owns a lock, random run directory, deadline, idle counter and heartbeat. Each client serialises a single request under the run, writes JSON by rename and correlates a random ID. A Slate post-tick callback runs editor calls serially on the game thread. A screenshot or queue completion yields to later ticks. An independent experiment holds a lock through restoration. Timeouts leave pending work visible. Inspect before retrying. Stopping may discard unsaved changes. This is a trusted single-user filesystem protocol. It has no daemon listening for incoming commands.

* Request fields are op and id plus a full bounded scene for apply or capture. A camera has position, target and lens in mm. A point light has position, RGB and intensity. Static meshes take positive XYZ scales. Positions use cm. See [the concrete schema](../lib/unreal_studio/stage.py). No arbitrary Python, console input, URL, upload or engine object path is accepted over the relay.
* Inspect reports actual actor labels, classes and locations alongside the last managed scene and project asset paths. Treat manual edits as divergence. A complete apply reconciles toolkit actors in place when types match. Use a dedicated Stage project. This is not a general editor for existing maps.
* Checkpoints are immutable JSON takes. Save persists the current map and a stage-state.json sidecar. A saved sequence binds the current Camera, so save before authoring a cut. Restore before regenerating derived work. Stop and start after a crash. Verify components and images after recovery. No undo or guarantee of transactionality across map, material, sequence and JSON files.
* Results include elapsed seconds, IDs or paths and image hashes. Project logs stay private. CLI errors are separate from editor tracebacks. Run `uv run tools/unreal_controller.py --help` for operations. The defaults are 600 s idle and 1800 s overall including startup. Under hard interruption the local editor can outlive its controller. Verify child exit. A provider deadline is separately mandatory.

## Editor control and alternatives

Research checked 15 December 2026 against [Epic's 5.9 release](https://www.unrealengine.com/news/unreal-engine-5-9-is-now-available?lang=en) and the installed build. Pin that exact build and plugin set for repeatability. The product stage ran on Mac and Linux. The other bridges and Windows have not been tested.

| Interface | Use and trade-off |
|---|---|
| [Editor Python](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python) and Editor Utility Widgets | Python can author assets, levels, cameras and tracks inside the editor. Widgets suit a human preview panel. A one-shot Python commandlet is good for batch metadata or import checks. It does not provide our persistent Slate viewport. Packaged games do not run this editor bridge. |
| [Epic Unreal MCP](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor) | First-party editor server in 5.9, local HTTP with serial game-thread tools, extensible toolsets and no default authentication. Observed auto-start on this installation. The project requests it off. Evaluate opt-in local exploration separately. A remote studio should never forward the general editor port. |
| [Remote Control](https://dev.epicgames.com/documentation/unreal-engine/remote-control-quick-start-for-unreal-engine) | Presets expose selected controls nicely for virtual production. Broad object calls need access controls. Packaged use needs explicit runtime setup and cooked references. It cannot replace editor asset factories. |
| [chongdashu/unreal-mcp](https://github.com/chongdashu/unreal-mcp) | MIT, C++ plugin and Python client, actors and Blueprints, README targets 5.5+ and calls it experimental. Repository snapshot showed 33 commits. Requires a plugin build and a trusted editor connection. No tested 5.9 unattended guarantee. |
| [runreal/unreal-mcp](https://github.com/runreal/unreal-mcp) | [MIT](https://github.com/runreal/unreal-mcp/blob/main/LICENSE), Node with Python remote execution, README reports 5.4+, 24 commits in snapshot. Easy to extend but grants general editor scripting. Leave remote execution off. Neither commit count establishes maintenance or reliability. |
| Native editor module or runtime | A C++ module can add delegates, stable typed operations and richer GPU telemetry if Python proves insufficient. Rebuild against every target. A cooked runtime can play prepared sequences, change exposed parameters and render supported passes, but arbitrary authoring, reimport and saving editor packages require editor services. |

The initial interface is the CLI because it records complete changes, bounds calls and works without another server. Use an authenticated workstation stream for manual material graph work, troubleshooting dialogs and judging motion. Pixel Streaming adds signalling, encoding and continuous bandwidth. Measure human benefit before enabling it. For AI stills the cost to measure is request through local decode. The editor's own [automation framework](https://dev.epicgames.com/documentation/unreal-engine/automation-test-framework-in-unreal-engine) can later exercise native plugins and compare maps on pinned machines.

## Picture and motion

[Sequencer scripting](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-scripting-in-sequencer-in-unreal-engine) authors a possessable camera and transform channels. [Movie Render Queue](https://dev.epicgames.com/documentation/unreal-engine/movie-render-pipeline-in-unreal-engine) consumes a saved level and sequence. New per-job settings avoid editing a production preset. Keep PNG proof and delivery separate. Movie Render Graph is a candidate for reusable shot overrides, layers and output branches once regular queue results are stable.

| Profile | Aim on warm infrastructure | Current scope |
|---|---|---|
| inspect | under 2 s | 640 by 360 camera viewport, rough framing |
| draft | 1 to 5 s | 960 by 540 camera viewport, compare lights and colour |
| preview | 5 to 30 s | five-second queue example, deferred PNG, default sampling. Screenshot preview exceeds this target here |
| review | 30 to 120 s | [HD](unreal/discoveries/hd-review.md) at 1920 by 1080, four spatial samples. [Repeated on Linux](unreal/discoveries/runpod-reference.md) at fixed exposure |
| production | measured per scene | [Linear EXR](unreal/discoveries/linear-exr.md) with a fixed exposure chart, on Mac and Linux. [OCIO chart check](unreal/discoveries/ocio-chart.md) on CPU. Display calibration and separate passes remain open |

The stills show stronger edges and faceting than the queue frames. A viewport can change exposure between requests. For review lock filmback, shutter, aperture, focal distance, exposure and display transform. Record texture streaming completion, screen percentage, scalability, TSR history and engine and render warm-up. Test motion blur with the intended shutter. Change spatial and temporal samples independently. Record ghosting and noise before increasing either. Verify OCIO transform with a chart, alpha with a composite and supported passes against the chosen renderer. Path tracing is a separate convergence trial. Do not promise alpha or arbitrary AOVs across deferred, Lumen and path tracing.

Expand the fixed product orbit to target bounds and compare lens, dolly, crane, follow and handheld curves with one variable changed. Borrow Blender's projected bounds and line-of-sight checks. Recompute them for the actual Unreal projection, sweep the camera for collision and trace to several points on the subject at cuts and between keys. Inspect start, extremes and end. The present capture guard only detects flat or wrongly sized files. Use the [managed selection workflow](../examples/unreal-studio/README.md#direct-a-new-radio-shot) for a signed orbit from a reviewed view. Without an angle the local sequence command still uses the preset.

## Project storage and measurement

Use [local studio storage](studio-storage.md) for private archives and reviewed retention. See [stage retention findings](unreal/discoveries/stage-retention.md) for the difference between duplicate frames and eligible cleanup.

Keep source FBX, textures, animation, licence record and export script as immutable inputs. Retain the uproject, Content including external actors, Config, custom source and plugin versions, sidecar and checkpoints. Use `uv run tools/unreal_benchmark.py manifest > scratch/first.json`, then repeat with `--previous scratch/first.json` after saving and stopping. It reports changed hashes, bytes and removals. Review Config for secrets before any transfer. The private marker is local trust state. For the example stage give restore a destination that does not exist. Do not execute untrusted startup scripts. Keep engine builds and compiled plugins separately pinned. Intermediate, Saved logs, local user state and Derived Data Cache are excluded. Copy accepted frames out of Saved separately. DDC accelerates shader and asset rebuilds. It cannot recover source work.

Use private content-addressed snapshots with a manifest committed last and validated by rereading every hash. The [snapshot tool](../examples/unreal-studio/README.md#restore-the-speaker-in-a-fresh-project) saves locally and can replicate a take to a mounted private directory. The wider benchmark manifest only reports deltas. For a future approved transfer use the R2 client in tools/file_transfer.py with a private bucket and scoped access. Avoid its public fallback services. A provider volume is a cache, never the only copy. Git LFS with locking suits a small private team. Consider Perforce for concurrent binary editing and large depots. Keep engine binaries and project assets outside this public repo.

Run the reference stage twice on a cold machine and twice on the same editor. Keep the hardware, engine build, plugin hashes, OS, RHI and driver, CPU, RAM, VRAM, storage, resolution, viewport fps and utilisation samples with each report. Time provisioning, install, DDC, project load, shader completion, import, modifications, capture, transfer, decode, queue and encode separately. Supervisor startup combines several of these. It cannot isolate shader time. The probe samples NVIDIA and Vulkan when available. It cannot certify graphics. The remote relay adds round trip time. Record actual idle seconds and posted GPU, storage and transfer charges. Use the same scene, framing, resolution and warm state before comparing Blender. The existing [kitchen results](blender/benchmarks/kitchen.md) have a different workload.

For a ten-minute trial start a stopwatch at the warm request, agree on a useful difference, count only visually accepted alternatives and include review time. Supply the actual window and attributable bill to `uv run tools/unreal_benchmark.py report REPORT --window 600 --useful COUNT --posted-usd TOTAL`. Add `--finished-seconds` only for accepted footage. Missing costs remain null. Never multiply a short capture rate to claim ten minutes of useful work. Hardware ray tracing and path tracing remain unmeasured. Lumen has been used in the films above without a matched speed test.

## Licence and release boundary

**Research, not legal advice.** Read the [current Epic agreement](https://www.unrealengine.com/eula/unrealengine), [5.9 changes](https://www.unrealengine.com/news/whats-changing-in-the-unreal-engine-eula-with-5-9) and the actual terms your organisation accepted. The December 10 update covers qualifying rendered files that need no engine at playback as royalty-free Linear Products, including commercial distribution. Users working solely on those products have a seat exception. A separate exception covers groups below $10 million gross revenue in the previous 12 months including advances and fundraising. Seats count humans responsible for agents. Check mixed interactive work, live broadcasts, hosted platforms, legacy agreements and custom licences separately. Older threshold summaries are inadequate for 5.9.

Epic changed source-sharing terms in 5.9. Fork notices, release forms, Engine Product conditions and third-party rights still matter. Source access through an Epic account or authorised repository does not by itself clear a public binary or container release. Our operational choice is a privately installed build for an authorised operator. No engine distribution, keys, private plugins or example projects from Epic. Review hosted platform conditions before giving customers access. Use privately scoped backups and images with no baked credentials. No account terms accepted on behalf of the operator.

[Fab Standard](https://www.fab.com/eula) allows incorporation and private collaboration subject to terms. Check each listing, Reference Only limitations, attribution and other licences. Do not publish standalone assets. Check [MetaHuman terms](https://www.metahuman.com/license), performer permission, voice and likeness rights, AI training restrictions and plugin seats separately. Directing a scene is distinct from training a model. Keep restricted inputs and screenshots away from external inference until rights are clear.

## What is still open

1. Put the walk, cloak and foliage steps behind a public command. The 4K shots still depend on private scripts.
2. Reopen the native maps of the later films in a fresh editor before reusing them. Several pages mark this as untested.
3. Test a network loss during a request on a rented worker. A dropped client, idle expiry and an interrupted save have
   [been tested](unreal/discoveries/second-host.md#recovery-evidence).
4. Try a face that acts, a turn to camera and a crowd. No close shot of a soft character has been made in Unreal.
5. Qualify a second provider. The [conditions](unreal/discoveries/rain-providers.md#conditions-for-a-live-comparison)
   are written down.

For every significant discovery update this page or add a linked note in docs/unreal/discoveries/ before ending the
session, and add a new page to the index above. Capture objective, revision, environment, attempts, failures, cause,
outcome, reproduction, evidence, limitations, next practice and official sources. Label research, single observations,
repeated verification, recommendations and superseded advice explicitly. Keep project critique private. Promote repeated
findings to a test, helper, preset or skill.
