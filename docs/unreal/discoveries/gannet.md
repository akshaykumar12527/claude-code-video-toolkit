# The Living Coast, gannet revision

U17, 19 December 2026. Based on 3c22cc5. Keep the [U16](living-coast.md) camera, sea, sound and action timing while refining the portrait and launch. The private source plates were already on disk. No new cloud worker or transfer of production assets to a render provider was needed. Only approved review stills went to Fable for the visual comparison. Incremental GPU rental was USD 0 against USD 10 approved. Local compute and existing subscriptions are excluded.

## Isolating the changes

Inspect the eye at the start of the portrait and at the turn. The original lid had regular concentric bands and a static gaze. Project the revised eye with the moving head. Use a slightly asymmetric opening, different spacing around the rim, small gaze shifts before head motion and a moving reflection of the coast. Check the membrane across the eye at more than one blink phase. The circular pupil and hand authored gaze remain visible approximations.

The first neck treatment changed the pigment but still left a sharp band where the normal changed across two surfaces. Apply a common lighting gradient over the join and lengthen the feather strokes down the nape. There is still an overlap between two volumes. Check the result at grazing angles. The folded wing now has three staggered rows of coverts. Reducing the model detail only during the shutter samples produced a visible change in the head. Keep the same head geometry.

## Testing foot contact

A first test against nearby rock vertices put one foot above the rock while the other intersected it. A side view can hide either error. Give the bird a small landing surface on the ledge. Find the cell under each web and toe vertex, select the same diagonal used to triangulate the surface and interpolate its height. Keep a small positive clearance for the web and toes. Release the correction as the feet curl away.

Filtering by average vertex height lost a foot as it curled. Select by mesh size and highest vertex instead and assert that all eight meshes remain present. For 77 frames beginning at the launch cut, compare each of the two webs and six toe meshes against that surface. The closest vertices stayed at a clearance of 0.002 model units for each toe and 0.011 for each web through frame 452. The smallest clearance reached 0.106 at frame 453. The check used the contact insert geometry for frames 384 through 453 and the final faster tuck for frames 454 through 460. It covers vertices at frame centres on the regular part of the ledge. It does not prove contact forces, clearance between vertices or collision safety elsewhere. Recheck the grid mapping if the edge of the ledge moves.

## Replacing just the middle

Use the original UHD master as a timing reference. The portrait starts at frame 144, the launch at 384 and the low pass at 576. Verify that frames 144 and 576 are independently decodable keyframes. This property depends on the actual encode. Splitting a different movie at the same seconds could retain part of the old shot.

The correction to the webbing and ledge came after the first composite started. The first insert covered frames 384 through 471. For the final cut keep its first 70 frames at index 240 of the 432 frame replacement. Use the revised flight for frames 454 through 519 and resume the first composite at 520. Its original feather shapes return at that point. The nine pose exposure has already ended by frame 520, so the glide uses a single pose per frame. Reassemble the UHD movie by copying the unchanged video ranges and original compressed audio. Check the decoded frame timestamps and compare frames outside the replacement to the original. Derive the smaller copies only after assembly.

The matched review presents the original above the revision, using the same frame and full width of both images. Keep the shot length fixed. A tighter crop can hide the point of contact. The visible underside of the raised wing and smooth body shading still look stylised.

## Comparing the flight

After subscription access resumed, Fable compared seven pairs of stills without version names. It preferred the revised eye, neck and foot contact but flagged the wing at frames 467 and 501. Nine poses across 11.6 milliseconds left separate bands on the downstroke and washed out the black tips. A second comparison of five pairs showed that a very short exposure revealed the feather edges but risked strobing.

For the final pass, round the outer feathers and shorten the leg tuck from 1.16 seconds to 0.55 seconds. Project two poses bracketing the exposure. Interpolate projected coordinates and depth between them, resolving visibility at each sample. Use 11 to 51 samples according to screen displacement. Reduce exposure from 6.5 to 3.34 milliseconds as the bird turns away. The interpolation approximates the short arc and retains the lighting of the first pose.

Fable preferred the final pass in a third comparison of five pairs. The sampled tips retained their black colour. Edge stepping and flat shading remain. Consecutive UHD frames showed the feet curling over several frames. At 454 and 520 the average absolute pixel change at 640 × 360 was 1.09 and 0.89 times the median over eleven adjacent differences centred on each join. This checks for abrupt changes at the inserts. It cannot rule out strobing at playback speed. Fable reviewed stills only.

## Results

The first local UHD assembly took 10 minutes 41 seconds. The final UHD master after all three comparisons was ready 21 minutes 59 seconds after the study began, including review and iteration. Final derivatives and verification followed. For each UHD master, run FFmpeg with the video stream selected, frame timing passed through and the framehash muxer. Compare timestamps in the same time base and the hash of each decoded image. Both masters contained 1440 consecutive frames on a 24 fps clock. Exactly 432 images changed, all inside the replacement. The other 1008 images matched. The compressed audio payload matched across the original and revised masters and both smaller derivatives.

Standalone UHD QC reported no warnings or errors. At the five continuous render joins (288, 432, 720, 1008 and 1296), separate from the two flight insert boundaries, the ratios of adjacent change to nearby median across all revised exports ranged from 0.95 to 1.05. The 60 second share copy was 19,073,950 bytes. The 18 second comparison was 13,340,529 bytes. Each fits the decimal 20 MB limit individually. The [offline suite](offline-rendering.md) passed 246 tests with the live editor and GNU tar checks skipped.
