# A camera loop on Apple silicon

15 December 2026. **Observed locally** on macOS 27.0.1 arm64, MacBook Air M4, installed Unreal 5.9.0 build 61469031, Metal SM6, bundled Python 3.13.17, Blender 5.3.0. Base toolkit 71f042b plus this change. No cloud GPU, hardware RT claim or bill. Run the [speaker walkthrough](../../../examples/unreal-studio/README.md) to reproduce. Stills there come from the second material pass.

## Can one process make useful alternatives?

Yes for this scene. The live test loaded primitive actors and compared the rendered colour response after a light change on the same editor PID. Two manual sessions produced different images at six angles and three light settings. The six tile sheet lets a director judge when the dial clears the silhouette. View 1 almost hides it. View 4 shows both the top rim and the dial. Gold gives stronger separation around the dial than the red rim in blueHour. We kept view 4 and the gold levels.

| Local observation | Seconds | Interval |
|---|---:|---|
| First supervised launch after a shader smoke test | 63.11 | spawn to ready including new map |
| Subsequent launches | 30.47, 16.53, 16.47 | same project, cache warming |
| Fresh project after warming engine caches | 16.80 | spawn to ready |
| Named material FBX import | 0.753 | request through asset paths and bounds |
| First draft product capture in that project | 1.053 | request through decoded and hashed image |
| Six 960 by 540 views | 2.645 | inspect, six PNGs and restore, before sheet |
| Median and nearest rank p95 for those views | 0.429, 0.446 | six samples, local disk |
| Three 640 by 360 light changes | 1.279 | same loop |
| Author 150 transform keys per channel and one camera cut | 0.116 | request through asset save |
| Movie Render Queue, 150 frames at 960 by 540 | 9.743 | request through PNGs, before encoding |
| Previous finish, same queue and resolution | 10.500 | separate restart |
| Previous finish, per-frame draft screenshots | 85.238 | 150 images and restore, before encode |

Each movie is five seconds at 30 fps. Both H.264 outputs passed silent QC. Inspected frames 0, 75 and 149 from the encoded files. The dial moves from the right edge towards centre. Lighting, framing and material pass differ across trials. No controlled renderer speed ratio follows. The warm queue was fast enough to prefer for this movement. The check for stills rejects flat frames but cannot judge composition.

**Persistence observed.** Saved StudioStage.umap, stopped, then inspected eight actors on another PID. After adding the JSON sidecar, saved view4, restarted again and compared the reported scene with its checkpoint before applying edits. It matched. A fresh capture showed the same dial and plinth. The saved sequence rendered after restart. A second project repeated the import, comparison and movie with named slots. These checks cover local storage only. The session can rebuild its managed actors from a checkpoint. Sidecar and map writes are separate, so check both after a crash.

## Findings promoted into the adapter

