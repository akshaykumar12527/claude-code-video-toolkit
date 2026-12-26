# Pick up, carry and set down

**Observed in Blender 5.3.0 on macOS, 21 December 2026.** A ten second shot at 24 fps. Mara, the invented
fitted character, takes a mug off one stand, walks 1.8 m and sets it on another. Everything ran on a laptop.
Run it with the [walkthrough](../../../examples/blender-studio/README.md#carry-a-mug-between-two-stands).
The checks are in [carry_check.py](../../../lib/blender/carry_check.py).

## Ask four separate questions

One number cannot tell a good hold from a bad one. Each of these passed while another failed.

| Question | Measured by | What it missed alone |
| --- | --- | --- |
| Does the prop move in the hand? | Wrist and every digit vertex in the prop's own space | A finger 5.1 mm inside the handle, perfectly steady for 147 frames |
| Do surfaces cross? | Face overlap of the whole hand, including the web, with body, handle, rim and stands | An open hand with the mug hanging off one fingertip |
| Is it gripped? | Digits whose bones pass through the handle's loop | Everything about where the skin is |
| Does it stand still when nobody holds it? | Movement and gap to the stand, and the jump at each handoff | Everything while it is held |

Two takes with a planted fault keep the checks honest. Each changes one thing in `carry.json`.

| Take | Change | Result over 240 frames |
| --- | --- | --- |
| `clean` | none | No failures. Largest slip under 0.01 mm |
| `slip` | The mug slides 12 mm down in the hand and back | Slip on 41 frames, 12.0 mm at worst. The moving handle also touches the fingers |
| `clip` | Ring finger without its correction | Hand in handle on all 147 held frames, 5.1 mm at worst. Slip stays under 0.1 mm |

## What went wrong on the way

1. **The mug stood at its destination from the first frame.** `put_down` gave the standing copy one resting
   place for the whole film. A kitchen mug goes back where it came from, so nothing showed it. The mug now keeps
   its first place and turn until the release. `mug_handoffs` reads the resting pose on each side of a switch.
2. **Breath moved the mug off the stand.** Breathing was keyed after the hand had been solved. The mug sank
   4.0 mm into the first stand and jumped 7.4 mm at the release. Key `breathe` before `take_up` and the solver
   allows for it. The pickup then matched to 0.001 mm and the release to 0.7 mm. The shot compiler still adds
   breath last. Check a standing pickup made from a spec for this.
3. **The hand came home through the stand.** The way back to the side falls and draws in together, which took
   the hand 103 mm into the stand. Raise the hand before it goes out over an edge, and draw it back before it
   drops. `route` in the example does both.
4. **The numbers passed and the hand looked open.** Two causes. The camera saw the back of the hand, so the
   curled fingers were hidden. Staging the walk the other way showed the palm side. The grip borrowed from the
   kitchen also held one finger in the loop. That is when the third question was added.
5. **The handle was too small for the fingers.** The kitchen mug's loop is about 30 mm deep inside. A search
   over 420 pairs of curls and 48 hand positions found two fingers through it only in isolated poses. A loop
   with a 55 mm radius gave more than 20 clear poses for each of two fingers. Change the prop before spending
   time on a pose that only works to the millimetre.

## Correct one pose quickly

Search on a single held frame. Digits do not depend on each other, and moving the hand is the same as moving
the prop the other way, so one evaluated hand answers for every position. Four processes took 7 seconds.
Pick a pose in the middle of a clear region. For the approach and the release, rebuild and sample only those
frames. All twelve variants with the hand moving aside within two frames of the release were clear. The
twelve slower ones all touched the handle on the first frame after it.

| Step on an Apple silicon laptop | Seconds |
| --- | ---: |
| Fit the character, once | 13.5 |
| Before and after stills of one correction, two takes at once | 8.3 |
| Build and check all 240 frames | 17 |
| Render 240 frames at 1280 by 720 in three processes | 72 |

Two builds gave the same digest over every row and the body report. That covers this machine and Blender version. It does
not claim identical pixels or another platform.

## Limits

Whole frames only. Use [denser samples at a switch](grasp-contact.md#one-full-size-mug-through-pickup-and-release)
before adding motion blur. The surfaces of a thing entirely inside another do not cross. The loop test follows
bones, so read it beside the crossings.

The curls, the stands and the reach belong to this body. The second public fit ran the same plan unchanged and
failed. He starts with a hand 39 mm inside the first stand, and his fingers cross the handle for the whole
hold. The checks carried over. The numbers did not. Search the grip and move the stands for each character.

The wrist of this fit shows
torn skin at the cuff in a close shot, and the free hand hangs with its fingers spread. The view check asks only
that the mug and the character are in frame with nothing in front. In this profile her mouth is mostly turned
away, and nothing here judges whether the face reads. The movement still needs a person to watch it at
playback speed.
