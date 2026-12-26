# Rain Check

> **Later versions.** [After the Storm](after-the-storm.md), [Last Orders](last-orders.md) and [Shelter](shelter.md) rework this set. The final charge was USD 0.618280.

19 December 2026. U10 production study based on 1ccebac. The film, source, native map, sequences, receipts and encoded clips remain private. See the [release checklist](../../projects/unreal-rendering/RELEASE.md) and [handoff](../../projects/unreal-rendering/HANDOFF.md).

## The edit

A low camera follows reflections on wet paving. A sideways move reveals a vending machine. The next view looks up between blade signs at the wires and offices above. The camera passes an empty counter and follows the line of lanterns to a close view of the ink stamp. The last move settles at the wooden doors. A repeating rain character connects the lantern, curtain and shop name. Each move occupies 150 frames at 30 fps. Continuous stereo rain and an original eight bar electric piano score at 64 BPM carry the cuts. No narration or test cues.

## Production record

| Measurement | Result |
| --- | --- |
| HD film | 1920 by 1080, 900 frames, 30 seconds |
| Matched fifth shot | 1920 by 1080 and 3840 by 2160, 150 frames each |
| First production work to HD movie | 38 min 52 s |
| First production work to both comparison movies | 42 min 40 s |
| Including comparison still | 43 min 33 s |
| Secure lease through deletion | 2443.39 s including 415.43 s startup |
| GPU and temporary disk estimate | USD 0.62022 at USD 0.91381 per hour |
| Reserved against the new USD 10 ceiling | USD 0.91381 pending billing |
| Final HD camera requests, encode and retrieval | 578.42 s combined, 62,822,686 encoded bytes |
| Matching HD and UHD jobs through retrieval | 91.0 s and 226.4 s |
| Matching HD and UHD editor requests | 68.97 s and 164.19 s |

Wall times start at 10.21 UTC and include concurrent work. The HD movie finished while the UHD pass ran. Archive, PR review and subsequent checks are outside production time. The estimate includes rejected previews, rebuilding, transfer time and idle time. It excludes existing private engine storage, any separate traffic charges, local work and review services. The one hour deadline, 900 second idle timeout and explicit deletion all remained in place. Direct lookup returned 404 and the inventory was empty.

One RunPod Secure RTX 4090 in EUR-IS-2, driver 595.112.07, Linux Vulkan and UE 5.9 build 61469031. A private copy of the blank stage worker carried the project editor hook. No change to the shared worker contract. The set used 5,497 actors after dressing, original procedural geometry, custom materials, locally rasterised lettering and native Cine Camera and Level Sequence tracks. Movie Render Queue used eight spatial samples per frame, one temporal sample and manual focus. Each shot was encoded privately from PNGs to H.264 before verified transfer. The two resolutions used the same camera keys and independent native renders. The UHD render and local finish ran at 3840 by 2160, including rain and grain.

## What changed after review

The first set blew out the timber, exposed an empty skyline and cropped the vending machine. Reduce practical light intensity, keep exposure manual, add buildings at the junction and inspect the first and last views. A lit sign clipped a paper lantern. Raise the mount and project the stamp onto the curved surface. Review the doorway framing against the entire shop sign. The second complete rebuild took 398 seconds against 82 for the first. Later detail passes modified the saved set in place.

Wet reflections combine surface highlights with approximate projected light from shop fronts. Rain and splash rings were composited locally using camera projection. The finish includes mild glow, grain and grading. The geometry and saturated lighting give a stylised result. This test establishes an original cinematic sequence with depth and parallax. It does not demonstrate photographic realism, physical rain simulation, ray traced reflections or long form cost scaling.

## Checks

Before adding rain, grain and grading, decode the six HD camera clips and the UHD take. Each contained 150 frames. At 256 by 144 the smallest mean absolute change between adjacent grayscale frames was 1.556 on the byte scale across all seven clips. No duplicate frames detected. Compression and lighting can also change pixels. Assess the move visually alongside this check.

All 900 decoded HD frames differed from their neighbours. The five largest changes in reduced grayscale frames occurred at frames 150, 300, 450, 600 and 750. Reviewed the start, middle and end of all six moves and listened across edits. The film fades in and out. Integrated loudness was minus 14.6 LUFS with true peak minus 2.7 dBTP. Both five second clips measured minus 13.8 LUFS and minus 2.8 dBTP. FFprobe confirmed H.264, stereo AAC at 48 kHz and matching stream durations. All three standalone render checks passed. Template, caption and narration checks do not apply.

Across all 150 comparison frames, mean absolute channel difference after reduction to 480 by 270 was 1.46 on the byte scale. The full size comparison at frame 75 shows finer edges on the ink and paper ribs. It compares final encodes including grading, grain and rain. No fresh restore of the native map was tested.

These checks need the private archive. The private project.json records SHA-256 digests. From the project directory run review.py with Rain-Check.mp4, Rain-Check-HD.mp4 and Rain-Check-4K.mp4 as three arguments. From the repository root repeat the following for each file.

```bash
u=projects/unreal-studio/u10
.venv/bin/python tools/qc.py --project "$u" --render "$u/Rain-Check.mp4"
ffprobe -v error -show_entries stream=codec_name,width,height,avg_frame_rate,duration,sample_rate,channels,nb_frames -of compact "$u/Rain-Check.mp4"
```
