# After the Storm

> **Later versions.** [Last Orders](last-orders.md) reopened this map and replaced its surfaces. The final charge was USD 0.381092.

19 December 2026. U12 single production observation on e412bb2. Repeat [Rain Check](rain-check.md) with the same six moves, focus, cut points, synthesised rain ambience and electric piano score. Compare fine detail, light transport and wet surfaces at matching times. Keep all source files, images, sound, logs and receipts private.

## Method

One RunPod Secure RTX 4090 in EUR-IS-2, Linux Vulkan and Unreal Engine 5.9 build 61469031. Check the original private archive against its manifest. Restore only the map and 118 project assets into the fresh private stage. Keep the controller and project configuration separate. This project used its own editor hook and restore step. The shared blank worker contract is unchanged.

1. Enable mesh distance fields on the fresh stage. The original map loaded with 5,506 actors including cameras. Add 1,379 pieces of original geometry including a bicycle, pipework and shop fittings. Keep the imported artwork in place.
2. Select Lumen for global illumination and reflections on each new Cine Camera. Mesh distance fields and the two Lumen allow flags read back as one. Replace the projected colour on the road with spatially varying roughness and normal perturbations. Drive rings with material time, distance from seeded impacts and decaying amplitude. Use separate timber, oxidised metal and ribbed paper shaders.
3. Preview the foreground and the depth of the street together. The first fog property assignment failed in Python. Use the component's set_volumetric_fog method. The first lit preview lost distant contrast. Scaling 65 point lights to 34 percent made foreground details hard to see. Multiply that result by 1.41 for the final pass, about 48 percent of the original intensity. Use fog density 0.24, volumetric extinction scale 0.59, manual exposure bias minus 0.97 and bloom intensity 0.47.
4. Render 150 frames per move at 30 fps in Movie Render Queue with eight spatial samples. Repeat the fifth move at native UHD. Retrieve verified camera clips, project falling drops and splash spray in camera space, finish the colour and composite the original continuous mix locally. Compare both complete edits side by side. Check the same lantern frame at both resolutions.

Epic documents [Lumen](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine) and [volumetric fog](https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-fog-in-unreal-engine). The settings above describe this scene only.

## Limits

The wet surface responds to scene lighting. The camera settings and console flags establish configuration. Hardware ray tracing and individual ray paths remain unverified. The drops and splash spray are independent of the animated ripple field. There is no coupled fluid or collision solve. The separate local Cycles lighting reference uses its own materials and ripple maps. No reference frames enter the Unreal edit. Procedural geometry, saturated signs and repeated fixtures remain visible. Treat this as a cinematic realism study. Photographic realism remains unproven.

## Production evidence

| Measurement | Result |
| --- | --- |
| HD master | 1920 by 1080, 900 frames in 30 seconds |
| Matched fifth move | 1920 by 1080 and 3840 by 2160, 150 frames each |
| Production start to HD master | 35 min 16 s |
| Through native UHD delivery | 38 min 1 s |
| Through synchronised comparison movie | 38 min 24 s |
| Six HD requests including encode and retrieval | 481.50 s combined, 50,917,607 bytes |
| Matching HD and UHD jobs including retrieval | 78.82 s and 178.65 s |
| Startup including engine restore | 569.73 s including 427.60 s for the engine |
| Lease through deletion | 1506.44 s |
| GPU and temporary disk estimate | USD 0.38239 at USD 0.91381 per hour |
| Reserved pending billing | USD 0.91381 against USD 5 |

Elapsed production starts at 11.36.59 UTC with overlapping local and remote work. It excludes later checks, archiving and review. The one hour deadline and 900 second idle timeout remained in force. Direct lookup after deletion returned 404 and the account listed zero Pods. The estimate includes startup, previews, idle and retrieval time. Existing engine storage, any separate traffic charges, local electricity and review services are outside the compute estimate. U10 posted USD 0.618280 for 2440.983 seconds. U12 reused the saved set, so the two lease totals do not isolate rendering speed.

## Verification and next use

All seven source clips decoded to 150 frames each with no duplicate neighbours in reduced grayscale. Reviewed the start, midpoint and end of all six moves and compared both edits at matching times. The five largest changes in the master occurred at frames 150, 300, 450, 600 and 750. The full film, HD and UHD lantern clips and side by side movie passed standalone render QC. The decoded stereo tracks for the master and both lantern clips matched their U10 counterparts exactly. The side by side movie carries the same audio as the master. The 48 kHz AAC and H.264 streams had equal durations. FFmpeg ebur128 measured the master at minus 14.3 LUFS and minus 2.7 dB true peak. The film opens and closes on black. Narration and caption checks do not apply.

Read all 142 members of the returned native archive including 34 sequences. The U10 map reopened successfully. A fresh editor restore of the saved U12 map remains untested. The offline suite initially encountered the live startup lock. Rerunning after startup gave 246 passes and two environment skips. Schedule offline tests outside the lease creation window. For the next realism test compare one close foreground asset against the local lighting reference before repeating the entire edit. Keep the two renders separate.
