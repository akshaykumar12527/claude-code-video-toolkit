# Character finishes under moving lights

The first dialogue rig used one colour per slot. The metal trim and rubber joints had the same surface response. To keep earlier takes reproducible, opt in with new FBX slot names. The editor connects linear base colour, metallic and roughness separately for these slots. The palette lives in [performer.py](../../../lib/unreal_studio/performer.py).

| Slots | Intended use |
|---|---|
| SatinBrass, WornCopper | Warm bezels and moving joints |
| CreamEnamel, SeaEnamel, AmberEnamel | Painted shells |
| RubberSeal, DarkGlass | Matte gaskets and opaque face panels |
| LensBlue, LensGold | Coloured irises |

AmberSegment, BlueSegment, PilotLight, PinLight, Twilight and RainSilver are emissive slots. Reserve the bright ones for small details. DarkGlass is opaque. Surface values are constant across each slot. Model edge wear separately. A metal part needs something bright to reflect.

## Compare one decision at a time

- Start from the approved action and the same source interval. Compare head, hand, partner and prop positions before importing. When the shot starts mid-action keep the correct source offset and leave a closing key.
- Use the existing camera and lights for a control. Check a close view of the eyes and a wide view of the support during the approach, hold and release. A still frame at contact can hide a clipped trajectory.
- Try a broader practical light on the same saved cast. A point light accepts an optional `source_radius` in centimetres from 0 to 1000. This sets the emitter size. Leave it out to restore the default zero after a wider source. Keep the emitter away from the geometry.
- Check catchlights, dark seals, thin trim and eyelid motion in the encoded movie. Compare the same frames without sound before watching the scene with its original mix.

For example, the following light can be added to a primitive stage.

```json
{"Key":{"type":"light","position":[-98,-53,137],"intensity":1.25,"color":[1,0.53,0.26],"source_radius":22}}
```

Use `dialogue` or a direct `cast` for custom slots. The older `perform` trial checks its original palette. Add the radius through a full scene apply. The controller's single field edit requires that the field already exist.

A failed material connection may leave an incomplete asset registered. Stop the worker after a failed import and verify deletion before using a new one. The example imports a single cast per blank worker. Material assets are cached by label. Use a fresh project for changed definitions and keep the original export with its receipts. The offline tests use a mock editor to check material connections, slot names and light resets. Only a live render can establish the appearance.

## First Linux pass

A 15 second private rig with hinged shutters and coloured irises imported on a clean Linux HD worker. The receipt matched all 70 joints and 22 material slots. All four shots came back through Movie Render Queue. We kept the original animation clock and changed the cast, camera and lighting. This is a look comparison. It cannot isolate the effect of one shader control.

Three problems were easy to miss in a middle frame.

- At full closure the iris still showed through the upper shutter. An ellipsoid on the eye can fit at its centre and break through at its outer edge. Build the iris as concentric spherical bands. Include the small catchlight meshes in the maximum radius. Check the lid's inner faces, since a flat triangle cuts inside the radius at its corners. Review complete blinks from the final camera.
- The luminous mouth lost the gaps between neighbouring segments. Keep hot emission for small lamps. Try the dimmer segment slots and inspect a held expression as well as speech.
- Joint offsets appeared to agree throughout a landing. The closest sole vertex was actually a centimetre above the support. Transform the mesh points by the current pose and inverse bind matrix. Compare the sole to the supporting face along its normal and check its footprint in the tangent plane. Repeat on every held frame. This rigid check does not cover deforming contacts.

## When the camera cannot separate two parts

In a second Linux trial, changing the camera left a moving appendage apparently touching a neighbouring shell. The intended landing still passed the support check. In Blender 5.3.0 the two surfaces intersected on 81 of the 312 sampled frames. Shortening the appendage removed the hits over that same interval. A successful contact test for one pair says little about another pair.

Use [check_overlap.py](../../../examples/unreal-studio/check_overlap.py) on a trusted local source file before renting a worker. For example, replace Shell and Fin with two vertex group names on a single mesh. Supply inclusive Blender frame numbers. For a scene starting on frame 1, sample indices 138 through 449 correspond to frames 139 through 450.

```sh
blender -b --factory-startup --disable-autoexec rig.blend --python-exit-code 1 \
  -P examples/unreal-studio/check_overlap.py -- Shell Fin 139 450
```

Choose disjoint groups with unit weights covering whole faces. Use a visible object in the active view layer with fixed topology and only armature modifiers. Keep each armature modifier enabled in the viewport. Check that the animation runs without scripted drivers and matches the export. The example builds two bounding volume hierarchies from evaluated vertices in the same mesh space at each frame. It prints a JSON line with the sampled count and hit frames. Treat any nonzero exit as a failed check.

This is a surface intersection test. Complete containment, grazing contact, coplanar faces, motion between frames and changes during import can escape it. Review the rendered silhouettes and test intended contacts separately. The [small fixture](../../../tests/python/test_unreal_overlap.py) checks for an intersection on the middle frame of three.
