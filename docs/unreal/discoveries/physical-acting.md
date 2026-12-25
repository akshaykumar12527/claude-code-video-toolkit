# A moving support in Sequencer

## Test both contacts

A heavy object can be a support and a load at the same time. Test its top and underside independently. In one 30 second take a character's feet stayed on top while another character reached underneath. The first reach went straight through the lifting bar. The first attempted correction put the wrist beyond the combined length of the upper arm and forearm. Slowing the horizontal reach until the wrist rose enough brought the target back inside the reachable circle.

For a rigid two link arm with equal lengths, take half the bend between the two link directions as `acos(distance / (2 * length))`. Subtract that from the direction of the target for the first link and add it for the second. These are absolute directions. For this bend direction the second joint rotates by twice the half bend relative to the first. Reject unreachable targets before solving. Keep one elbow bend direction through the shot. Counterrotate the wrist so the supporting face stays level. Account for the distance from the wrist pivot to that face.

1. Select the sole vertices and a point on the hand pad. Transform them with the current pose and inverse bind matrix. Measure gaps relative to the moving object's faces. A signed gap may be positive during the approach. Check both the gap and the lateral footprint during the hold.
2. Check both sides of each release. Test at fractional frames, including near the transition between free and constrained motion. Plant a slip between whole frames to verify the check rejects it. A fast movement can still escape a sampled check.
3. Reimport the exported file in a fresh process. Match the rate, unit scale and start frame before comparing. Blender 5.3.0 with a one frame import offset placed an action on frames 2 through 902. An offset of zero restored frames 1 through 901. The end key follows the last of the 900 picture frames.
4. In this example the largest position difference among eight joint origins over 900 frames was under 0.028 cm. The source and reimport passed 3,597 quarter frame samples each with a 0.04 cm tolerance on held marker positions. Each rejected four planted 0.3 cm errors. These are measurements on one rigid cast. Review the engine import and rendered contact separately. Check nearby parts for [surface overlap](character-finishes.md) too.

## Read the native sequence observations

For a shot made with a clip offset, read `motion.features` in the managed dialogue result. The editor records observations after saving the level sequence and before any movie render overrides. The camera has a transform track with keyed positions and rotations. The cast has a skeletal animation track with the action offset converted to Sequencer ticks.

- `bindings` counts sequence bindings. Inspect the clip offset and camera records separately.
- `control_rigs` counts rigs returned by the Control Rig Sequencer library for this sequence. A baked animation can play with zero rigs attached.
- `niagara_systems_indexed` counts Niagara system assets in the registry at query time. A count does not establish that a system suits the shot or emits particles. The field stays null during an asset scan.
- `settings` records integer console queries for global illumination, reflections, mesh distance fields and Lumen switches. A zero can be ambiguous if the engine does not recognise the variable. The switches alone cannot prove which lighting path the movie used. Check renderer output before crediting a feature.

A failed query yields null. The observations leave the shot settings unchanged. For reproduction keep the stage, cast digest, selected ranges, resulting videos and controller receipts together.

## Linux trial

Nine shots on a disposable Unreal 5.9 Linux worker (build 61469031) reported two bindings and zero Control Rigs per sequence. Each query saw 19 Niagara systems. The count describes that worker's registry. The weather in this trial came from animated geometry. No Niagara emitter ran as part of the design.

The global illumination method returned 0, the reflection method 2 and mesh distance field generation 0. Both Lumen allow switches returned 1. We kept the authored lights and made no claim about Lumen quality. For a separate trial check [Epic's tracing requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine) and capture the active tracing path before comparing matched shots.

Adding telescopic legs exposed a new failure. At frame 168.5 a sole penetrated the support by 0.051 cm. Parent and child location curves eased independently even though the integer poses agreed. Linear interpolation of the sampled locations kept the counter motion aligned. Reducing the FBX simplification factor from 0.18 to 0.02 in the same revision brought the maximum position difference across the eight tracked joints below 0.003 cm. The two changes were tested together.
