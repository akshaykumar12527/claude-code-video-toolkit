# HD dialogue intervals on a managed stage

A local Mac test on Unreal 5.9.0 build 61469031 used a 30 second action with 46 joints and 14 material slots. The 4.9 MiB export exceeded the two MiB limit for the original ten second performer comparison. That comparison also expects a specific skeleton. Keep it as a control. Use the separate dialogue command for short HD selections from a longer action.

## Before renting

Use trusted exports and approved scene files. Test the import and choose framing first. The example recognises Brass and Midnight as base colours. NightSky, DeepWater, Haze, MoonTrail, Window, RunningLight and HarbourGlass emit light. The first local pass produced clearly visible distant windows and moving reflections. Nearby key and lamp lights also obscured detail on the polished faces. Check close shots as well as the wide view.

Read the [lease procedure](../../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop). Quote again before starting. A price can be returned with no eligible stock. Obtain an explicit budget and separate permission for the FBX and stage data. Use a new blank worker. Keep the approved SHA256 values on the laptop. The first request transfers one binary Beacon.fbx of at most 8 MiB and the validated stage settings. Set the environment variables below to the approved paths and hashes.

```sh
uv run tools/unreal_cloud.py dialogue "$STAGE" --stage-sha256 "$STAGE_SHA" \
  --cast "$DIR/Beacon.fbx" --sha256 "$FBX_SHA" --allow-upload \
  --clip-start 150 --bounds 5 65 --degrees 0
```

For another angle on the same worker omit the cast argument and its path. Supply the next stage and its digest, retain the FBX digest and request the desired interval. Each call checks the FBX on the worker. Use a stage with a Camera and primitive scenery. Leave imported product assets out. The command modifies the live stage and saves it. It does not publish a snapshot.

The editor needs a complete 150 frame window starting at the zero-based clip offset. Bounds are relative to that window and exclude the stop frame. The example delivers source frames 155 through 214. Check the returned movie, interval, camera and cast receipt before accepting a shot. The transfer limit is 16 MiB per movie. Use shorter intervals if needed. Stop, verify deletion and reconcile even after errors.

Offline tests cover size limits, changed digests, rejected intervals and reuse with simulated transport. A successful local render alone says nothing about Vulkan parity, transfer time or live capacity.

## First live pass

The same licensed build ran on a disposable Secure Cloud RTX 4090 with 160 GB of temporary disk and a private global volume. The worker became ready in 344 seconds. The first request took about 207 seconds including a 5,117,004 byte upload, import, save, sequence, render and retrieval. The editor reported 7.5 seconds for the render request alone. The transfer used 180 provider calls for the binary chunks. Allow for that before choosing a timeout. We used 900 seconds idle and 2,400 seconds total. The 40 minute quote was about $0.61 at $0.89 per GPU hour including a separate temporary disk allowance in the estimate. Check current prices, receipts and persistent storage separately.

Both hosts read the same FBX and stage digests. The imported joint and slot sets matched. Compare only the frames that enter the edit. The Mac proof included handles. The worker delivered the 63 selected frames directly. At 384 by 216 the mean absolute RGB difference was 1.49 levels out of 255. We averaged RGB to grey, excluded 25 columns at left and 39 at right and compared successive frame differences over nine offsets. The strongest normalised correlation was 0.993 at zero shift. This is one shot on one pair of hosts. Recheck other materials, exposure choices and machines separately.

## Recover after import

A local verification once looked for a previous host's rig after a successful import. The first shot receipt survived, so we compared its joints, material slots and duration with the actual source export and continued without another upload. A failure during sequencing or download could previously lose the entire cast result.

The controller now writes a private `scratch/unreal-leases/<lease>.cast.json` before transfer, immediately after import and after the first level save. Keep it with the original ledger and stage digests. The CLI holds the lease lock during these changes.

- A missing, pending or imported receipt leaves the first save unconfirmed. Stop and verify deletion. An earlier client may have created a worker without this receipt. Finish that lease with the same client or stop it before upgrading.
- A saved receipt contains the original cast result. Compare it with the expected rig. Check the worker and confirm any failed operation has finished before requesting another angle without the cast option. The controller checks lease, Pod and source identity, then compares the remote file digest again. A receipt cannot prove the editor still has the actor or that a timed out job has ended.
- Keep the receipt private. Never create it by hand to resume an interrupted import. A failed subsequent level save still requires the existing incomplete-save recovery procedure.

For the listening shot the new set changed the background, palette and shading. Comparing raw pixels to the previous film would penalise those changes. Instead, confirm the authored head, eye, gaze and mouth positions at every source frame and compare movement in the rendered face crop. In this fixed-camera test we searched five frames either side of the intended timing. The initial glance, eye lift and release all matched best at zero shift. This checks timing only. Watch the entire cut with sound before judging the performance.

## Fit a shot near the end of a long action

A 96 second animation imported as a single action on Linux. We compared the imported joint names, material slots and duration with the source. A second angle reused the saved receipt and the same FBX. This exercises the normal path through the receipt changes. Interruptions were tested offline.

A fixed six frames of lead can push a long shot outside its sequence. It can also leave too few source frames for a full sequence at the end of the action. For an independent camera setup use the offline helper from the repository root.

```sh
PYTHONPATH=lib/unreal_studio python3 - <<'PY'
from stage import dialogue_window

offset, bounds = dialogue_window(2746, 2880, 2880, lead=6)
assert (offset, bounds) == (2730, (16, 150))
PY
```

Use `--clip-start 2730 --bounds 16 150`. The last rendered source frame is 2879. Count only the action, excluding titles and the repeated closing key. Lead is a preferred position within the window. The helper moves the window earlier at the end and later when little room remains before a long shot. It preserves the exact requested interval. Check the camera at the returned local frames because the orbit runs across all 150 frames. For a returning shot that must keep a shared orbit use `plan_ranges` with the original offsets.

Check the extremes of motion as well as the contact pose. Our first close angle cut through the performer's head during the rise. The contact itself looked fine. For a held landing, compare the support surface and the sole in the same space, including the offset of the moving hand from its joint. A glowing ornament near the support gave the wrong reference height. Review the rendered silhouettes after the source checks.
