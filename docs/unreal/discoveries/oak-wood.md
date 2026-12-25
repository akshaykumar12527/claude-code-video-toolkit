# An oak wood at dawn

21 December 2026. Unreal Engine 5.9.0 build 61469031 on Linux Vulkan, one Runpod Secure RTX 4090.

The aim was to see how far one short rental goes with scanned plants, wind and mist, with every pixel rendered in
Unreal. The result is one ten second move at 3840 by 2160, 300 frames at 30 fps, low through ferns, over a fallen
trunk and up to a ring of stones. The oak's licence covers rendered pictures. The oak
itself stays out of the repo.

## What it took

| Step | Measured |
|------|----------|
| Rental, start to deletion | 1,798 s, estimated USD 0.46. The bill had not been reconciled when this was written |
| Worker ready | 686 s: engine restore 410 s, editor start 228 s with the foliage plugins on |
| Oak pack (533 MB) to private storage | 46 s. The stored copy was deleted once the worker had it |
| First load of the oaks | 135 s |
| Scene build | 46 s the first time, 10 to 15 s after a change |
| One 960 pixel test frame | 26 s for the first, about 2.5 s after that |
| All 300 frames at 1280 pixels, 3 samples | 21 s in the render queue |
| All 300 frames at 4K, 8 samples | 176 s to render, 217 s with the encode |
| Graphics memory | 6.2 GB while testing, 9.5 GB after the 4K pass |

Over a third of the rental was startup. The 4K render took about a tenth of it. The scene was laid out and
previewed in local Blender first, so paid time went on materials and light.

## What to repeat

1. **Plan the camera offline.** Place everything in metres, preview it through the same camera in Blender and
   measure the clearance from every mesh. This run kept 0.40 m. The oaks were stand-ins in that check, so inspect
   the real trunks in the first test frames.
2. **Turn on the plugins the trees need.** The Megaplants oak needs PCG, ProceduralVegetationEditor and
   DynamicWind. Its bark and leaf materials point at a master material inside the second one.
3. **Use instanced skinned meshes for wind.** Dynamic Wind needs an `InstancedSkinnedMeshComponent` with a
   `DynamicWindData` asset as its transform provider.
4. **Set the wind in the world that renders.** Movie Render Queue plays a copy of the level with its own wind
   subsystem. This run set the wind again when the copy appeared.
5. **Test wind with a locked camera.** A moving camera changes every pixel. Sixty frames from a fixed camera
   showed the change over time in the branches, ferns and shafts. That is evidence of motion, and does not say
   whether the motion looks natural.
6. **Render the whole move as one sequence.** Separate ranges restart the wind and the fog history.
7. **Measure the trees before planting them.** The variant letters say nothing about size. Variant A was the
   tallest at about 17.8 m and D the shortest at about 8.5 m.
8. **Close the view between trunks.** Smaller oaks, scaled down and sunk to the crown, read as thicket and hid the
   edge of the ground.

`lib/unreal_studio/foliage.py` holds the reusable parts: axis conversion, a clean asset archive, instanced
placement and the wind call. Its tests are in `tests/python/test_unreal_foliage.py`. Placement and the wind call
also ran once in the real editor. The call on the render copy was made by the shot's own script, so test the
helper there before relying on it.

## What went wrong

- **Mac archives carry extra files.** macOS tar added a `._` file beside each asset. Unreal tried to import them and
  the batch failed. `foliage.pack` leaves them out.
- **Moss everywhere looks like paint.** The first stones were flat green slabs. Moss limited to tops, shoulders and
  hollows, with the rock texture showing through, fixed it. One scan also had a notched top that read as a cut
  board. A different scan was the only cure.
- **A failed material still renders.** The bark came out plain grey because the default material was used. The log
  said the sampler should be Virtual Color. These textures stream, so the sampler type has to match. Search the
  log for `Failed to compile Material` after every build.
- **Cached materials hide edits.** A material saved under the same name was reused. Give each revision a new name.
- **Two mist layers made the frame milky.** Cutting the low layer to 30 percent brought the distance back.
- **The provider limited requests.** One status call failed with HTTP 429 after several parallel downloads. Retry
  429 and 5xx, and keep transfers to three at once.
- **Some calls differ in Python.** `SubsystemBlueprintLibrary` was missing. `ObjectIterator` finds the wind subsystem.

## Limits

- The sun shafts pulse as branches cross the sun. The largest change in mean brightness between two frames was 3.7
  out of 255. No frame jumped in position.
- The nearest trunks have grainy, shallow bark, and the darkest fern shadows lose detail.
- There is no sound, no animal and no person. One camera path was tested.
- The native map was not saved before the rental ended. The scripts and layout can rebuild it, with the assets
  uploaded again.
- The owner has not reviewed it at playback speed.