* **Superseded cache advice.** Disabling Zen and forcing InstalledNoZenLocalFallback produced a fatal error about no writable nodes. Restoring the default cache allowed shader compilation. The first run used seven shader workers. Budget cold time separately. Never infer cold startup from the table.
* **Verified on this build.** Project Content/Python/init_unreal.py ran in the full editor. Poll after startup on the Slate tick, guard re-entry during map loading and wait for both the screenshot task and its file. The editor needs a level viewport even offscreen. With a null rendering interface there is no image evidence. See [Python startup](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python) and [AutomationLibrary](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/AutomationLibrary).
* **Observed API mismatch.** Calling set_current_focal_length raised AttributeError after spawning actors. Writing current_focal_length through set_editor_property worked. Inspect actual labels after a failed apply and reload a complete known scene. A command error does not roll back earlier engine calls.
* **Observed exposure and framing.** A 50 mm lens at 2.6 m clipped the cap and lights in the thousands washed out the body. Try 29 mm and tens of intensity units in this stage. Auto exposure and changing viewport history can vary the result.
* **Verified dimensions, incomplete material equivalence.** Blender exported a 0.68 m mesh. Unreal reported half extents of 31.2, 32.6 and 34.0 cm. The dial faces towards positive Y here. Imported finishes initially looked white. On reimport only the mesh was returned. Rebuilding by numeric slot made a gold body because the last joined grille came first. Naming slots InkBody, BrassBand and Grille and matching prefixes restored the reference layout. Smooth by angle reduced visible facets. Compare the neutral Blender reference with the coloured lights in the [actual queue frames](../../../examples/unreal-studio/arc.jpg). No claim of identical BRDF, exposure or camera calibration.
* **Observed lifecycle.** A startup QUIT command left the process alive. The supervisor requests termination, waits and can kill its own child. Epic's bundled MCP also announced port 8000 on early runs. Setting bAutoStartServer=False in the per-project defaults removed that startup message on two subsequent projects. This log observation is not a network audit. Use host isolation regardless.
* **Recommended next check.** Hash a stopped snapshot, restore into another private machine, compare map and bindings and repeat this shot. Keep the report, hardware, driver, shader counts, cold and warm timings and receipt together with the project. Publish only sanitised measurements and freely shareable frames.

## Replay after a process restart

**Observed twice on the named-slot project.** The next editor started in 22.43 s. Before any edits, all eight actors, the goldFour checkpoint state and saved Arc asset were present. The same 150-frame queue job took 10.274 s and the encoded file passed silent QC again. Comparing both ordered frame sets gave zero identical PNG hashes out of 150. Mean absolute differences in each RGB channel stayed below 0.04 on a 0 to 255 scale at frames 0, 75 and 149. FFmpeg reported overall SSIM 0.996153 on the two encoded clips.

```sh
ffmpeg -i first/studio.mp4 -i replay/studio.mp4 -lavfi ssim -f null -
```

**Superseded check.** A changed digest proves a byte difference only. Keep SHA-256 for file transfer. The live test now requires a directional change in mean green minus red after changing the key colour. For render regression use decoded frames and a tolerance calibrated on repeated controls. Neither the cause of the variation nor a universal tolerance has been established.

## One command host acceptance

**Observed locally on 15 December 2026**, base 1c2ff61 plus the [smoke command](../../../examples/unreal-studio/README.md#one-command-editor-check). MacBook Air M4, Metal, UE 5.9.0 build 61469031, Pillow 11.3.0. With a fresh disposable project and a 240 second limit, startup took 86.55 s, first capture 6.48 s, second capture 0.70 s and the full process including shutdown 103.88 s. Both 640 by 360 images showed the same primitive model and framing. The left highlight and base changed from orange to green. Mean green minus red increased by 103.64 code values on one editor PID with ten actors. The supervisor exited successfully. This was a single run on a machine with existing caches. Keep both captures and include startup time in the provider deadline. The remote container [passed later the same day](linux-stage.md).

## Review follow-up, 15 December 2026

The laptop entry point is now tools/unreal_controller.py. Use `import unreal_controller` in toolkit helpers. The name `unreal` belongs to Epic inside the editor. Rebuild worker ZIPs after updating. A prior ZIP still has its original entry point. The fixed 150-frame, 30 fps example profile lives in lib/unreal_studio/stage.py.

To reproduce the selection failure offline, make the apply request raise while selecting a completed take. The previous implementation had already written the final checkpoint and blocked retries. Selection now validates and stages the JSON locally, applies the scene and publishes the checkpoint only after success. An existing label fails before any editor operation. Use a private local filesystem with hard links for the working project. If an editor response is lost, inspect its current scene before retrying.

The renamed controller passed the two-frame smoke test on macOS with build 61469031. Startup took 27.04 s. Captures took 1.68 and 0.38 s on one PID. The green minus red mean increased by 103.64. Visual comparison confirmed the lighting change and the supervisor reported shutdown.
