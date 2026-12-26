# A speaker on a turntable stage

![Three frames from Movie Render Queue](arc.jpg)

**Experimental.** Read [what it can do, what you need and what it costs](../../docs/unreal-cloud-studio.md) first. Local steps cost nothing and rent nothing. The cloud steps spend money.

These are local Unreal 5.9 frames. The camera moves and the speaker stays put. See the [measurements and failed attempts](../../docs/unreal/discoveries/metal-stage.md). Everything needed to author the geometry is here. Obtain your own licensed editor separately.

For cloud-only use, go to [private staging](#stage-the-pinned-private-editor), then [render the cloud example](#render-and-recover-the-cloud-stage). The Mac needs no local editor for these steps.

## Start a private stage

Run from the toolkit root. Use a disposable folder owned by one trusted user. Never aim this at an existing film. The controller installs its own startup script and owns every actor labelled AVT_ in its map. Keep the editor window and other clients out of the way. Normal commands print JSON. The first terminal stays attached and prints a run identifier when ready.

```sh
uv sync
uv run tools/unreal_controller.py doctor
uv run tools/unreal_controller.py start --idle-timeout 600 --max-seconds 1800
```

If necessary set UNREAL_EDITOR to the full executable path. On Mac this is inside the app under Contents/MacOS. The example pins 5.9, with Python, editor utilities, Sequencer scripting and Movie Render Queue. Check the build before starting. The first shader build may need a higher startup limit. Idle and maximum limits end the editor process only. No provider is contacted by the controller.

In terminal two try the primitive version with no Blender dependency. Keep the reference and the next PNG side by side. Inspect the dial, the shadow and the separation from the wall.

```sh
uv run tools/unreal_controller.py status
uv run tools/unreal_controller.py load
uv run tools/unreal_controller.py inspect
uv run tools/unreal_controller.py capture --mode inspect
uv run tools/unreal_controller.py set Key intensity 5
uv run tools/unreal_controller.py capture
uv run tools/unreal_controller.py create Bounce '{"type":"light","position":[-50,80,40],"color":[1,0.2,0.1],"intensity":3}'
uv run tools/unreal_controller.py checkpoint lowKey
uv run tools/unreal_controller.py save
```

Use a new checkpoint name every time. A checkpoint stores the managed scene JSON, including camera and lights. Save writes the current level and its scene sidecar. Changes to imported assets or materials require a separate project snapshot. Restore a checkpoint with `uv run tools/unreal_controller.py restore lowKey`. A full load replaces managed actors, including Bounce.

## Bring in the speaker

With Blender 5.3 installed, export into the running project. The optional reference is a neutral Cycles view. Only import trusted files. The import operation reads the fixed Product.fbx and can replace assets in /Game/Product.

```sh
blender -b --factory-startup --python-exit-code 1 --python examples/unreal-studio/export.py -- scratch/unreal/Product.fbx --reference
uv run tools/unreal_controller.py import
uv run tools/unreal_controller.py load examples/unreal-studio/product.json
uv run tools/unreal_controller.py capture
uv run tools/unreal_experiment.py cameras --mode draft
uv run tools/unreal_experiment.py variants --file examples/unreal-studio/lighting.json
```

![Six views](cameras.jpg)
![Three light settings](lights.jpg)

Each experiment prints its own directory. Open sheet.png there, inspect the full frames and use the camera report for the next command. The gallery above used view4 and the gold key and fill levels. The custom variant file maps names to absolute property changes on existing actors. Keep the Camera actor. The camera generator orbits this particular product at a fixed radius.

```sh
uv run tools/unreal_experiment.py select --file CAMERA_DIRECTORY/report.json --label view4
uv run tools/unreal_controller.py set Key intensity 42
uv run tools/unreal_controller.py set Fill intensity 3
uv run tools/unreal_controller.py checkpoint goldFour
uv run tools/unreal_controller.py save
uv run tools/qc.py --project scratch/unreal
uv run tools/unreal_controller.py sequence
uv run tools/unreal_controller.py render Arc_REPLACE_WITH_ID
uv run tools/qc.py --render PATH_FROM_VIDEO_FIELD --allow-silent
uv run tools/unreal_controller.py stop --wait
```

Use the short Arc name preceding the dot in the sequence result. The demo keys an independent 28 to 74 degree arc on the saved Camera. It keeps the chosen lens and lighting. Rebuild the sequence after replacing its bound camera. Rendering requires an empty editor queue and writes a new PNG directory at 960 by 540 by default. FFmpeg adds an H.264 MP4 when available. Run QC, inspect first, middle and last and check motion at speed. The optional `uv run tools/unreal_experiment.py preview --mode draft` creates a slower screenshot sequence with its own 29 mm lens. Use the queue for motion.

For a local HD review, append `--profile hd` to the render command. This requests native 1920 by 1080 with four spatial samples per frame. The default `--profile draft` keeps the original queue settings. Both default to 150 frames at 30 fps. For a shorter HD take, append `--bounds 86 102` to keep PNG numbers 86 through 101. See [planning HD ranges across cuts](../../docs/unreal/discoveries/hd-ranges.md). Restart an older editor supervisor before testing the new option. Keep the saved PNGs for colour work. The queue MP4 is a convenience preview. See [HD checks and limitations](../../docs/unreal/discoveries/hd-review.md).

To keep only the selected draft or HD story frames, [pack and verify a portable edit](../../docs/unreal/discoveries/portable-edit.md) before retiring the render directories.

For a local half-float sequence use the [fixed exposure chart and EXR walkthrough](../../docs/unreal/discoveries/linear-exr.md). Add `"exposure_bias": 0` to Camera, save the new stage and use `--profile exr`. Optional `--bounds 20 23` returns frames 20 through 22. This profile requires the OpenEXR reader and leaves the display transform to the edit. Use the [OpenColorIO chart check](../../docs/unreal/discoveries/ocio-chart.md) to test the display view offline.

Wait for the first terminal to exit. Restart with the same folder and inspect before editing. Compare the saved labels, positions, arc, sidecar and new capture against the selected take. To isolate several studios, place `--project scratch/another` before the unreal_controller.py subcommand and pass the same directory to the experiment. Keep separate editor processes within machine limits.

## Automated smoke test

Only run this on a **disposable** editor. The test replaces the managed scene and checks that changing the key from orange to green shifts the actual pixel colours in one PID. It needs no production assets.

```sh
uv run tools/unreal_controller.py --project scratch/verification start
# In another terminal
RUN_UNREAL_STAGE_TEST=1 UNREAL_TEST_PROJECT=scratch/verification uv run python -m unittest discover -s tests/python -p test_unreal.py
uv run tools/unreal_controller.py --project scratch/verification stop --wait
```

If a command times out, check the last editor.log in Saved/Studio under the project and run inspect. A late operation can still finish. Stop the supervisor before restarting. Never post raw logs or project state to a public issue.

## Linux graphics prerequisite

Before transferring an editor, follow the [Runpod Vulkan test](../../docs/unreal/discoveries/runpod-vulkan.md). The optional script runs independently of the editor. It requires wgpu only on the probe host.

## Restore the speaker in a fresh project

Save the map and build the sequence first. Record the Arc name, toolkit revision and editor build. Stop the supervisor and wait for exit. Use a private local store on a filesystem that supports hard links. Keep a second private copy of the store and snapshot ID outside the worker before retiring it.

```sh
uv run tools/unreal_snapshot.py --store scratch/stage-store save --project scratch/unreal --expect-sequence Arc_REPLACE_WITH_ID
# Repeat to check new_asset_bytes is zero. Substitute the returned snapshot ID below.
uv run tools/unreal_snapshot.py --store scratch/stage-store restore SNAPSHOT_ID --project scratch/ue-restored
uv run tools/unreal_controller.py --project scratch/ue-restored start
# From another terminal
uv run tools/unreal_controller.py --project scratch/ue-restored inspect
uv run tools/unreal_controller.py --project scratch/ue-restored capture
uv run tools/unreal_controller.py --project scratch/ue-restored render Arc_REPLACE_WITH_ID
uv run tools/unreal_controller.py --project scratch/ue-restored stop --wait
```

Choose a new project path under an existing directory. Inspect before loading anything. Compare the actors, imported speaker, lighting and movie against the accepted take. Only restore trusted snapshots. Hashes detect corruption and cannot establish authorship. Restore copies the data so editing a recovered asset leaves the store intact.

This example preserves StudioStage.umap, simple named asset packages and bulk data, Product.fbx when present, scene JSON and checkpoints. The controller supplies the project descriptor and Python from your checkout. Custom configuration, source, plugins, other maps, logs, caches and renders need separate handling. No network transfer occurs. See the [restore evidence](../../docs/unreal/discoveries/stage-restore.md).

## One command editor check

Run on the actual editor host with the checked out toolkit, Python and Pillow. Use an unprivileged user on Linux. Use a new directory each time. This test needs no private assets or Blender. The check command reads the editor build and controller dependencies without launching. The second command opens the editor and owns the test project.

```sh
uv run tools/unreal_smoke.py --check
uv run tools/unreal_smoke.py --out scratch/first-editor --max-seconds 600
```

Inspect reference.png and green.png alongside report.json in the output directory. Confirm a change in the key light on the same object. The report records both image hashes, mean green minus red change, startup, capture and total times. A shift above ten code values and one editor PID are required. The supervisor stops on completion or error. Its runtime limit only covers the editor. Set a separate provider deadline before any lease. On failure keep supervisor.log and stage/Saved/Studio private. Check the actual graphics adapter separately. Read the [image investigation](../../docs/unreal/discoveries/epic-images.md) before attempting a remote run.

To prepare the test without transferring a checkout, use a clean trusted revision and a new ZIP path. The explicit inputs include the primitive scene and controller. Review the files before transfer. Verify the printed SHA256 at the destination before extracting into a new private directory. The host still needs Python, Pillow and its own licensed editor.

```sh
uv run tools/unreal_smoke.py --bundle scratch/editor-check.zip
# On the authorised host after transfer and verification
python3 -m zipfile -e editor-check.zip editor-check
python3 editor-check/tools/unreal_smoke.py --check
python3 editor-check/tools/unreal_smoke.py --out result
```

## Copy a saved take to private storage

Use a verified private mount and an existing destination directory with one writer. Keep the ID and an independent copy outside the worker. Use the local store for save. After copying, restore from the replica into a new local project on the next host.

```sh
uv run tools/unreal_snapshot.py --store scratch/stage-store replicate SNAPSHOT_ID --to /vault/takes
uv run tools/unreal_snapshot.py --store /vault/takes restore SNAPSHOT_ID --project scratch/recovered
```

A repeat checks existing hashes and skips unchanged writes. The manifest is written last. See the [two-host test](../../docs/unreal/discoveries/stage-restore.md#replicating-across-data-centres). Store finished MP4s and review sheets separately.

## Prepare a movie worker without a checkout

Run the following on the laptop in a trusted checkout. Use a fresh filename. The ZIP contains an explicit list of toolkit files including the editor scripts, camera experiments, snapshot tools, example scenes and both image helpers. It includes no editor, FBX, user project or credentials. For the speaker, [export Product.fbx](#bring-in-the-speaker) separately using Blender. Record the ZIP hash from the JSON response and the FBX hash with `shasum -a 256 Product.fbx`.

```sh
uv run tools/unreal_smoke.py --worker-bundle scratch/movie-worker.zip
```

Transfer the ZIP over the private connection. After installing Python on the disposable graphics host, verify the expected hash from the laptop before extraction. Use a fresh directory, readable by ue4. Keep that user unprivileged. The smaller --bundle archive above only supports the lighting check with an installed editor.

```sh
echo "${EXPECTED_SHA256:?set the trusted ZIP digest}  movie-worker.zip" | sha256sum -c - &&
    mkdir /opt/toolkit &&
    python3 -m zipfile -e movie-worker.zip /opt/toolkit
```

## Stage the pinned private editor

These commands are for an authorised operator on **separate disposable Linux hosts**. Do not run staging on the laptop. Both hosts need an independently enforced provider deadline, a private volume mounted at /vault and no public ports. The examples require the matching 5.9.0 image. Requalify layer layout and tests before changing the pin.

### Set up a private transfer

Link the operator's GitHub and Epic accounts using [Epic's guide](https://www.unrealengine.com/en-US/ue-on-github). Accept the invitation and confirm that the operator can open EpicGames/UnrealEngine. Review the [licence notes](../../docs/unreal-cloud-studio.md#licence-and-release-boundary) and [Runpod storage costs](https://docs.runpod.io/storage/globalvolume/overview). Never use a public or team-wide mount for restricted files.

In the Runpod console, create a private global volume or use an existing approved one. Mount it at /vault. The first 100 GB allowance is shared across the account. Allow at least 25.23 GB for this image plus request charges and any other data. Keep the Pod container disk separate. The volume survives Pod deletion and storage and request charges can continue. Agree when to remove it.

1. For the one-time transfer, start a small trusted Python 3.12 worker with enough local space for the largest compressed layer plus overhead. We used 32 GB. Expose a short-lived GHCR read:packages credential to that worker alone as EPIC_PULL_TOKEN through provider secret injection. The Runpod Secrets name omits the RUNPOD prefix. The template reference adds it. In [Runpod Credentials](https://console.runpod.io/user/credentials) use Secrets, name it UNREAL_GHCR and enter a [short-lived classic GitHub token](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) with only read:packages. In the Pod template set EPIC_PULL_TOKEN to `{{ RUNPOD_SECRET_UNREAL_GHCR }}`. Keep the token out of commands, shell tracing and project data. This differs from Container Registry Auth, which covers provider image pulls.
2. Supply only stage_image.py from this checkout, or run the public checkout on the private worker. Use one writer. For a provider command session, keep the Pod alive with a bounded foreground command and check that /vault really mounted before launch. The worker downloads one blob at a time onto disposable storage. It checks size and hash, copies to the mounted cache, checks the copy and publishes manifest.json last. A retry rereads existing objects and skips verified downloads. On a short read in the same process, it can resume if the server returns the exact requested byte range. Restarting the process loses any unfinished local layer. A partial write on the volume fails closed. Inspect privately before any repair. The script does not delete or replace damaged objects.
3. Require the complete record before shutting down the transfer worker. Terminate it and verify deletion. Revoke the temporary credential when the cache is confirmed. Never give the editor worker a registry token.

```sh
python3 examples/unreal-studio/stage_image.py --mount /vault --username YOUR_GITHUB_LOGIN
```

If a transfer failed on a large file, wait for the registry cooldown, then rerun the same command with `--largest-first` on the same volume. This changes download order only. It leaves the original manifest order intact. A 429 is a reason to wait. Never start multiple writers to force progress.

### Host dependencies used on the 4090

The test used a fresh Ubuntu 24.04 amd64 Pod, image `docker.io/library/ubuntu@sha256:b7521181b30c566b297c6b60a0a59124213353c05552c67c76285ffef2866486`. The following setup is for a disposable container only. Set NVIDIA_DRIVER_CAPABILITIES to graphics,utility,compute,video,display and NVIDIA_VISIBLE_DEVICES to all at creation. Use one GPU, 160 GB of temporary disk and a private global volume at /vault. No registry secret is needed for this worker. Leave ports closed and use a provider command session. Set a provider stop deadline and a shorter foreground lifetime such as `timeout 3420 sleep 3400` for a one-hour test. Recheck the deadline and ensure termination on exit. Terminate early when finished.

Install these dependencies as the container administrator. Put a trusted copy of the toolkit in a directory the editor user can read. The smoke ZIP covers the initial check. For the movie use the [movie worker ZIP](#prepare-a-movie-worker-without-a-checkout) or a trusted checkout including the experiment, review and snapshot tools. The test transferred only the required scripts and example files.

```sh
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y --no-install-recommends \
    ca-certificates ffmpeg python3 python3-pil libegl1 libgl1 libglx0 \
    libvulkan1 vulkan-tools libasound2t64 libatk1.0-0t64 libatk-bridge2.0-0t64 libcairo2 \
    libfontconfig1 libfreetype6 libgbm1 libglu1-mesa libnss3 libnspr4 \
    libpango-1.0-0 libpangocairo-1.0-0 libsm6 libxcomposite1 libxcursor1 libxdamage1 \
    libxi6 libxkbcommon-x11-0 libxrandr2 libxrender1 libxss1 libxtst6 \
    libxv1 x11-xkb-utils xdg-user-dirs xdg-utils libavahi-client3 libxinerama1 \
    libxext6 libxfixes3 libxkbcommon0 libx11-xcb1 libpulse0 libdrm2 \
    fonts-dejavu-core
useradd --create-home --shell /bin/bash ue4
install -m 700 -d -o ue4 -g ue4 /home/ue4/runtime
```

Open an unprivileged shell. Change /opt/toolkit to the actual readable checkout. Verify the NVIDIA adapter before starting the restore commands. Keep the working project on local storage.

```sh
runuser -u ue4 -- env -i HOME=/home/ue4 USER=ue4 PATH=/usr/local/bin:/usr/bin:/bin XDG_RUNTIME_DIR=/home/ue4/runtime LANG=C.UTF-8 /bin/bash
cd /opt/toolkit
vulkaninfo --summary
```


### Restore on a graphics worker

On a fresh Linux amd64 graphics worker, use local executable storage and mount the same volume. The second command below verifies each selected layer locally before extracting just the editor tree. It requires GNU tar and an unprivileged user. The host supplies its own drivers, Vulkan loader, runtime libraries, Python and Pillow. No system libraries from the registry are installed by this helper. Leave space for the expanded editor, one temporary layer, shader cache, project and outputs. The optional full image check reads every blob and incurs storage requests.

```sh
cache=/vault/epic-24aec43b98e8adce5608901e80f7ae69c1374ff897cc9be93110b8117f49211d
python3 tools/unreal_benchmark.py image-cache "$cache"
python3 examples/unreal-studio/restore_engine.py --cache "$cache" --out "$HOME/UnrealEngine"
export UNREAL_EDITOR="$HOME/UnrealEngine/Engine/Binaries/Linux/UnrealEditor"
python3 tools/unreal_smoke.py --check
python3 tools/unreal_smoke.py --out "$HOME/test-result"
```

Review both PNGs and the selected graphics adapter. Keep an independent project snapshot. Stop and terminate the worker before the deadline. The [image delivery log](../../docs/unreal/discoveries/epic-images.md) distinguishes measured results from open checks.

## Render and recover the cloud stage

![First, middle and last frames of the Linux primitive stage](cloud-arc.jpg)

Use two private command sessions as ue4 on the graphics worker. In each, start in /opt/toolkit and export UNREAL_EDITOR as above. Keep the supervisor attached in the first session. Wait for its ready record. The timeout covers this editor only. Check the remaining Pod lifetime independently.

```sh
python3 tools/unreal_controller.py --project "$HOME/film" start --idle-timeout 420 --max-seconds 1500
```

In the second session run the following. Inspect the returned sheet.png before choosing a label. Set REPORT to the full report.json path from this camera run. The example uses view2. The sequence uses its own fixed arc starting at the same azimuth as view2.

```sh
film="$HOME/film"
python3 tools/unreal_controller.py --project "$film" load
python3 tools/unreal_controller.py --project "$film" inspect
python3 tools/unreal_experiment.py cameras --project "$film" --mode draft
# Set REPORT after reviewing the sheet
python3 tools/unreal_experiment.py select --project "$film" --file "${REPORT:?set REPORT}" --label view2
python3 tools/unreal_controller.py --project "$film" save
python3 tools/unreal_controller.py --project "$film" sequence
# Set ARC to the generated Arc_ name without /Game/ or the dot suffix
python3 tools/unreal_controller.py --project "$film" render "${ARC:?set ARC}"
python3 tools/unreal_controller.py --project "$film" stop --wait
```

The --wait option allows 30 seconds for the supervisor lock to clear. On timeout, check the supervisor before saving. A missing session.json alone does not establish that shutdown finished. Keep the MP4, key stills, camera report and sheet outside the disposable worker. Check their SHA256 after transfer. Run `uv run tools/qc.py --render downloaded.mp4 --allow-silent` on the laptop and inspect movement. With an approved private volume and one writer, save the project separately.

```sh
mountpoint -q /vault && mkdir -p /vault/studio-takes || exit 1
python3 tools/unreal_snapshot.py --store "$HOME/snapshots" save --project "$film" --expect-sequence "$ARC"
# Set TAKE to the returned snapshot hash
python3 tools/unreal_snapshot.py --store "$HOME/snapshots" replicate "${TAKE:?set TAKE}" --to /vault/studio-takes
python3 tools/unreal_snapshot.py --store /vault/studio-takes restore "$TAKE" --project "$HOME/recovered"
```

Back up the snapshots directory and hash independently. Repeat the supervisor command with "$HOME/recovered" as the project. In session two run inspect, render and stop against that same project with the original ARC. Skip load so the saved scene is tested directly. Compare both movies and retrieve evidence before terminating the Pod. Check the Pod list, persistent storage and billing. See [measurements and limitations](../../docs/unreal/discoveries/linux-stage.md).

## Compare two speaker leases

See [live timings, frame comparisons and shutdown findings](../../docs/unreal/discoveries/speaker-leases.md).

Use the same approved cache, bundle and build for both leases. The following replaces the primitive load on the first worker. Set SOURCE_SHA256 from the trusted Blender export and put that file in the home directory of ue4. Run from /opt/toolkit as ue4 after the editor is ready.

```sh
film="$HOME/film"
echo "${SOURCE_SHA256:?set the trusted FBX digest}  $HOME/Product.fbx" | sha256sum -c - || exit 1
cp "$HOME/Product.fbx" "$film/Product.fbx"
python3 tools/unreal_controller.py --project "$film" import
python3 tools/unreal_controller.py --project "$film" load examples/unreal-studio/product.json
python3 tools/unreal_controller.py --project "$film" capture
python3 tools/unreal_experiment.py cameras --project "$film" --mode draft
# Set REPORT to this camera report. Reproduce the Mac choice for comparison.
python3 tools/unreal_experiment.py select --project "$film" --file "${REPORT:?set REPORT}" --label view4
python3 tools/unreal_controller.py --project "$film" set Key intensity 42
python3 tools/unreal_controller.py --project "$film" set Fill intensity 3
python3 tools/unreal_controller.py --project "$film" checkpoint goldFour
```

Continue from save in [the movie example](#render-and-recover-the-cloud-stage). Also retain the inspect result before rendering. After the snapshot replicates, retrieve a separate backup, first movie and records, then terminate and verify deletion. Record TAKE and ARC on the laptop. On the second worker extract the engine and restore TAKE into a fresh project **before** starting the supervisor. Only send the public worker ZIP to this host. The take includes Product.fbx. Inspect before making edits. Compare the actors, mesh, checkpoint, sequence and engine build. Render ARC directly, retrieve the movie, shut down and verify deletion.

On the laptop, check both movies with QC and compare the decoded frames. This command requires FFmpeg and ffprobe. It checks matching dimensions and pixel format, 150 frames at 30 fps starting at zero, and reports the lowest scoring frame using zero-based numbering. Review that frame and the motion. There is no automatic artistic acceptance threshold.

```sh
uv run tools/unreal_benchmark.py compare-arc first.mp4 replay.mp4
```

## Direct a new radio shot

Use a laptop with the toolkit, Pillow, FFmpeg and the configured Runpod account. The editor runs on a private GPU. Read [lease controls](#operate-a-saved-take-from-the-laptop) first. Use a staged private editor cache and an existing writable /vault/studio-takes on the same operator-only volume. Check quote, stock, previous receipts and upload approval before spending. Start with the approved limits from the replay example, replacing `--take "$TAKE"` with `--blank`. Supply exactly one source. A blank start creates an empty project on temporary disk. A restored session refuses review, selection and publication.

The radio is a new arrangement of built-in shapes. To try your own composition, copy radio.json and edit the actors in the copy. Keep Camera, Key, Rim and Fill and centre the product near (0, 0, 50) cm. Review validates a complete scene before contacting the worker. It accepts the [stage vocabulary](../../lib/unreal_studio/stage.py) except for the imported product, which needs a separate import. A new review replaces the managed scene. Save the choice before stopping.

```sh
uv run tools/unreal_cloud.py inspect
uv run tools/unreal_cloud.py review examples/unreal-studio/radio.json
```

Open the returned sheet. The first row compares the reference, blueHour and gold. The six remaining views each use the original lighting. The controller restores the baseline after the sweep. Choose one light and one camera. The following example starts at view3 and turns 24 degrees about its target. A positive angle moves the camera from negative X towards negative Y. Use a signed angle up to 45 degrees. The lens, target and height stay fixed.

```sh
uv run tools/unreal_cloud.py select "$REPORT" --light gold --view view3 --degrees 24 \
  --reason "Keep the dial clear of the cabinet edge as the grille turns towards us"
uv run tools/qc.py --project examples/unreal-studio
uv run tools/unreal_cloud.py render "$ARC"
uv run tools/qc.py --render "$MOVIE" --allow-silent
```

Use the review report path for REPORT. Selection returns the combined preview, journal path and ARC. Check that the first movie frame matches the preview composition. Inspect the midpoint and end. To change direction, select again before publication. Keep the chosen journal, sheet, report, images and movie together outside the worker. Multiple sequences share one map. Each selection saves the latest lighting into that map. Use the chosen Arc from the journal for recovery.

```sh
uv run tools/unreal_cloud.py publish "$JOURNAL"
uv run tools/unreal_cloud.py stop
uv run tools/unreal_cloud.py pods
uv run tools/unreal_cloud.py reconcile
```

Publish ends the editor session. It checks the current scene against the journal, waits for the editor to exit, saves a content-addressed snapshot and replicates it to the private volume. It returns a receipt, snapshot ID and independent laptop store after checking the downloaded objects. Leave several minutes for this step. The worker stays available for up to four minutes after replication, within the original timeout. After a lost response, repeat publish with the same journal while the worker is available. The pending record identifies the requested selection. A local receipt lets the controller resume retrieval. A failure during retrieval may leave a published snapshot. Inspect the receipt before a new lease. Always check cleanup. Keep the local store and receipt safe. The volume is a cache.

For an approved recovery trial, recheck the quote and start a different worker with `--take "$SNAPSHOT"` using the new ID. Pass the publication receipt to verify before any scene change. Compare the returned frames and both decoded movies.

```sh
uv run tools/unreal_cloud.py verify "$RECEIPT"
uv run tools/qc.py --project examples/unreal-studio
uv run tools/unreal_cloud.py render "$ARC"
uv run tools/unreal_cloud.py stop
uv run tools/unreal_cloud.py pods
uv run tools/unreal_cloud.py reconcile
uv run tools/qc.py --render "$REPLAY" --allow-silent
uv run tools/unreal_benchmark.py compare-arc "$MOVIE" "$REPLAY"
```

## Compare two Beacon performances

[Beacon](performer.py) is an original mechanical character built with Blender primitives. The feet stay planted. A blink and turn precede a wave. A second reading delays the arm and mouth by 20 frames. Both use a single skeletal mesh, a single ten second action and a locked camera. This tests a rigid jointed character. For a separate local moving-root trial see [four steps and a touch](../../docs/unreal/discoveries/step-contact.md). For independent pupils, a glance into the lens and a 240 Hz hand check see [A moment of doubt](../../docs/unreal/discoveries/focus.md). For a silent listener and a local first viewing with sound, see [When does the listener understand?](../../docs/unreal/discoveries/listening.md). For a local timed line, use the [speech cue handoff](../../docs/unreal/discoveries/step-speech.md). Retargeting remains open. A person's walk was tried separately in [a recorded walk](../../docs/blender/discoveries/recorded-walk.md).

Use a new private directory and Blender 5.3. The export writes Beacon.blend, Beacon.fbx and source.json with the material palette and joint positions. Preserve all three separately. Use the actual path to your Blender binary.

```sh
P=scratch/beacon-source
mkdir "$P"
"$BLENDER" --background --factory-startup --python-exit-code 1 \
  --python examples/unreal-studio/performer.py -- "$P"
shasum -a 256 "$P/Beacon.fbx"
```

**Local editor.** Start a disposable stage as above. Put the original Beacon.fbx in the project root. With that editor running, use the matching project path for every command. Save the map before creating either binding.

```sh
uv run tools/unreal_controller.py --project "$PROJECT" load examples/unreal-studio/beacon.json
uv run tools/unreal_controller.py --project "$PROJECT" cast
uv run tools/unreal_controller.py --project "$PROJECT" save
uv run tools/unreal_controller.py --project "$PROJECT" sequence --reading prompt
uv run tools/unreal_controller.py --project "$PROJECT" sequence --reading pause
```

**Longer actions.** Use `sequence --clip-start 150` to take the second five seconds of an imported 30 fps action. Add `--degrees 8` for a small camera move. Keep `--reading` for the two named, locked comparisons. See [local shot timing and the one-frame test](../../docs/unreal/discoveries/performance-ranges.md).

For a step export, see the [managed step checks](../../docs/unreal/discoveries/managed-step.md) before arranging a worker. Use the [rendered motion comparison](../../docs/unreal/discoveries/managed-step.md#compare-rendered-motion) with both step movies.

**Private worker.** The laptop needs no editor. Quote first and use the [lease controls](#operate-a-saved-take-from-the-laptop) with --blank. Obtain separate approval for transferring the FBX. Set SHA to the approved digest. The perform command accepts one trusted binary export named Beacon.fbx up to 2 MiB. It sends the file to the disposable worker and checks the bytes there. Use only a new blank stage. The command stages both readings, checks the imported rig and returns two Arc names and two private journals. Render the Arc names without the /Game/ prefix.

```sh
uv run tools/unreal_cloud.py perform "$P/Beacon.fbx" --sha256 "$SHA" --allow-upload
uv run tools/qc.py --project "$P"
uv run tools/unreal_cloud.py render "$PROMPT_ARC"
uv run tools/qc.py --project "$P"
uv run tools/unreal_cloud.py render "$PAUSE_ARC"
uv run tools/qc.py --render "$PROMPT_MOVIE" --allow-silent
uv run tools/qc.py --render "$PAUSE_MOVIE" --allow-silent
uv run examples/unreal-studio/check_beacon.py "$PROMPT_MOVIE" "$PAUSE_MOVIE"
```

Check frames 0, 23, 47, 64, 84 and 149 against the source. Watch the arm silhouette and the direction of the turn. The [pixel checks](check_beacon.py) rely on this camera, subject, lighting and palette. A stable sole row measures vertical image drift only. Preserve the chosen journal, both movies and a written decision. For an approved private snapshot, publish the chosen journal as in the radio example before stopping. Keep the original FBX and editable Blender source separately. Always run stop, pods and reconcile. See [the performance trials](../../docs/unreal/discoveries/beacon.md).

## Operate a saved take from the laptop

This experimental path runs a **disposable replay session**. It needs the toolkit and a configured RUNPOD_API_KEY on the laptop. It does not need a local Unreal install. Keep a separate backup. To author a fresh shot, use the [blank stage workflow](#direct-a-new-radio-shot). Manual edits on temporary disk disappear on deletion.

1. Complete [private staging](#stage-the-pinned-private-editor) once. Use the same licensed 5.9.0 build and an operator-only global volume. The worker expects the verified image in /vault/epic-DIGEST and a [replicated snapshot](#copy-a-saved-take-to-private-storage) in /vault/studio-takes. Keep the approved volume ID, original 64-character snapshot ID and saved Arc name in private records.
2. Run quote and pods from the toolkit root. Confirm current pricing, availability, volume charges, account scope, approval and remaining budget. The provider chooses among eligible locations. Repeat --data-center with IDs from quote on both quote and start to restrict placement. Confirm storage residency separately. The Pod gets access to the entire volume. Use a dedicated volume.
3. Set VOLUME and TAKE locally. The commands below illustrate an approved 30 minute session at up to $0.89 per GPU hour. Replace all three limits with agreed amounts. A lease runs from 900 to 3600 seconds and the idle limit from 60 to 900. Start blocks through readiness and emits progress on stderr. Run the subsequent commands only after success.

```sh
uv run tools/unreal_cloud.py quote --max-seconds 1800
uv run tools/unreal_cloud.py pods
uv run tools/unreal_cloud.py start --volume "${VOLUME:?private volume ID}" --take "${TAKE:?snapshot hash}" \
  --max-seconds 1800 --idle-timeout 420 --max-hourly-usd 0.89 \
  --budget-usd 0.48 --project-budget-usd 1 --authorize-spend
```

For a trusted snapshot held on the laptop, keep the same engine volume and take ID. Add `--local-store "$STORE" --allow-upload` to the start command above. This supplies the snapshot objects from the private directory in place of the replica on the volume. It transfers all assets referenced by that snapshot, including other sequences in the same project. Confirm permission for the entire snapshot. The engine still comes from the volume. The upload consumes lease time. Allow for both transfer and engine startup. See [portable replay](../../docs/unreal/discoveries/portable-replay.md).

The worker checks the ZIP, restores verified layers to temporary disk, checks Vulkan and the restored take and starts a non-root editor. A slow package mirror or unavailable cache can consume the whole allowance. No automatic retry of a billable create occurs. Commands use authenticated provider exec with no inbound ports. The Pod receives neither the local Runpod credential nor an Epic pull token.

```sh
uv run tools/unreal_cloud.py status
uv run tools/unreal_cloud.py inspect
uv run tools/unreal_cloud.py capture
# Choose an existing Arc name from inspect, without /Game/ or the dot suffix
uv run tools/unreal_cloud.py readback "${ARC:?saved Arc name}"
uv run tools/unreal_cloud.py render "$ARC"
# For HD, choose the saved shot interval instead of a full draft
uv run tools/unreal_cloud.py render "$ARC" --bounds 6 106
```

Capture and render return a local file and SHA256. The limit is 16 MiB per file. Inspect the result, run QC and save accepted footage outside scratch. Always finish with stop and check the Pod list, including after an idle exit or media failure. Stop deletes the leased worker and all temporary files. The private volume survives.

```sh
uv run tools/unreal_cloud.py stop
uv run tools/unreal_cloud.py pods
uv run tools/unreal_cloud.py reconcile
```

**Recovery.** During startup use Ctrl-C or `uv run tools/unreal_cloud.py cancel LEASE_NAME` from a second terminal and verify cleanup. After a lost create response, check pods and the private scratch/unreal-leases/pod-receipts.json. Run stop to recover and terminate a matching named worker. For a pending entry without an ID, only after confirming in provider records that creation never occurred, use `uv run tools/unreal_cloud.py resolve LEASE_NAME --confirm-no-creation`. For any ambiguous outcome inspect the provider console before another lease. A stopped Pod can remain listed. Confirm deletion.

**Limits.** Blender and Unreal share an allocation lock within one checkout. Separate checkouts and machines still require operator coordination. The project limit covers this ledger only. It conservatively counts previous reservations or larger posted charges. Two example reservations of about $0.457 leave too little for a third under a $1 project ceiling, even after reconciliation. Deduct earlier experiments, other checkouts and persistent storage from the available project budget separately. The reservation includes temporary disk using a 28 day month. The limits are client checks. They cannot cap a provider invoice. Independent stopAt and a shorter foreground timeout protect against losing the laptop connection. Termination on exit covers normal idle shutdown. If the provider only stops a worker, use stop to finish cleanup. Reconcile again when billing posts. See the [startup log and limitations](../../docs/unreal/discoveries/managed-startup.md).

### Reuse the editor layers

For an approved private copy only, use a trusted read-only source and a dedicated private destination with one writer. Verify both mounts, permissions and free space first. The destination must support atomic rename. The default preview hashes destination layers and reports missing payload bytes before copying. The source manifest must match the pinned digest. Missing source blobs are checked during copy. Run beside the destination because verification reads entire objects.

```sh
python3 examples/unreal-studio/cache_editor.py "${SOURCE:?}" "${TARGET:?}"
python3 examples/unreal-studio/cache_editor.py "$SOURCE" "$TARGET" --copy
```

Use a private POSIX filesystem supporting file and directory sync. A hard interruption can strand up to 13.4 GB in a .editor-copy- directory. Confirm the writer has exited and inspect the abandoned directory before clearing it. The helper blocks further copying until it is gone. A retry reuses completed layers. Use a fresh directory after corruption. Supply TARGET to restore_engine.py as its cache. This subset cannot run as a container or pass a full image audit. No endpoint, credentials or provider are configured by the script. See [cost and shutdown constraints](../../docs/unreal/discoveries/vast-cache.md).
