# Shelter

> **Final charge.** The three workers posted USD 1.448773 in total, which replaces the provisional figures below.

19 December 2026. U13b refinement of [Last Orders](last-orders.md) on 23d9b76. Preserve the six camera moves, durations, focus and continuous soundtrack. Test whether a second creative reviewer can help identify and correct the most visible signs of a constructed street. Private pictures, artwork, worker scripts, prompts and receipts stay local to the production workspace and authorised services.

## What changed after review

Claude CLI reported Fable 5.2. The owner authorised private frame review. The reviewer saw selected stills, including pairs at matched or adjacent frame numbers. It did not watch the complete motion or run the editor. Treat the results as creative feedback from one production, with no controlled measurement of the benefit of a second model.

1. Preserve the wide composition. Replace shallow luminous panels at two shop fronts with recessed shelving, suspended practicals and bottles. The first local Cycles proof looked closed. A warm rear wall restored the lattice silhouette. Reduce shelf clutter and vary the bottle spacing. Check again in Unreal. Cycles was used for blocking only.
2. Keep the world projected wood texture aligned with the length of the post. Reduce the repeat from 121 to 42 cm, mute the red tint and darken low wet areas. Generate rounded cedar profiles locally with bevels between 2.5 and 3.5 mm. Check bounds in centimetres after import before replacing the 37 slats, ten posts and 35 rails. The scene uses the [same CC0 surfaces as U13](last-orders.md#single-production-observation).
3. Vary the lantern ribs and paper emission with height. A distorted ink mask introduced jagged edges. Reduce the distortion and rasterise the original stamp again at 2048 pixels instead of 512. Increase the noodle sign to 512 by 2048 with heavier type and lower emission. Transfer raster artwork only. Increase Movie Render Queue spatial samples from eight to twelve. Several changes contributed to the result.
4. The first correction reduced the rain too much. Keep about four in five candidate streaks within the exposed area, vary length and weight by surrounding light. This screen composite cannot model complete occlusion or surface interaction. At the counter, replace stacked cylinders with turned ceramic profiles and put a printed label on dark bottles. Review both variants against the same view. Fable preferred the revised counter but still identified the uniform surfaces as synthetic.

## What failed and how to repeat safely

The private lettering edit saved successfully before its response failed to decode. The controller expects a mapping. Return named counts and check the existing assignments before repeating an edit. Readback confirmed the stamp and three signs. A later camera request hit the editor lock while the crockery edit was saving. Wait for the edit response before submitting another request. A completed camera transfer does not prove that the editor is free. The first move was retained and the rejected second request was repeated after the save. The opening therefore predates the final counter dress. Keep separate take records when changes occur between shots.

Use the original private sources and the licensed build for repeat work. See the [handoff](../../projects/unreal-rendering/HANDOFF.md). The editor and import changes used a private project hook. The shared worker interface is unchanged.

## Interrupted delivery

Three sequential Secure RTX 4090 leases used Linux Vulkan and UE 5.9 build 61469031. Each had a one hour provider deadline and a 900 second idle timeout. No other workload was stopped.

- The first worker delivered five HD moves. A provider request failed during the last HD move. The supervisor was interrupted and the worker had disappeared by the time inventory could be checked. The local receipt measured 11,800.68 seconds until confirmation. Its USD 2.99544 estimate includes time after the deadline and is unsuitable for billing. Preserve the raw ledger. Record provider charges separately.
- A preflight inventory request failed before a new lease was created. Retry after checking inventory. The second worker restored U13 and repeated the saved U13b edits. Before the final HD move the second set contained 8,215 actors. The seven fewer actors correspond to six preview cameras and the first opening camera on the first worker. Imported bounds, material counts and prop replacements agreed. Save a native checkpoint before rendering and refresh it after each accepted delivery.
- The second worker delivered the final HD move. The 4K render completed remotely, then a failed status read triggered the private script's exit cleanup before transfer. That output was lost. Keep the provider deadline while allowing bounded retries of status and chunk reads. Avoid replaying an edit, allocation or render just because a read failed. Wait for unrelated work to release the account before recovery.
- A separate private recovery script retried interrupted reads and deferred explicit cleanup until after retrieval. The original exit handler remains unchanged. The third worker reopened the revised native map and 193 project assets from the second worker. It delivered the 4K move and returned 198 archive members including 49 sequences. The archive contains 47 inherited U13 sequences and the two recovery camera sequences. Preserve the first five HD clips and their source camera definitions for exact continuity. The final archive passed member verification. The fresh editor restore exercised the preceding checkpoint.

## Time and cost

| Measurement | Result |
| --- | --- |
| HD master | 1920 by 1080 at 30 fps, 900 frames |
| Matched fifth move | 1920 by 1080 and 3840 by 2160, 150 frames each |
| Production start to HD | 3 h 56 min 44 s |
| Through native UHD delivery | 4 h 30 min 8 s |
| Through final comparison encode | 4 h 30 min 26 s |
| Six accepted HD requests including retrieval | 1243.75 s combined, 59,905,171 bytes |
| Matching HD and UHD jobs including retrieval | 218.10 s and 377.45 s |
| First worker posted so far | USD 0.808752 for 3196.451 s |
| Second worker estimate | USD 0.356177 for 1403.18 s |
| Third worker estimate | USD 0.286749 for 1129.66 s |
| Combined provisional GPU and disk cost | USD 1.45168 |
| Three reservations against USD 10 | USD 2.74143 pending reconciliation |

Wall time starts at 13.14.04 UTC. It includes the long interruption, queue wait and lost attempts. The six successful HD timings exclude retries. All workers used EUR-IS-2, with a combined GPU and temporary disk rate of USD 0.91381 per hour. This account of costs excludes existing engine storage, separate traffic charges if any, local power and model services. The first posting covers less than one hour. Its finality and the reason for the difference remain unknown. Preserve the reservations until charges settle. Direct lookup returned 404 for each worker and final inventory listed zero Pods. Earlier U12 and U13 charges posted at USD 0.381092 and USD 0.400614 respectively.

## Verification and release

Offline Unreal suite passed with 246 passes and two environment skips. All seven accepted source clips decoded to 150 frames each with no duplicate neighbours in reduced grayscale. Reviewed the starts, midpoints and ends of all six moves. The master had its five largest changes at frames 150, 300, 450, 600 and 750. The native HD and UHD close shots were rendered on different workers. Across 150 corresponding frames, resizing each to 480 by 270 with area filtering gave a mean absolute channel difference of 1.43 on the byte scale. The downsampled check tests broad consistency. Inspect the full resolution crop for differences in fine detail.

Standalone QC passed on the film, the two close shots and the synchronised comparison. Narration and caption checks do not apply. H.264 and 48 kHz stereo AAC durations matched. The decoded master and lantern tracks matched their U13 counterparts exactly. FFmpeg measured the master at minus 14.3 LUFS and minus 2.7 dBTP.

Treat contact sheet feedback as a lead. The final reviewer suspected a can texture swap and clipped windows. Direct checks at frames 150, 224 and 299 preserved the can order as the perspective changed. At frames 765, 824 and 869 no pixel reached 248 in all three channels. This near-white check cannot rule out clipping in an individual channel or at other times. The comparison shows more interior depth and clearer lettering. Repeated fixtures and overly clean surfaces remain visible. This pass still reads as CG.
