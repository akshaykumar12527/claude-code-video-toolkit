# Reopen a saved performance on a fresh machine

The portable unit is a saved level, its scene sidecar, the imported packages and the actual Level Sequence assets. Keep a second copy of the snapshot store and the original source files. A rendered movie alone cannot restore the performance controls.

## Before retiring the authoring machine

1. Save the sequences and the matching level. Stop the editor and wait for its lock to release. Check the original Arc names against the saved level. A new stage can change what older sequences show.
2. Run `uv run tools/unreal_snapshot.py --store "$STORE" save --project "$PROJECT" --expect-sequence "$ARC"`. Record the returned snapshot ID separately. Restore to a new directory and save that copy to verify the same ID. Neither file operation launches Unreal.
3. For the studio mesh distance field setting the snapshot uses format 2, which records an enabled flag. Restore writes a fresh renderer section before startup. The machine's INI files stay private. Ordinary snapshots retain format 1. This covers one startup option. Projects that depend on other settings or custom plugins need their own checks.
4. Use the [managed worker commands](../../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) with the verified take ID. A local store needs explicit upload permission. The archive is limited to 512 files, 128 MiB of unique objects and a 24 MiB compressed worker bundle. Use an existing private volume replica for larger takes. Only run trusted assets. Hashes verify identity, not authorship.
5. Check the level and camera in `inspect`. Use `readback` on each saved Arc. It opens Sequencer, waits for a later tick to read channels and closes it. Check the returned sequence path, rig count, mesh distance field variable and every expected frame and value. Missing curves must fail your comparison. A rig count alone is insufficient.
6. Render the same HD interval with `render "$ARC" --bounds FIRST STOP`. The stop frame is exclusive. Compare the unedited control and the layered take together on each machine. A renderer change can alter both. Verify the source and output hashes and the frame timestamps. Stop the worker, check the Pod list and reconcile even after a failed comparison.

## Scope

The upload uses a temporary worker directory. It does not publish the take to the volume. A licensed engine cache on that volume is still required. Preserve the toolkit revision and the private store outside the engine installation. Keep the source FBX, editorial decisions, sound and final media separately. Managed publication from a new distance field worker is still gated. The existing publication workflow has separate limits on object size and inventory.

## Replacement worker result

A private UE 5.9.0 Mac project contained 73 saved files and 14 sequences. An offline restore and save reproduced the original snapshot ID. A new Linux 4090 worker running build 61469031 restored it from a 13 MiB upload. The original source FBX was absent. The worker loaded the existing assets without importing or authoring a sequence. Hashes of all 73 files still matched after the renders. The mesh distance field variable was 1.

We rendered three 100 frame HD intervals at 30 fps. The control had zero rigs. The layered edit recovered seven head keys. The revised camera take recovered its own seven head keys and seven manual focus keys. All expected times and values matched. Readback does not inspect tangents. The revised camera take uses linear keys and is distinct from an older movie rendered with automatic tangents.

Compare decoded RGB movies at 480 by 270. The Mac and Linux renders of the same layered edit differed by 1.81 levels out of 255 on average. For each machine, take the mean absolute difference between the edited frame and the corresponding control frame. The two 100 frame series had Pearson correlation 0.99998 and peaked on the same frame. The two effects averaged 6.75 levels each. This checks the timing of the change in this shot. It does not imply identical pixels or qualify every project for migration.

The first worker became unreachable during startup. We confirmed termination before another attempt. The cause was unresolved. We added phase reporting and bounded retries of status polling. Never resume an interrupted append by sending the bundle again. The successful run used a 2400 second ceiling. Readiness took 727 seconds, including transfer, engine restore and editor startup. Reserving only the expected render time would have failed.
