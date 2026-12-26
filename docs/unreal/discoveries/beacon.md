# Two readings of a wave

> **Update.** Moving feet, a timed touch and a second host are covered by [four steps and a touch](step-contact.md) and the [managed step](managed-step.md).

15 December 2026. Based on dbec159 with the Beacon changes. Test an original Blender action on a mechanical rig with a locked Unreal camera. Follow the [walkthrough](../../../examples/unreal-studio/README.md#compare-two-beacon-performances). The earlier [static product trial](speaker-leases.md) could not establish whether bones, timing or expressions survived import.

## Source and comparison

Blender 5.3.0, centimetres, Z up. The eight joints are Anchor, Chest, Head, Eyes, Smile, Shoulder, Elbow and Wrist. Vertices have one joint each. Both feet belong to the stationary root. A turn and blink lead into a wave. The second version waits another 20 frames to lift the arm and change the mouth. Each pose has a key at each sample. The 301st key closes a ten second action at 30 fps. There are 300 displayed frames. Keep one armature, one action, no leaf bones and no key simplification. Compare against source.json and the editable Blender file.

The first Mac import into Unreal 5.9.0 build 61469031 returned a SkeletalMesh, Skeleton, AnimSequence and PhysicsAsset, five named material slots, all eight joint names and a ten second clip. The sample reconstructs the palette by slot name. The reported Z half extent was 51.78 cm. Bounds include the physics setup. Do not equate that number with the exact visible mesh height.

**First failure.** Both movies passed timing and silent QC while the character was sideways and the waving hand was hidden. The skeletal import faced positive Y on this setup. Rotating this actor by 90 degrees about Z brought the face towards the camera on negative X. Check direction visually on a new asset or importer before adopting this correction.

Use a possessable actor binding and a skeletal animation section in each Level Sequence. Its start offset uses the sequence tick resolution. The second reading starts at five seconds in source time. Camera keys and cut remain identical. Keep map, exposure settings and playback range matched. Use the same clip and actor instead of splicing different rigs into the comparison.

## Mac result

The corrected Metal renders showed a blink at zero-based frame 23 in both versions. At frame 47 one hand was already raised and the other was still down. The delayed arm lifted while the head held its turn. Both returned to neutral at frame 149. Silent QC passed for both five second movies.

[The check](../../../examples/unreal-studio/check_beacon.py) downsamples the 960 by 540 image to 480 by 270. It counts bright eye pixels, tracks orange pixels outside the ear and reads two dark sole strips. The first hand mask started too close to the head and detected the orange ear for the entire movie. The corrected mask starts at X 296. The hand entered and left the region at frames 41 and 105, then 61 and 125 in the second take. Both soles stayed at Y 241 throughout. These numbers calibrate this example. A framing, palette or lighting change requires a new baseline.

This is evidence for a fixed root, a joint-driven face and rigid segments. A planted image row is not a physical contact measurement. Moving root motion, skin deformation across joints, gaze targets, facial shape curves, speech and retargeting need their own tests. The general [performance handoff](../interchange.md#performance-handoff-to-test-next) remains open.

## Private worker result

A fresh Secure RTX 4090 in EU-CZ-1 reached ready after 629.99 s. The verified Linux editor extraction took 431.99 s and editor startup took 36.35 s. Only the original 395 KiB FBX was sent from the character project. The controller checked its SHA256 on both ends. The separate allowlisted toolkit bundle contains no performance asset. The worker imported the action in 8.08 s. The eight joint names, five slots and duration matched the Mac result. Z half extent matched within 0.001 cm.

The first Linux queue took 176.75 s and the second 48.55 s. Mac queues took 10.40 and 8.07 s. A worker utilisation query timed out, so the cause of the slowdown is unknown. The frame counts continued advancing. This one host was slower than the Mac for both renders.

Both retrieved movies passed silent QC. Across 150 decoded frames, Mac versus Linux mean SSIM was 0.993402 for the prompt version and 0.993338 for the delayed version. Linux showed the same blink and hand window frames as the Mac. The two sole rows were 240 and 241, each stationary. Matched frames showed the turn, blink, raised arm and return on both hosts. One pixel of variation across renderers is within this fixture's check. No real foot contact or motion tracking claim follows.

The worker was deleted and the studio list verified empty. The estimate for 955.13 s through deletion was $0.242 including temporary disk, before volume requests. Billing had no posted record at cleanup. The editable source and local snapshot were retained privately. The cloud character trial used temporary storage only.
