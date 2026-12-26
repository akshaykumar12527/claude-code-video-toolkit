# Súil

> **Update.** The displaced sea grid was replaced in [The Borrowed Wind](borrowed-wind.md#replacing-the-grid). The final charge was USD 0.821399.

19 December 2026. U14, The Atlantic Coast. Production used toolkit base e516d5d. The documentation branch advanced to 0eb23d9 before the final offline test run. The question was whether an original exterior could sustain six views after [Shelter](shelter.md). A hollow in a fictional Irish headland catches the sky. The camera leaves the pool for the breakers and the grass, returns to its rim, rises above the ledge and finally looks straight down. Fable 5.2 proposed the eye motif and the change from slate to gold. The owner authorised private frame review through Claude CLI.

## Preparing the coast

Use [Poly Haven's licence](https://polyhaven.com/license) and [ambientCG's licence](https://docs.ambientcg.com/license/) to check the individual assets before staging. This production used CC0 files from [Coast Rocks 01](https://polyhaven.com/a/coast_rocks_01), [Coast Rocks 03](https://polyhaven.com/a/coast_rocks_03), [Coast Land Rocks 02](https://polyhaven.com/a/coast_land_rocks_02), [Rock Face 02](https://polyhaven.com/a/rock_face_02), [The Sky Is On Fire](https://polyhaven.com/a/the_sky_is_on_fire) and [Rock030](https://ambientcg.com/view?id=Rock030). No marketplace pack or new engine distribution was needed. Keep the engine in the approved private cache. Keep sources, converted assets, renders, scripts and provider records private.

1. Fetch the glTF mesh buffer and the matching 1K maps separately. Relative texture requests returned 404 here. Check the asset listing for the JPEG directory. Verify the source hashes again before conversion.
2. In Blender, centre each scan, normalise the three dimensions independently and retain the original UVs during decimation. Choose the world dimensions explicitly when placing each instance. Inspect imported bounds before judging scale. The project also builds a mesh for a tide pool, a grid for wave displacement and a patch of bent grass.
3. Keep the red normal component, invert green for Unreal and carry ambient occlusion in blue. The production used JPEG and compensated for sRGB sampling in the material. This saves upload time at the expense of precision. Prefer lossless linear data when judging small surface features. The sky is a compressed upper crop of the source panorama. This approach gives up range and coverage outside the chosen view.
4. Check the 19 converted files against a second manifest before uploading. The complete worker bundle measured 6,159,266 bytes. The cached engine still takes time to unpack. Keep startup and Movie Render Queue time separate.

## What the camera exposed

The first four scans arrived within about a centimetre of the intended metre on each axis. Even with correct units, scaling a low coastal scan vertically turned its peaks into needles. The telephoto view showed daylight below an open surface. Build a solid core first. Layer the surface scans across it and keep their height modest. Review at water level as well as from the crane. Reducing the height of the pool mesh also softens the regular peaks along its distant edge.

The first wet shader lost most detail on the shadow side of the pool. Add cool fill and restrict the lowest roughness to the wet band. The first macro showed rounded shells with no convincing contact. Replace that composition with a rain ring viewed just above the waterline. The same ripple strength looks graphic in a wider view. Vary amplitude between impacts, reduce their number and check the opening, middle and end of the move.

The sea uses a displaced grid, smaller moving normal detail and a foam mask driven by height, noise and distance from selected rocks. The pool samples a reflected sky with a separate ripple field. The gold cue follows camera height. Changing a camera can therefore change the lighting. The direction of the overhead glint is an artistic choice. For physically consistent reflections the next test needs a shared lighting model for sky, water and shore.

The camera moves and animated surfaces run in Unreal. The local finish uses the same keyed positions and lens to project spray and two gliding seabirds. The first spray appeared as luminous balls. Move the origins back to the surf line and reduce opacity in the wide shot. Neither the particles nor the birds interact with the depth buffer. The original stereo mix uses filtered noise for wind and breakers, bowed tones, glass harmonics and one last drop. A continuous mix spans the picture cuts.

The reviewer saw selected frames from three passes. Fable favoured the grass and the low ripple after revision. It flagged repeated outlines, excessive gloss, uneven water scale and yellow grass. These are judgements from still images. They do not establish that the film would pass a blind live action test.

## Worker and recovery

RunPod Secure, RTX 4090, Linux Vulkan and the private 5.9.0 editor build 61469031. The camera requested Lumen. No matched path tracing test was performed. The worker became ready in 725.08 seconds, including 449.49 seconds for engine materialisation and 55.84 for the editor. The first shot had 40.04 seconds of editor work but took 90.41 seconds through local retrieval. Measure the encoded size and download time before scheduling the remaining shots. Allow time for final retrieval, shutdown and verification before the independent one hour limit.

The first shoreline correction failed when the new action was missing from the private dispatcher. Check the log for rejection before resubmitting. The corrected request returned 1,577 actors. Save the map and transfer a checked private archive before committing to the long takes. Use bounded retries for read operations only. Verify each encoded take against its remote length and SHA-256. A transport digest alone says nothing about the framing.

Run the [offline suite](offline-rendering.md) before rental. Avoid sharing the provisioning lock with live work. Running it during provisioning produced a busy error in the simulated second creation failure. The rerun after startup and the final run after worker deletion each passed 246 of 248 tests. Two skipped cases need a separate disposable editor and GNU tar respectively. These tests cover the existing tools. They do not execute the private editor hook or finish.

## Delivery checks

The six 150 frame moves use eight spatial samples. The HD edit runs 900 frames at 30 fps with 48 kHz AAC audio. Its five largest changes in downsampled luma occur at the five cuts. The first frame fades up from near black. Use a separate poster. Measured integrated loudness is −16.4 LUFS and true peak is −1.9 dBTP. Standalone QC flagged the quieter level against its −14 LUFS YouTube target. The mix retains a quiet tail. Template, caption and narration checks do not cover this production.

Compare the fifth move at 1920 by 1080 and 3840 by 2160. The comparison plays synchronised crops at 200 percent for HD and 100 percent for UHD. A separate timing check area averages each full frame to 240 by 135, takes the absolute difference in each colour channel and averages across the frame. The median was 0.95 and the maximum was 1.23 on a scale of 0 to 255. This is a coarse agreement check. The two intermediates used different compression settings and the finish adds grain. A score at reduced resolution cannot measure fine detail.

From the start of asset research, the HD master took 38 minutes 21 seconds. The five second UHD reveal took 205.62 seconds through retrieval. The timing includes encoding and transfer of 38,581,165 bytes. The paired HD take took 92.03 seconds through retrieval.

## Cost boundary

One Secure RTX 4090 worker reported 3,241.632 seconds from the local lease clock. At USD 0.89 per hour plus approximately USD 0.02381 per hour for temporary disk, estimated incremental cost was USD 0.822843. The independent shutdown limit was one hour. The reservation covers that hour at the quoted rate. Keep additional budget available for any provider delay in deletion. Here the worker was removed around six minutes early. Retain the full USD 0.91381 reservation against the owner's USD 10 cap until billing posts. This excludes ongoing shared cache storage, local work, subscriptions and creative review. The delete check returned 404 and the account reported zero Pods. This run supplies no qualification evidence for any other provider.

## Full native master

The first UHD timing left room for the other five moves on the same lease. Through retrieval, the six separate UHD clips took between 177 and 245 seconds each. The private finish applied the same edit, projection and grade at native size. The HD intermediate used x264 CRF 13. UHD used 16 except for the final overhead at 18 to limit transfer size. The full UHD movie finished 1 hour 1 minute 53 seconds after research began. The two masters have identical AAC payload hashes. Both decoded to 900 frames. Both placed their five largest changes at frames 150, 300, 450, 600 and 750. Across the complete edit the median reduced frame difference was 1.15 and the maximum was 2.11.

All twelve production takes map to sequences in the private 100 file native archive. The archive includes preview sequences. Its inventory and member reads were checked. Reopening this final map in a fresh licensed editor remains untested. The largest limits to realism are periodic ripples, repeated rock profiles and foam that follows a mask rather than a fluid simulation. Treat this as a cinematic study. A blind photographic acceptance test remains open.

The private handoff retains the SHA-256 inventories for sources, staged assets and masters. The local snapshot verified 6,584 files across the studio. A separate inventory comparison checked 232 files for this production. The snapshot shares its host with the originals. The audit flagged scratch usage and low free space.
