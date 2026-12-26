# The Borrowed Wind

> **Final charge.** The two workers posted USD 1.149953, which replaces the pending figures below.

19 December 2026. U15, toolkit base 07ebc18. An original natural history study follows a shearwater over the water, past the cliff and out over the headland. A single moving camera replaces the six separate compositions in [Súil](atlantic.md). The bird is an interpretation of the dark upper surface, light underside and narrow wings described by [The Wildlife Trusts](https://www.wildlifetrusts.org/wildlife-explorer/birds/seabirds/manx-shearwater) and the [Scottish Seabird Centre](https://www.seabird.org/wildlife/manx-shearwater). No live wildlife footage or broadcaster material was used.

## Production design

Fable proposed the subject, the pursuit and the move from surf to a sustained note. A later visual review did not complete. The Claude CLI reported a subscription issue on early attempts. Automatic approval review blocked sharing the revised private frames. Keep production files, prompts, clips and receipts private.

The private worker used the existing engine cache, two of the [previous CC0 scans](atlantic.md#preparing-the-coast) and [Qwantani Dusk 2](https://polyhaven.com/a/qwantani_dusk_2_puresky) under [Poly Haven's licence](https://polyhaven.com/license). The shore uses capped irregular rock columns with staggered horizontal beds. The scan meshes provide exposed faces and broken edges. Compare against an open scan stretched vertically, which exposed holes in U14. The first water study used a displaced grid, crest steepening, smaller moving normal detail and a broken foam mask. These are approximations.

The bird is a separate 3D render. A tapered body, curved airfoils, tail and overlapping feathers share a flight path. A software rasteriser resolves depth within the bird and projects it with the animated camera. A local compiler initially rejected the installed SDK target list. Selecting the compatible 26.5 SDK explicitly resolved linking. The finish also projects spray and adds haze. The mix pans the breakers past the listener, with a chord emerging on the climb.

## Making the joins

The 45 second camera path advances 7.8 metres per second on the world X axis. A single function of time determines translation, pitch, bank and yaw. Derive wave, cloud and grass time from camera X in centimetres divided by 780. This keeps those effects at the same phase when Movie Render Queue starts a fresh range. This shortcut requires constant forward velocity on X. A pause, reverse or retime would change the weather. Use a separate driven time parameter for such a path.

The editor rejected a 162 frame request because the shared Arc limit is 150. Keep that limit. Render ten ranges at 30 fps. For range index k, frame index j corresponds to global frame 135k + j − 7. Each range contains 150 frames. Discard the first seven and final eight outside the story. Combine the two samples of each shared frame with a smooth weight over the fifteen frame overlap. This protects the edit from differences in warmup history. It cannot repair a different camera or water phase. Compare corresponding samples before blending, then compare adjacent frame changes across each boundary with the local median.

The initial aerial views exposed parallel stripes in the ocean and a straight line of identical cliff sections. Add cross swell at different angles and wavelengths. Vary the cliff line and slope, lower the cap on near vertical faces and check the waterline from above. The second version exposed needles when a thin shelf scan was stretched across the tops. The next revision used the rock face scan on the caps and softened the horizon transition.

The Unreal source and the local bird pass share camera parameters. The first local pass inverted horizontal displacement on the grid. The final pass evaluates the same height field as the new water material. Aerodynamic forces, shadows on the sea and depth against the cliff remain approximations or omissions. Use the actual camera views to check the flight.

## Motion review

The first UHD range showed a flat strip cutting through wave troughs. A still near the middle of the range missed the most visible crossing. Stop scheduling new ranges before retrying. Keep rejected clips and their job records separate from the new batch so the local encoder cannot accept stale inputs. Move the far water plane from 0.55 metres below the datum to six metres below it. Force the first mesh detail level and disable Nanite on the 144 swell grids. Inspect affected frames 49 and 128 again, then reduce camera motion blur. Several settings changed together, so the exact contribution of each is unknown.

This change did not resolve all the defects. At water level, reference frame 100 of range 3 showed a hole. From the air, frame 26 of range 6 showed a straight line between patches. The corresponding frame differences at range joins were small. This is a useful counterexample to treating temporal checks as a visual pass. Inspect the middle of ranges and watch a complete move before considering a release.

## Replacing the grid

Remove the 144 swell patches. Use one horizontal plane at sea level. For each visible point, follow the view ray through the wave height field from the upper bound towards the trough. When the ray crosses the surface, bisect the interval to about six millimetres or stop at the iteration limit. Evaluate foam and reflected sky at that position. The search stops at 410 metres and falls back to a flat intersection. Recheck the two reference frames before rendering again.

This method changes the image within the plane. The depth buffer still sees a flat surface. Rocks can meet foam incorrectly and the sea cannot occlude objects above the plane. At grazing angles a long step can miss a narrow crest. The foam follows a mask and the spray follows timed particles. Neither is a fluid simulation.

Check the bird at every output time. The minimum vertical distance from the 1,868 vertices of the lead bird to the analytic swell over 1,350 frame centres was 0.265 metres. This check excludes shutter subsamples, the other birds, spray and the rocks. A flock test exposed another timing issue. Stagger the wing phase of each additional bird but project every bird with the camera at the same instant. Increase the lead bird from three to eleven shutter samples during rapid wingbeats. Move mist away from the face where a high view shows the projected cloud floating against the cliff.

## Production record

Both workers used RunPod Secure, a single RTX 4090, Linux Vulkan and the existing private Unreal 5.9.0 cache at build 61469031. Startup took 597 and 599 seconds. Each worker had an independent one hour stop. The first worker handled experiments and the first complete version. Confirm deletion before renting the next one. The second rebuilt the scene and rendered four proofs, followed by ten native UHD ranges with seven spatial samples. Encode each range on the worker at H.264 CRF 18 and verify size and digest locally while the next range renders. Preserve the native map before and after the batch. All ten production identifiers matched the fourteen retained sequences, including four previews. Reopening the archive in Unreal remains untested.

The low gap and aerial seam were absent in the replacement frames. The cliff foam still forms broad white patches. The bird can disappear against the darkest rocks and the movement follows an authored trajectory. The closing flock gives the lead bird a destination. Treat the result as an animated natural history opening. An independent judgement of photographic realism remains open.

The local lease clock measured 2614.719 and 1935.834 seconds. At USD 0.89 per hour plus approximately USD 0.02381 per hour for temporary disk the estimate is USD 1.155094. Confirmed both deletions by provider lookup and zero Pods. The first partial receipt was USD 0.212337 for 836.418 seconds. The second was pending. Hold USD 1.82762 against the USD 10 ceiling until final receipts arrive. The margin after both reservations is USD 8.17238. The estimate excludes existing shared storage, subscriptions and local work.

## Delivery checks

Time from production start to the UHD movie was 78 minutes 56 seconds and to the share copy was 80 minutes 5 seconds. These timings include the first version and rebuild. They exclude later verification and review. Grade and composite at 3840 × 2160. Derive HD from that master with Lanczos scaling. Use a two pass encode at 3150 kbps for the 1280 × 720 copy. Count bytes against the decimal upload limit. The result was 19,114,299 bytes.

Decode each file to the end. Each contained 1350 frames at 30 fps and 45 seconds of 48 kHz stereo AAC with identical audio payload hashes. Standalone QC passed for each delivery. For motion, reduce each image to 320 × 180 grayscale. Compare mean absolute frame change at each join to the median of 27 nearby changes. Across all formats the ratios ranged from 0.81 to 1.05. The largest change was frame 396, when a white crest passed below the camera. No consecutive reduced images matched exactly. These checks cannot identify all visual errors.

Run the [offline suite](offline-rendering.md) with the pinned OpenEXR and OpenColorIO packages. Of 248 tests, 246 passed. Two require a disposable live editor or GNU tar. Use the private project record to trace the production sources and receipts. The public toolkit alone cannot reproduce the film.
