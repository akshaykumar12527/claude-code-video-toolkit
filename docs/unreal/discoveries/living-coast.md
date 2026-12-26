# The Living Coast

> **Later version.** The [gannet revision](gannet.md) replaced 18 seconds of this film. At the last check only part of the bill had posted, USD 0.284508 of an estimated USD 0.573845.

U16, 19 December 2026. A sixty second original animation follows a northern gannet from a clifftop to a colony. Six compositions share a stereo score. The creative test is whether unfamiliar viewers believe any of the images were filmed on location. Technical delivery cannot settle that question.

## From water to an eye

The [Cornell Lab](https://www.allaboutbirds.org/guide/Northern_Gannet) describes the long wings, black tips and gold crown. The [Scottish Seabird Centre](https://www.seabird.org/uploads/store/mediaupload/1580/file/SSC%20Dive%20In%21%20-%20Seabirds%20-%20FINAL%20PACK.pdf#page=11) describes the blue eye ring and bill. The animal is an original interpretation. Keep the shape readable from a distance before adding detail.

GPT 6.3 Astra suggested cutting from an inverted coastline in a dewdrop to the reflected sky in the eye. A separate Fable request failed because the Claude CLI reported a subscription issue. Neither model received private images for this consultation. There is no paired judgement.

Use the same composition centre on either side of the cut. For the droplet, sample the inverted moving background through a curved radial mapping. Darken the rim and add a broad lower highlight. The eye combines separate curved surfaces, an iris pattern, a catchlight and a translucent sweep. A shadow crosses the close view before the bird turns. This is an optical approximation.

The first plumage pass exposed feather strokes through the eye. Keep the depth of the visible surface at each pixel. Reject strokes that fall behind it and check which side of the head the surface normals select. After changing a native function signature, rebuild the local library successfully before testing. An older binary interpreted the new vertex stride incorrectly and produced coloured noise.

In the takeoff study, the ledge ended inside the image. Extending it behind the camera then exposed inverted triangles during the turn. Increase camera distance and check the whole projection through the turn. Track the feet, wing tips and receding ledge at several instants. The larger bird uses articulated wing surfaces and individual primaries. Distant birds use simpler meshes. The two representations differ in proportion. Neither is a validated flight model.

## Staging the plates

The [earlier sea](borrowed-wind.md) and its [CC0 rock sources](atlantic.md#preparing-the-coast) underpin a new set of camera moves. The [Poly Haven licence](https://polyhaven.com/license) also covers the [dusk sky](https://polyhaven.com/a/qwantani_dusk_2_puresky). The worker used the existing private engine cache. Check the packed hashes before upload. The sky has warmer highlights and the new foam varies with distance to the rocks and with wave phase. The search for a crest still shades a plane. The foam is procedural and the visible surface lacks true depth.

The first water droplet reflected an empty horizon. Move the background camera towards the stack for the first range alone. Inspect the result after refraction, since a blurred background may also supply sharply visible detail. Inspect the portrait against the next camera, then the feet against the launch ledge and the lead bird against the low waves.

Make a sixty second edit at 24 fps. The six shot lengths are 6, 10, 8, 12, 12 and 12 seconds. The portrait ends at frame 384. That cut sits inside a render range. Bake a key at each source frame. The private editor uses its existing 30 fps sequence and output profile. Advance the authored action by one twenty fourth of a second per key and interpret each decoded frame once at 24 fps. This preserves sampling order. It changes the speed of effects tied to engine time. The sea uses camera X as a clock, so the first backgrounds move more slowly than the pursuit.

Render ten ranges of 150 frames at 3840 × 2160 with seven spatial samples. For zero based range k and local index r, compute delivery frame 144k + r − 3. At a cut between ranges discard three handles on each side. At continuous range boundaries combine matching samples over six frames. Measure changes at frames 288, 432, 720, 1008 and 1296 separately from the five intentional cuts. A motion test that expects every boundary to be continuous will report the match cut as an error.

The original soundtrack layers synthesised surf, gusts, wing beats and distant calls over a score made from detuned harmonics with string, horn and bell envelopes. No field recordings or orchestra were used. Keep one audio stream throughout export.

## A reveal that explains the work

The short preview tests the match cut. A 24 second breakdown compares the same action before and after compositing. A separate 60 second HD showcase gives the colony reveal longer to develop. Keep the main 4K animation clean.

Draw a depth tested grid over the animated surfaces. Use surface coordinates and choose the spacing for a readable preview. The grid illustrates curvature and movement. It does not show every triangle. Use the same time and projection for the wire and shaded views or a moving wipe will expose the mismatch. Reduce the score over an empty stretch of coast, then bring in a foreground bird on frame 986 as the flock appears. Give the reveal a separate sound master. Reusing the same compressed audio is appropriate only for picture exports of the same mix.

## Measurement

Toolkit base c733d8e. One RunPod Secure RTX 4090 worker started with an independent one hour stop. The Linux Vulkan editor used Unreal 5.9.0 build 61469031. It was ready in 513.45 seconds. The private engine restore took 340.16 seconds and editor startup took 52.38 seconds. The worker returned ten 150 frame UHD plates and ten test frames. The native archive matched all ten production sequence identifiers among twenty retained sequences. A new editor reopen remains untested.

The clock recorded 2260.693 seconds on the lease. At USD 0.89 per GPU hour and about USD 0.02381 per temporary disk hour, estimated incremental cost is USD 0.573845. Hold USD 0.91381 against the original USD 10 allocation pending provider receipts. No increase was needed. Shared storage, local work and existing subscriptions are excluded. The provider returned 404 for the deleted worker and listed zero Pods.

The folded wing and feet remain stylised. The circular eye and visible junction between head and neck can also break the illusion. The local flock can pass in front of a cliff when real depth would hide it. The colony shot shows flying birds. It does not simulate occupied nests or interactions between birds.

The UHD master took 41 minutes 51 seconds from project start, including local model development and cloud staging. This excludes the later showcase, derivatives, archive and review. The [offline suite](offline-rendering.md) passed 246 tests. Two tests require a disposable editor or GNU tar. Private source and receipts stay with the owner.

The clean UHD, HD and 720p films each decoded to 1440 frames with matching AAC payload hashes. No identical adjacent reduced images. At continuous joins the ratio of adjacent frame change to the nearby median was 0.95 to 1.01. The four largest changes in the clean master fell at deliberate cuts. The separate showcase also decoded to 1440 frames. Its two exports shared one audio hash. The 720p clean copy was 19,090,295 bytes and the 720p showcase was 19,037,417 bytes. Both fit the decimal 20 MB limit individually.

Standalone QC returned zero errors. It compared alternate sound masters and the raw mix as if they were consecutive scenes and warned about their level difference. The HD clean film measured minus 14.3 LUFS and the HD showcase minus 15.2 LUFS. The optional 24 second breakdown was quieter at minus 16.2 LUFS. A local motion warning at 6.2 to 8.2 seconds concerned a static portion of the grid background. Every adjacent pair of reduced full frames in that interval changed.
