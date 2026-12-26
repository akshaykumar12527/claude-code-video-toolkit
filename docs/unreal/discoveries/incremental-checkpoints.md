# Recover successive sequences before shutdown

The [cloud retake trial](cloud-retake.md) returned one edit after stopping Unreal. A subsequent Linux trial returned two edits before shutdown using the same restored editor session. After worker deletion, both sets of files reproduced their snapshot IDs in offline restores. A [fresh editor](#replay-on-a-fresh-worker) subsequently rendered both sequences from the final snapshot.

## Rehearse locally

Run from the checkout with the toolkit dependencies installed.

```sh
uv run python -m unittest discover -s tests/python -p test_unreal_checkpoints.py -v
```

The test substitutes the authoring reply, editor inventory and network transport. It exercises the controller locks, stage scan, worker snapshot, chunk assembly, client validation and fresh restores. It interrupts the second package after 480,000 bytes and also interrupts installation between the package and index. In both cases the previous snapshot restores. A retry uses the recorded worker digest. The test restores and resaves every version to compare digests.

A separate private rehearsal replayed two previously saved packages from a reduced 72-file fixture. Each return transferred a new package and its index. The resulting 73-file and 74-file snapshots matched the two recorded IDs after fresh restores and saves. The rehearsal measures file recovery only. It cannot show whether a running editor has flushed every change or whether the keys play correctly.

## Procedure for an approved worker trial

Use one writer and a separate writable copy of the complete parent store. Follow the [managed restore and first edit](cloud-retake.md). Before stopping, use the saved Arc name and the original snapshot ID. Return each edit promptly, before idle expiry or creative review.

```sh
uv run tools/unreal_cloud.py checkpoint-sequence "$ARC" --parent "$TAKE" --store "$STORE"
```

Record the returned snapshot ID as FIRST. Restore it to a new directory and check its contents. Check the original and revised keys with readback. The next edit starts from the saved level, so specify every desired camera and performance override again. Use the actual clip offset and orbit.

```sh
uv run tools/unreal_cloud.py retake '{"push_percent":5}' --parent "${FIRST:?first checkpoint}" \
  --clip-start 0 --degrees 4 --allow-upload
# Use the new sequence name from the reply.
uv run tools/unreal_cloud.py checkpoint-sequence "${SECOND_ARC:?new Arc}" --parent "$FIRST" --store "$STORE"
```

The worker inspects the asset, holds the command locks and snapshots saved files to temporary disk. It scans the entire stage. Only the return transfer is incremental. The laptop requires an unchanged parent and exactly one named package addition, verifies the objects and installs the index last. Keep both IDs and back up the store separately. For the last pending edit, the stopped return command also accepts the latest installed parent. Stop the worker promptly and reconcile billing.

## Two live checkpoints

On 16 December 2026 a single Secure RTX 4090 worker restored a 74-file project with 15 sequences in Unreal 5.9.0 build 61469031. The trial used [toolkit revision 305bd63](https://github.com/digitalsamba/agent-video-toolkit/commit/305bd636c09ac91aa3b92c3444982e44ce16a995). The worker became ready in 696 seconds. The baseline sequence was the revised performance from the previous [cloud retake trial](cloud-retake.md). The earlier sequence from that trial remained in the project.

We changed only head rotation over an existing action and retained seven manual focus keys, a four degree orbit and a seven percent push. Both edits used `--clip-start 423 --degrees 4` and all three renders used `--bounds 6 106`, ending before frame 106. The source assets and exact acting curves remain private.

| Check | First edit | Refinement |
| --- | ---: | ---: |
| Head keys read back | 15 | 20 |
| Files in the returned snapshot | 75 | 76 |
| New sequence bytes | 158,930 | 159,090 |
| Index bytes | 7,685 | 7,786 |

Each edit returned to the laptop before its render. A fresh local restore and save reproduced each digest. After the second edit, the inventory contained exactly the two additions. We read the first edit again and its keys still matched. Both edits and the baseline sequence rendered 100 HD frames apiece at 30 fps. After termination we restored four snapshots covering the earlier sequence, the baseline and both new edits from a single private archive and reproduced all four snapshot IDs.

At 480 by 270, mean absolute RGB differences from the baseline sequence on a 0 to 255 scale were 10.53 and 12.62. The two edits differed by 5.57. The baseline render differed by 0.72 from the same sequence rendered on the previous trial’s replacement worker. This comparison checks visible change. It cannot establish acting quality or exact frame equality.

For editorial checks, validate presentation timestamps independently. In a separate comparison of the grade and encoded movie, FFmpeg counted the last frame twice when the input time bases differed. After checking cadence and frame counts, set both time bases to 1/30 and both timestamps to the frame index before computing SSIM. Use the shorter input as the comparison limit and require one score per expected frame. For two inputs at 30 fps use this FFmpeg filter graph.

```text
[0:v]settb=1/30,setpts=N[src];[1:v]settb=1/30,setpts=N[film];[src][film]ssim=stats_file=scores.log:shortest=1
```

The live checkpoint trial used uninterrupted transfers. Failure injection remains offline. Readback covers key times and values, with no tangent comparison.

## Replay on a fresh worker

On 16 December 2026 we reopened both saved edits from the 76-file snapshot using [toolkit revision c0ba0f9](https://github.com/digitalsamba/agent-video-toolkit/commit/c0ba0f9f2ecfd8fb23eacba7cd10a944de7f7a42). Both new Secure RTX 4090 leases used the same Linux Unreal build as the original session. The original worker had already been deleted.

1. Check the recovery ZIP digest. Extract it privately. Use the `replicate` command in `tools/unreal_snapshot.py` to copy only the final snapshot and its referenced objects into an existing empty private directory. Restore and resave locally to check the ID before renting a worker.
2. Follow the [managed restore procedure](../../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) with the final snapshot and local store. Compare the saved scene and asset inventory. Use the two sequence names from the original return receipts. Do not recast or create sequences.
3. For each sequence run `readback` and `render` with the original render bounds. Compare `head_y` and `focus_cm` key times and values, the sequence path and the `features` record covering bindings, rig count, indexed Niagara systems and rendering settings. Verify the downloaded movie digest and presentation timestamps. After rendering we used private tooling to run `sha256sum` on each indexed path relative to the worker project root and compared the resulting path and digest pairs with the final index. Terminate the worker promptly.

The first replacement returned the scene and first key readback. A provider request failed during the first render command. No movie reached the laptop. The failure point within that command is unknown. We confirmed termination before another attempt. The second trial used a different region and a private wrapper that allowed bounded retries of read-only result polling and file reads. The standard CLI has no such retry guarantee. We cannot attribute success to either change.

The second replacement found all 17 sequences. The 15 and 20 head keys, seven focus keys per edit and feature records matched. Both 1920 × 1080 renders had 100 frames with presentation timestamps from 0 to 99/30 seconds in steps of 1/30. All 76 files matched their SHA256 digests after rendering. Both replacement workers were terminated.

### Picture comparison

Decode each original and replay with FFmpeg using `-vf scale=480:270 -pix_fmt rgb24 -f rawvideo` and the default scaler flags. For each frame average absolute differences over all pixels and channels on a 0 to 255 scale. For the timing check compare original frames 2 through 97 inclusive with replay offsets from −2 to +2 frames, using the same 96 original frames at each offset. The lowest mean absolute difference over those frames determines the best offset.

| Sequence | Mean difference across 100 frames | Largest frame mean | Best offset |
| --- | ---: | ---: | ---: |
| First edit | 0.744 | 0.856 | 0 frames |
| Refinement | 0.754 | 0.887 | 0 frames |

The two edits differed from each other by 5.570 levels on the original worker and 5.553 on replay. We measured the difference between the two edits at each frame, separately on each worker’s renders. The resulting curves had Pearson correlation 0.99998 and both peaked at zero-based frame 59. Before replay, the comparison rejected swapped originals and a one-frame shift. The trial required zero best offset for both clips, a replay error below half the smaller between-edit difference, correlation above 0.97 and peak separation of at most two frames. These are checks for this shot. Pixel values still vary across renders.

## Failures and limits

* After a lost authoring reply inspect the assets and keys. Never repeat an uncertain edit. A second attempt stays blocked until the checkpoint installs.
* After a lost checkpoint reply repeat the same checkpoint command while the worker remains available. It can rescan saved files if no digest arrived. The recorded digest pins a transfer retry. An earlier implementation also pinned a verified index with an invalid delta forever. The client now records that rejected ID, keeps authoring blocked and permits a fresh scan after the stage is corrected. Interrupted downloads restart from the beginning. An incomplete local package or index cannot advance the receipt.
* An early test passed the latest parent ID as the worker's original restore ID. Those identities diverge on the second edit. Keep the lease unchanged and record the parent separately.
* Downloads do not reset the idle timer. Allow time for the scan and transfer when choosing the idle timeout within an approved lease. A live checkpoint has no post-exit grace period.
* A busy mailbox, pending level save, changed parent or extra package blocks recovery. Preserve evidence and investigate. The locks coordinate toolkit commands only. Do not edit the project concurrently. A lease ending before recovery can lose an unreturned revision.
