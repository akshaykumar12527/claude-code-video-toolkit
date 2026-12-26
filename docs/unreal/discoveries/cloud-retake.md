# Bring a cloud performance edit home

> **Update.** To bring home several edits without stopping the editor use [incremental checkpoints](incremental-checkpoints.md).

Use a trusted private [saved performance](portable-replay.md) with one imported action, a compatible Head bone and matching Camera. Keep the original snapshot ID. Make a separate writable copy of the complete store for the experiment. The same parent must already be present on the laptop, including every large unchanged mesh. The return command reuses those objects.

Start a [managed restore](../../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) with the parent ID, a verified engine volume and an approved budget. Check the original sequence with `readback` and render the control first. The example uses shot frames at 30 fps. Set the clip offset and orbit to match your shot. For camera continuity include any existing sequence focus keys and push in the new request. An earlier Arc can contain keys that are absent from the saved level.

```sh
uv run tools/unreal_cloud.py retake '{"head_y":[[0,0],[22,0],[38,12],[52,10],[79,0],[149,0]]}' \
  --clip-start 0 --degrees 4 --allow-upload
# Use the new Arc name returned above, without the package prefix or suffix.
uv run tools/unreal_cloud.py readback "${ARC:?new sequence}"
uv run tools/unreal_cloud.py render "$ARC" --bounds 6 106
```

This creates a new sequence using the saved actor and action. The only allowed overrides are head rotation, manual focus and push. It does not duplicate arbitrary tracks from another sequence. Check key times, values and output before returning. The `return-sequence` command below stops the editor and returns one new sequence. Use [incremental checkpoints](incremental-checkpoints.md) to return successive revisions from the same running editor. If a command loses its response, inspect the assets before doing anything else. Never submit the edit twice.

```sh
uv run tools/unreal_cloud.py return-sequence "$ARC" --parent "$TAKE" --store "$STORE"
```

The command stops the editor. The worker snapshots the stopped project on temporary disk. The client checks that the original file hashes and manifest settings are unchanged and only the named sequence was added. It retrieves the index and the new package, verifies all objects and installs the index last. Individual downloads are limited to 16 MiB. The existing managed publication guard stays in place. The return path writes nothing to the shared volume.

Save the returned snapshot ID separately. Restore it to a new private directory and compare the ID after saving again. Stop the worker promptly. Check the Pod list and reconcile charges. Preserve an independent backup before relying on the result. For a recovery trial use a fresh worker with the new ID and local store. Read the keys and render both sequences with the same bounds. Compare the acting change on each worker and the replay difference between workers. A second authoring command would invalidate the test.

## Two worker result

On UE 5.9.0 build 61469031, the first Linux worker restored 73 files and 14 sequences and saved one additional layered performance. It kept the camera move and seven focus keys and changed the head turn to nine keys. The stopped project returned a 158,738 byte sequence and a new index. All original file hashes and the mesh distance field flag matched. An offline restore and save reproduced the new snapshot ID. We also restored both versions from a private archive.

After confirmed termination, a different worker restored the new snapshot without authoring. Both original and revised sequences reopened. Key times and values matched. All 74 file hashes matched on the replacement after rendering. Readback does not compare tangents.

Each worker rendered the same 100 frame HD interval for both choices at 30 fps. Decode at 480 by 270 and average absolute RGB differences. The acting edit measured 7.51 and 7.52 levels out of 255 on the two machines. The revised performance differed by 0.77 between workers, with 0.72 for the unedited control. The change peaked on the same frame. The renders are close enough for this comparison but differ at pixel level.

Both leases had a 2400 second ceiling. Readiness took 995 and 1132 seconds. Only the return transfer was incremental. Startup still uploaded the complete snapshot to each worker. Keep the original store, source files and separate recovery archive. This exercise covers a single additional sequence on a known level.

## Failure modes

A static review caught a transfer bug before the first return. A chunked download produced a mutable byte array that the snapshot writer interpreted as a filesystem path. A test mocking the entire download with immutable bytes had hidden this. The regression test now exercises chunk assembly and installation together. The downloader returns immutable bytes.

The client records an attempt before dispatch. Invalid action offsets can consume it. Check the source clip length first. After an interrupted return, repeat the same return command only while the worker remains available. The worker keeps the snapshot for up to 240 seconds after saving, subject to the lease deadline. The client can retrieve an existing receipt without stopping the editor again. Always verify successful installation locally before relying on the new take.
