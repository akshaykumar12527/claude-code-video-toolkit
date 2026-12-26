# Last Orders

> **Later version.** [Shelter](shelter.md) reopened this map and rebuilt the storefronts. The final charge was USD 0.400614.

19 December 2026. U13 production study on af007ae. Test whether a second pass over [After the Storm](after-the-storm.md) can read as live action. Preserve all six moves, focus, cut points and the continuous score and rain mix. The source project, media, receipts and worker scripts stay private.

## Single production observation

One supervised RunPod Secure RTX 4090 in EUR-IS-2, Linux Vulkan and UE 5.9 build 61469031. The verified U12 map reopened with 6,897 actors. This agrees with the 6,885 actors recorded after U12 dressing plus twelve preview and delivery cameras added before saving. The count checks gross continuity only. A project-specific worker staged the map and 138 assets separately from the fresh controller and configuration.

1. The source sets were [asphalt](https://ambientcg.com/view?id=Asphalt012), [wood](https://ambientcg.com/view?id=Wood049), [plaster](https://ambientcg.com/view?id=Plaster001), [rust](https://ambientcg.com/view?id=Rust004), [metal plates](https://ambientcg.com/view?id=MetalPlates006) and [brick](https://ambientcg.com/view?id=Bricks059). See [ambientCG's CC0 licence](https://docs.ambientcg.com/license/). Retain the source archives, checksums and licence record locally. Use only image channels from the archives. The included third party scene files stayed out of the editor and upload.
2. Keep asphalt and timber at 1024 pixels per tile. Reduce the four other sets to 512. Pack the two horizontal normal components and roughness into three channels, separate from colour. This lossy preview approach trades precision for a 2,056,155 byte texture archive. Twelve images travelled in the 4,565,980 byte worker bundle. Project texture coordinates in world space to avoid stretching individual beams. Inspect grazing angles, mortar and grain at delivery size.
3. Add 525 components for ceramic roof edges, gutters, spouts, bowls, chopsticks and kettles. Use a time varying vertex offset on the shop curtain and its trim. Anchor the stamp and upper edge. Keep rain impacts in the road material. Project separate falling drops, runoff and expanding steam in the local finish. The effect uses camera geometry and simplified motion without scene depth or a fluid solve.
4. The first lit preview retained flat lanterns. Replace 24 shades with a ribbed paper material using local height and viewing angle. Reduce the colour cast from 65 practicals. Keep Lumen selected for GI and reflections. Use native Movie Render Queue at eight spatial samples per frame, 30 fps. The local Cycles reference contributes no frames to the Unreal edit.

## Comparison limits

The local reference uses the same camera moves and a separate geometry adapter, lighting, surface response, ripple maps and colour handling. Blender 5.3.0 used Cycles on Apple M4 Metal with adaptive sampling and denoising enabled. The native 960 by 540 motion reference used up to eight samples per pixel. The six HD stills used up to 20 and the UHD still up to 24. Put the two five second openings side by side at 960 by 540 per view and inspect the first, middle and last frames. Cycles shows a brighter, more fragmented reflected strip. The Unreal version has darker pools and a clearer silhouette at the street edge. No isolated speed, hardware ray tracing or accuracy claim follows. For future material tests, fix the light distribution and use the same maps, transfer functions and camera exposure before attributing a difference to the integrator.

## Production record

| Measurement | Result |
| --- | --- |
| HD film | 1920 by 1080, 900 frames in 30 seconds |
| Matched fifth move | 1920 by 1080 and 3840 by 2160, 150 frames each |
| Production start to HD | 29 min 12 s |
| Through UHD clip | 33 min 17 s |
| Through full comparison movie | 34 min 38 s |
| HD source requests including encoding and transfer | 454.48 s combined, 60,487,167 bytes |
| Matching HD and UHD jobs through retrieval | 71.66 s and 182.22 s |
| Startup including engine restore | 658.28 s including 423.86 s for the engine |
| Lease through deletion | 1585.55 s |
| GPU and temporary disk estimate | USD 0.40247 at USD 0.91381 per hour |
| Reserved pending billing | USD 0.91381 against USD 10 |

Timing starts at 12.27.18 UTC. The lease began 5 min 43 s later. Local rendering and remote setup overlapped. The estimate includes previews, idle time and retrieval. Existing engine storage, separate traffic charges if any, local power and review services fall outside this estimate. The one hour provider deadline and 900 second idle timeout remained in force. Direct lookup after deletion returned 404 and the inventory contained zero Pods. The U12 receipt still covered only 374.432 seconds of 1506.44 at this check. Preserve both holds until reconciliation.

## Delivery and judgment

The offline suite passed 246 tests with two environment skips. All seven original camera clips decoded to 150 frames each with no duplicate neighbours in reduced grayscale. Reviewed the start, middle and end of all six moves and compared both cuts at matching times. The five largest changes in the master occurred at frames 150, 300, 450, 600 and 750. The comparison check first ran before encoding finished. The rerun after encoder exit passed. Wait for encoder exit before probing. Standalone QC passed for the HD master, both lantern clips, the U12 comparison and the lighting comparison. Narration and caption checks do not apply. H.264 and 48 kHz stereo AAC durations matched. The decoded master and both lantern tracks matched their corresponding U12 audio exactly. FFmpeg measured the master at minus 14.3 LUFS and minus 2.7 dB true peak.

Verified 178 members of the returned native archive including 47 sequences. A new editor restore of U13 remains untested. The camera comparison supports an improvement in the lighting and surface detail. Repeated fixtures and regular silhouettes still betray the constructed set. The production study is complete. The live action threshold remains unmet. For another attempt, test a single irregular, measured storefront with modelled interior depth and edge wear at the nearest camera distance before rebuilding a street.
