# Recovering a speaker take from saved packages

15 December 2026. **Local observation.** Toolkit 2c2c508 plus the snapshot change, MacBook Air M4, Metal, UE 5.9.0 build 61469031. Goal was to open a saved shot under a new path without reimporting, applying a scene or rebuilding the sequence. Follow the [restore instructions](../../../examples/unreal-studio/README.md#restore-the-speaker-in-a-fresh-project) with the same editor and checkout.

## What went wrong

The sandboxed launch exited with an empty editor log. A normal local launch worked. The cause of the first exit is unknown. The default stage had eight actors and a valid movie but the speaker was all blue. The approved MP4 came from a second project with [named material slots](metal-stage.md). Its saved MP4 matched the reference by SHA256. Use the accepted Arc name with --expect-sequence and check the returned sequence list. A passing video QC check cannot identify the take.

## What the store contains

A generated Config file contained a device service token. Keep raw configuration private. The snapshot takes a supervisor lock, filters the inventory to stage inputs and publishes the manifest by digest after verifying the objects. It regenerates the descriptor and editor bridge from the trusted checkout. Repeated saves still read the inputs. A failed save may leave unreferenced objects. A failed restore discards the staging directory. Offline tests cover lock contention, changed packages, corrupt objects, a missing sequence and an occupied destination.

The store requires a trusted local filesystem. It does not encrypt data or guarantee durability after power loss. Save and stop normally first. A map and its sidecar can disagree after a crash. Check the actual actors and rendered frames before accepting recovery.

## Accepted take

The named-slot stage stored 22 files. Repeating the save added zero asset bytes. Restoring to a fresh directory took 0.011 seconds on the same disk. Editor readiness took 51.30 seconds. The scene matched goldFour, with eight actors and 18 listed assets. First capture took 9.01 seconds. The saved Arc produced 150 frames in 34.14 seconds of queue request time excluding encoding. The silent five-second movie passed QC. Inspected frames 0, 75 and 149 for the brass ring, plinth shadow and moving dial. FFmpeg reported overall SSIM 0.996142 against the original MP4.

These timings describe one local run with a shared machine cache. No cloud transfer or cold host was involved. Editor map checks warned about missing Nanite usage on GrilleMetal, Ink and Brass. Recheck and save material usage before testing a packaged build. An analytics session start appeared in the log despite the startup flag. This observation does not establish whether requests left the host. Verify egress separately before handling confidential work. See [Epic's asset migration guidance](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine) for dependency handling in general projects.

## Replicating across data centres

**Verified for a synthetic fixture on 15 December 2026.** Toolkit ce97cca plus the replica command. A Runpod Secure RTX 4090 in EU-CZ-1 wrote a test snapshot. After termination and an empty Pod list, a different 4090 in EUR-IS-2 mounted the same [global volume](https://docs.runpod.io/storage/globalvolume/overview) at /vault. Both used Python 3.12.16 on Linux amd64, image docker.io/library/python@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d. No engine or private scene was transferred. This proves storage recovery across hosts only.

Runpod v2 takes mounts.global as an array containing one volumeId and path object. A single object returned 422. Confirm the mount before writing. A provider exec argument has a 4096 character limit. A checked archive sent as 3500 character base64 arguments worked. Use the same toolkit revision at both ends.

To reproduce in an approved test, start with a new private subdirectory on a mounted global volume. On the first worker run from a clean checkout. This synthetic map must never be opened by Unreal.

```sh
PYTHONPATH=tools python3 - <<'PY'
from pathlib import Path
import unreal_controller as u
import unreal_snapshot as s
volume = Path("/vault")
assert volume.is_mount()
replica = volume / "proof-329"
replica.mkdir()
stage = Path("test-stage")
u.prepare(stage)
(stage / "Content/StudioStage.umap").write_bytes(b"synthetic transfer test only, not a level")
u.write(stage / "stage-state.json", u.read(u.EXAMPLE / "stage.json"))
store = Path("local")
key = s.save(stage, store)["snapshot"]
print(key)
for _ in range(2):
    print(s.replicate(store, key, replica))
PY
```

Record the ID outside the Pod. After termination, mount the volume on a fresh machine and restore to local disk. Check the two inputs separately.

```sh
python3 tools/unreal_snapshot.py --store /vault/proof-329 restore SNAPSHOT_ID --project restored
python3 - <<'PY'
from pathlib import Path
import json
assert Path("/vault").is_mount()
assert Path("restored/Content/StudioStage.umap").read_bytes() == b"synthetic transfer test only, not a level"
assert json.loads(Path("restored/stage-state.json").read_text()) == json.loads(Path("examples/unreal-studio/stage.json").read_text())
PY
```

The first copy wrote three objects totalling 1,796 bytes, including the manifest. The repeat wrote zero. The second host restored and verified both inputs in 0.232 s within the restore command, excluding Pod startup and independent comparison. Both Pods had 12 GB temporary disk, no ports, an eight minute provider deadline and termination on exit. Both deletes returned 204. Creation request through cleanup took 74 and 62 seconds. At $0.89 per GPU hour that interval would cost about $0.034 combined before storage requests. Initial billing reads were empty. The small test replica remains for subsequent mounts.

The actual speaker on the Mac separately replicated 23 objects totalling 1,346,322 bytes. The local repeat wrote zero. Restore checked all 22 files and the map matched the original byte for byte. Neither run tested a cloud editor or a large image.

**Operational limits.** Use a single writer. A global volume lacks hard links, locking and atomic rename. Save on local disk, then replicate. Replication rechecks existing data and can still incur reads. On interrupted writes the tool refuses a corrupt object. Use a fresh prefix and a trusted source to recover. Verify after remount because views can be stale. Use a separate backup. The first 100 GB per account is free, then $0.09/GB/month. Requests cost $0.005 per thousand Class A and $0.0005 per thousand Class B from the first request. Check current prices before each trial.
