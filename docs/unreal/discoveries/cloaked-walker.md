# A cloaked walker in the oak wood

> **Update, 23 December 2026.** The walk here was replaced by [a recorded walk](../../blender/discoveries/recorded-walk.md#in-unreal) and the cloak by one with [folds that stay](../../blender/cloth.md#folds-that-stay-when-the-figure-stops). Both rendered in Unreal. The method for bringing them across is unchanged.

22 December 2026. Unreal Engine 5.9.0 build 61469031 on Linux Vulkan, one Runpod Secure RTX 4090, Blender 5.3.

The aim was a soft character with a cloth cloak, acted in Blender and rendered in Unreal. A hooded man walks away
from the camera through the [oak wood](oak-wood.md), stops at a standing stone and rests his hand on it: ten
seconds, 300 frames at 3840 by 2160. The trees' licence covers rendered pictures. The tree
and character files stay out of the repo.

## What carried over

| Check | Measured |
|-------|----------|
| Bones, Blender against the clip inside Unreal | within 0.01 cm on three frames, for the body and the cloak |
| Body skin, FBX read back against Blender | 5 mm average, 48 mm at the 99th percentile. Part is deliberate, where clothes were pushed in under the cloak |
| Cloak on 703 bones against its simulation | 6.0 mm average, 24 mm at the 99th percentile |
| Planted feet | median slip 0.0 mm a frame, with one jump of up to 45 mm as each step lands or lifts |
| Hand on the stone | the nearest point stays within 2 mm of the surface |
| Files | body 7 MB, cloak 23 MB |

## A simulated cloak without a cache importer

Unreal can play a point cache, but it needs its own plugin and importer. `lib/blender/skin_cloth.py` turns the
simulation into a skinned mesh instead: a grid of bones over the cloth, each moved to fit the sheet on every frame,
with up to six bones to a vertex. It returns the weights and the motion. For this shot a separate private script
built the armature from them, keyed it and exported an ordinary skeletal FBX.

| Bones | Average error | 99th percentile | Time to fit |
|-------|---------------|-----------------|-------------|
| 253 | 10.1 mm | 36 mm | 14 s |
| 703 | 6.4 mm | 25 mm | 13 s |
| 1,595 | 3.4 mm | 15 mm | 21 s |
| 2,886 | 1.6 mm | 8 mm | 27 s |

This was for a cloak of 6,270 points over 300 frames, with the four fits running side by side on a laptop.
The shot itself used an earlier, slower version of the same fit, which is why its error above is slightly lower. Below about 700 bones the folds went soft. The shot used 703:
at 1,595 the brooch, which rides one point of the cloth, came off the shoulder and more of the clothes showed
through. Look at the cloth as well as the number. A later cloak with [gathers](../../blender/cloth.md#folds-that-stay-when-the-figure-stops)
ran in Unreal on 1,595 bones with no trouble, 2.2 mm off its simulation on average, from a 48 MB file. Its brooch stayed on
and fewer body faces showed through than before.

## What went wrong, and the fix

1. **Black bands along the folds.** They looked like shadow. Changing the shading model did nothing, and neither did
   rebuilding the stored normals. The engine bends the stored normals with the bones, and in a tight fold they end up
   facing away. Blender works them out again from the bent shape, so no preview showed it. `SURFACE_NORMAL` in
   `lib/unreal_studio/skinned.py` takes the normal from the surface inside the material. The engine's own
   `r.SkinCache.RecomputeTangents` had no effect here: `r.SkinCache.CompileShaders` was 0 in this project.
2. **The character jumped to the start on the last frame.** A clip of 300 keys spans 299 frames, so a 300 frame
   section wraps. The first 4K pass was lost to it. `hold_rate` in the same file gives the play rate that stops it.
   A frame-to-frame difference over the cheap HD pass finds this at once: 12.2 on that frame against 5.7 for the
   next highest. Read that result before starting the 4K pass, not during it.
3. **Clothes showing through at the collar.** The body and the cloak bend by different bones, so a gap that is clean
   in the simulation can close. Pushing the clothes in was not enough. Deleting the body faces that the shot's camera
   could see just in front of the cloth removed the rest, and drawing the body from both sides closed the pinholes
   that left. This suits one camera only.
4. **A pale line down a deep fold.** Seen a day later, on the cloak with gathers. The steep side of a crease caught the
   sky at a glancing angle. The wool had a specular of 0.15 and a roughness of 0.94. Setting them to 0 and 1 removed the
   line, and the colour came out richer. Check cloth in a 4K still, zoomed in, before the full pass.
5. **Bone names change.** Unreal turns `foot.L` into `foot_L`. Asking for the old name returns zeros, not an error.
6. **The preview hid the ground.** The walk was planted on a flat floor. `lib/blender/ground.py` settles the feet and
   body onto uneven ground after the walk and before a hand is solved onto anything.
7. **The opening of the cloak belongs over the reaching arm.** With the opening at the front, the arm dragged the
   whole cloth. Turned 80 degrees toward that shoulder, the arm came out cleanly.

## Time and cost

| Step | Measured |
|------|----------|
| Rental, start to deletion | 2,922 s, estimated USD 0.74. The bill had not been reconciled when this was written |
| Worker ready | 832 s, more than a quarter of the rental |
| Scene build with a cold cache | 481 s, against 46 s for the wood alone the day before |
| Change to a material or the character, then a 4K still | about 25 s |
| All 300 frames in HD, 4 samples | 51 s to render, 94 s with the encode and transfer |
| All 300 frames at 4K, 8 samples | about 216 s to render, 6 minutes with the encode and transfer |
| Graphics memory | 10 GB during the 4K pass |

One of the two approved sessions was used. The second 4K pass repeated the first to correct a single frame. The
native map, sequence and materials were saved this time, 462 MB without the licensed trees.

## Played at full speed

The walk read as stunted. It took 3 steps a second on knees that never straightened, and no check looked at that.
[A recorded walk](../../blender/discoveries/recorded-walk.md) has the cause, the fix, a replacement from motion
capture and how that one rendered here.

## Not done

- No cloth simulation ran in Unreal. The cloak is baked and cannot react to a change of performance there.
- The face does not act, and the eyes and mouth pieces were left out. A closer shot needs them.
- The skin and wool are simple materials. The wool has no fibre at its edges.
- One character, one cloak and one camera. A crowd or a turn to camera has not been tried.
