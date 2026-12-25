# A recorded walk on a fitted character

23 December 2026. Blender 5.3 on a laptop. No GPU rental for the walk itself, which was later [rendered in Unreal](#in-unreal).

Played at full speed, the walk in [the cloaked walker](../../unreal/discoveries/cloaked-walker.md) looked stunted.
Every check on it had passed: the feet were planted, nothing jumped, the bones matched. None of them asked whether the
walk was a natural one. Measured the same way as a recorded person, the fault was plain.

| Measured on the skeleton | Our walk verb, as filmed | Recorded walk on the same body |
|--------------------------|--------------------------|--------------------------------|
| Steps a second | 3.0 | 1.7 |
| Speed, on a 0.66 m leg | 1.49 m/s | 0.74 m/s |
| Straightest the knee gets | bent 24 degrees | straight |
| Hips rise and fall, share of the leg | 10% | 5% |
| Arm swing | 46 degrees | 21 to 24 degrees |

Side by side at full and half speed, the recording was the clear choice.

## Why the walk verb scurried

The shot gave `walk` 230 frames. It ended in a turn of more than 30 degrees, and a turn took a fixed 30% of the time,
69 frames for two steps. The walk had to fit in the rest. The character then stood turning slowly at the end.

A right angle turn now takes a second and a half at most. The first cap was half that. It passed the new test, but two
older tests that walk a character with a cup failed: the quick spin threw a hand 4 cm into the body. A shot that was
already fine keeps its timing with the longer cap. Each entry of `walks` in `checks.json` also has `steps_s`, the
usual steps a second of the walk itself, leaving out its turns. A stroll is 1.4 to 2. Near 3 it is a scurry. The bent
knee is not fixed: the verb keeps the knee soft all through a step, so use a recording when the legs are in view and
the walk has to pass for a person's.

## The recording

[100STYLE](https://zenodo.org/records/8127870) by Ian Mason is CC BY 4.0, so it can go in a published film with a
credit. The zip is 1.5 GB, but the server answers range requests, so Python's `zipfile` over a small reader fetched
the single 5.5 MB walk needed. Its terms were read on the Zenodo record. The CMU library's site did not answer, so its
terms were not checked. LaFAN1 is licensed for non-commercial use without derivatives, which rules it out here.

The room was about 3 by 4 metres. The actor walks in circles, and
the straight stretches found were four seconds at most.
`lib/blender/recorded_walk.py` makes a long walk out of it:

1. `read_bvh` reads the joints into metres with Z up, facing -Y.
2. `strides` cuts the clip at each forward reach of one foot, keeps the straightest and takes the steady bend out.
   Nine of 78 strides were used, so no two steps repeat.
3. `join` lays them end to end. The difference at each join fades out over 30 frames, half a second at 60 fps.
4. `fit` scales the path by the leg, and the timing by its square root. Shorter legs step sooner.
5. `plant` holds the ball of each planted foot in place, rests the lowest point of the shoe on the floor and lifts the
   other foot clear. The foot still turns, so its heel and toe slide a little as it rolls.

It needs numpy only. Turning the character's own bones by the result was done in a private script: the pelvis, chest
and head drive the rig's controls, the feet drive its leg IK, and the arms are turned directly by the direction of
each recorded bone. `ground.settle` then puts the walk on uneven ground.

## What went wrong, and the fix

- **The toe scraped on every step.** A guessed outline of the shoe left the swinging foot sliding along the ground at
  up to 112 mm a frame. Reading the sole from the mesh, and asking for 3 cm of clearance, brought the worst to 18 mm.
- **The head hung.** The actor looked at the floor, 22 degrees down. Take the average pitch out and put back what the
  scene wants. The nods between steps stay.
- **An invented stop would have shown.** The same actor's transition clip has a real one: the left foot plants ahead
  and the right comes to rest on its toes. Look for a moment when the hips are nearly still and one foot is flat.
- **A stop beside a thing needs no turn.** Turning the whole body to face what a hand will touch cost two more steps.
  Stopping a little sooner put it within reach with the chest turned 20 degrees.

## Results

| Check | Measured |
|-------|----------|
| Sole on the ground | median slide 0.6 mm a frame, 9.7 mm at the 95th percentile, 20 mm at worst as the foot rolls onto its toe |
| Deepest the shoe goes into the ground | 14 mm, against 15 mm before |
| Sharpest change in a joint's motion, 99th percentile | 16 mm, against 69 mm before |
| Cloak, same settings, frames where cloth is inside the body | 3 of 357, against 112 |
| Build of the walk | 7 to 10 s |
| Cloth simulation | 85 s |

The cloak behaved far better. The pace, the stop, the start and the turn all changed together, so this does not show
which of them did it.

## In Unreal

The same day the walk replaced the old one in the [oak wood](../../unreal/discoveries/cloaked-walker.md), same camera and
light, ten seconds in 4K. Unreal Engine 5.9.0 build 61469031 on one Runpod Secure RTX 4090.

| Check | Measured | The first walk |
|-------|----------|----------------|
| Bones, Blender against the clip inside Unreal, three frames | within 0.01 cm | the same |
| Cloak on 703 bones against its simulation, average | 4.7 mm | 6.0 mm, with an older fit |
| Body faces the camera could see through the cloak, deleted | 207 | 5,058 |
| Rental, start to deletion | 1,665 s, estimated USD 0.42 | 2,922 s, estimated USD 0.74 |
| Worker ready | 785 s | 832 s |
| Scene build | 280 s | 481 s |

This rental was one build, four stills, one HD pass and one 4K pass. The first also tuned materials and repeated its 4K
pass. A faster start and build account for another 248 s of the difference.

- **Find what hides the feet before renting.** A fallen log in the foreground covered them from two seconds to seven.
  Rays from the shot's camera to each foot, against the real meshes every fifth frame, named the log and nothing else.
  Every nearer place for it cut across the tall stone in a still, so it went out of frame. A number finds the
  obstacle, a picture chooses where it goes.
- **Open the archive before uploading it.** The scene script packed the body under one name and the import script
  asked for another. Listing the archive next to the import code caught it at no cost.
- **An HD pass does not clear the light in the 4K pass.** The leaves did not move the same way in both. In the 4K
  the brightness of the upper left dropped by a quarter in half a second as a gap in the leaves closed. The HD pass had
  no such change there. It looks like leaves crossing the sun, so it stayed.
  A second 4K pass on another rental, with the same settings, dipped on the same three frames, so for this shot the
  4K light repeated. Why the HD pass differed was not looked into. Run the frame-to-frame check on the
  final file as well, and look at what moved before calling it a fault.
- **A refused rental can be tried again, once it is known to be refused.** Seconds after a successful
  quote, the first request returned HTTP 400. The receipt read rejected with nothing reserved and the account listed no machines, and the
  next try worked. The cause was not confirmed. Never retry a request whose outcome is unknown.

The cloak in that render hung flat once the figure stopped. [Folds that stay](../cloth.md#folds-that-stay-when-the-figure-stops)
has the fix, rendered in a second rental: 2,242 s, estimated USD 0.57. The worker took 1,125 s to be ready and the scene
470 s to build, against 785 s and 280 s hours earlier, for the same scene. Leave room for that when setting a limit.

## Not done


- A slower walk covers less ground in the same shot, so the start has to move closer, and anything in the foreground
  hides the legs for longer. Look at the new pace through the shot's own camera.
- The toes do not bend. The recording has no toe motion worth using and the rig has one foot bone.
- One character and one style of walk. Stairs, turns and a carried load have not been tried.
