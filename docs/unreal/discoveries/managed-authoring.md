# Directing a radio from a laptop

15 December 2026. Base e6001f8 with the managed authoring changes. The test asks whether the first frame of a new movie can follow a recorded camera choice. The earlier speaker replay used a prepared map and a preset arc independent of its still. Keep that reference unchanged. See the [operator steps](../../../examples/unreal-studio/README.md#direct-a-new-radio-shot).

## What to check offline

Run `uv run python -m unittest discover -s tests/python -p 'test_unreal*.py'` without an editor or credentials. Start accepts exactly one of blank and take. The first failing test reached a mocked provider when both were present. The parser and allocation path now reject ambiguous input before checking stock. Run the tests with temporary allocation locks. Using the live scratch lock made the mock tests fail while an unrelated startup held it.

Compare three independent light treatments and six angles. Each starts from the same validated radio scene. Reject a changed sheet, incomplete review or mismatched settings. Choose a camera and light, then check the combined preview. A positive signed angle rotates counterclockwise in XY about the target. Frame zero uses the selected properties verbatim. Later keys ease about the target at constant height and radius. The existing sequence command without an angle retains its preset path.

A publication request ends the editor. The foreground worker waits for the supervisor to exit before saving. It checks for the chosen sequence, replicates the manifest last and stays alive briefly for retrieval. The laptop validates the manifest, individual objects and scene before exposing its own manifest. A second publish with the same journal after a local receipt was written can retry the download while the worker is still up. A simulated interruption tested this path. This does not establish recovery from an editor crash or a partial volume write.

## Measurement

Use `uv run tools/unreal_benchmark.py report "$REPORT" --window "$SECONDS_OBSERVED" --useful "$COUNT"` with elapsed time through visual review. Capture times measure the editor request. Round trips also include the stage change, transport, polling and verified local file. The report wall time includes baseline restoration and sheet creation. Only a measured 600 second window qualifies for the ten minute count. Use actual posted costs when available.

## Iceland authoring trial

15 December 2026. A laptop client ran the managed commands without launching a local editor. One quote went stale before allocation. A separate create returned HTTP 400, with a rejected receipt, zero reservation and an empty Pod list. On the next approved attempt EUR-IS-2 started the pinned private build 61469031 on a Secure RTX 4090. Extraction took 445.81 s. Editor startup took 41.89 s. The controller returned ready after 540.63 s. Inspect showed an empty actor list and scene. The map already existed.

The first review used radio.json. The second moved the backdrop from X 200 to 410 cm and changed the lights. Each sheet returned three lighting treatments and six independent camera views. The two sheets took 93.98 and 90.53 seconds respectively. Median editor capture across all 18 stills was 0.535 s. Median time through verified local delivery was 9.413 s. The latter includes a separate apply and capture, provider calls, two polling loops and file reads. Batch those operations before treating engine time as a prediction of review speed.

A measured 600 second window started at the first warm review request. It included both sheets, agent inspection, four distinct moves, one repeat, delivery and QC. The criterion was a readable grille and dial with a clear handle silhouette. The agent counted three useful interpretations, rejecting a distracting shadow on the fourth. This is a single review, with deliberation and idle time included. The count excludes the repeated render and individual sheet tiles.

The chosen move used gold and view3, turning 34 degrees about the target. Frame zero matched the chosen composition by visual inspection. Frames 75 and 149 turned towards the face. The same editor PID applied the original choice after three other movies. Decoded comparison of the two renders gave mean SSIM 0.995738 across 150 frames. All five silent clips passed QC. Each selection saved a new Arc. All five sequences remain in the project, sharing the latest saved map. Earlier lighting treatments require their own journal and a fresh apply.

Publication replicated nine files plus the manifest. The independent laptop store contained 351,415 bytes. A restore and save without an editor reproduced the same digest and added zero bytes. After deletion the studio Pod list was empty. Elapsed time including deletion was 1,205.80 s. At $0.89 per GPU hour with the temporary disk allowance the estimate was $0.306 before volume requests. Billing was initially empty.

## Recovery in Romania

The next Secure RTX 4090 in EU-RO-1 started from the snapshot ID. It verified and unpacked the engine in 349.04 s, restored the nine files in 1.83 s and started the editor in 29.39 s. The controller returned ready after 431.52 s. Before an apply or capture, inspect matched the complete scene, 20 actors with classes and positions, and eight asset paths. The selected sequence rendered directly. Its queue took 7.65 s. The silent movie passed QC. Visual checks at frames 0, 75 and 149 agreed with the chosen shot. All 150 decoded frames at 960 by 540 and 30 fps gave mean SSIM 0.995732, minimum 0.995163 at frame 88. The file hashes differed.

With a 120 second idle limit, the client ended after retrieval. Only provider list calls followed. The Pod was still listed at 16:01:13 UTC and absent at 16:01:20, before the stop command closed the receipt. The empty list was verified again. This tests inactivity after client exit. A network partition during an active request and a provider deletion failure remain untested. The interval through receipt closure was 611.02 s, about $0.155 at quoted rates. Both receipts still awaited billing at that check.

## Interrupted publication

A local intent now records the decision before the stop request. A simulated lost response after delivery resumed by checking the worker marker and reading the publication result. The test observed one stop. A conflicting journal was rejected. A simulated interruption before writing the local snapshot index left the earlier take recoverable. The next local save succeeded. A partial write on a mounted volume can still require a fresh prefix. See [replica limits](stage-restore.md#replicating-across-data-centres).

## Editor interruption on the Mac

After the cloud trials, a separate local test used the installed Mac Unreal 5.9.0 build 61469031 and two new scratch projects. A map save and its JSON description can get out of step. The editor now creates .save-pending before the map write and removes it only after replacing stage-state.json. Preparation and snapshot save both refuse a pending marker. A failed save can leave the marker even if the previous map survived. Keep the affected copy for inspection. Recover from a verified snapshot into a new directory.

For reproduction, use a disposable restore and instrument only the generated editor copy to pause immediately after save_current_level succeeds, before publishing the sidecar. Raise Camera by 35 cm, request save and wait for that point. End only the child started by the test. The supervisor detected the exit, removed session.json and released its lock. The old JSON still described the initial camera. Snapshot save refused the mismatched pair. No forced interruption was run on a paid worker.

A second fresh restore from the laptop backup matched the recorded actors, scene and asset list. The captured frame showed the selected angle and gold face. A normal Mac editor save cleared the marker. Only Content/StudioStage.umap changed digest on that save. Retain the original snapshot as the recovery reference. The marker covers the map and sidecar, without guaranteeing transactional saves across material imports, other packages or host power loss.
