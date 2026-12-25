# A moment of doubt

15 December 2026. Beacon follows the sensor with both eyes. In the second take the character looks back into the lens before reaching. The audience sees the decision in the pause. The original [step](step-contact.md) turned the head but left a horizontal offset of 74.1 degrees. The [Blender exchange](../../blender/discoveries/speech-cues.md) also separates the turn from the reaction.

## Reproduce locally

Use Blender 5.3.0 and a new [private Stage](../../../examples/unreal-studio/README.md#start-a-private-stage). These results used Unreal 5.9.0 build 61469031 on Mac Metal. Start the updated controller with the same project path in a separate terminal. Keep the two original step movies as controls.

```sh
P=scratch/focus-source
PROJECT=scratch/focus-stage
mkdir "$P"
"$BLENDER" --background --factory-startup --python-exit-code 1 \
  --python examples/unreal-studio/performer.py -- "$P" --step --focus
cp "$P/Beacon.fbx" "$PROJECT/"
uv run tools/unreal_controller.py --project "$PROJECT" load "$P/set.json" > "$P/stage.json"
uv run tools/unreal_controller.py --project "$PROJECT" cast > "$P/cast.json"
uv run tools/unreal_controller.py --project "$PROJECT" save
uv run tools/unreal_controller.py --project "$PROJECT" sample --focus > "$P/imported.json"
uv run examples/unreal-studio/check_focus.py "$P"
uv run tools/unreal_controller.py --project "$PROJECT" sequence --reading prompt
uv run tools/unreal_controller.py --project "$PROJECT" sequence --reading pause
```

Check each sequence has zero camera travel and the same camera as the set. Follow the [render and QC procedure](../../../examples/unreal-studio/README.md#start-a-private-stage) for both Arc names with --profile hd. Stop the project with stop --wait. Preserve the source, import, stage and sequence records together. This local rig has twenty joints. The managed step command expects the earlier rig.

## Look at the light, then at us

Each dark pupil sits on the axis from its eye to a child marker 10 cm away. Blink scale acts across the axis. The first shot cropped the antenna and the free head turn left the pupils looking past the audience. The revised 30 mm camera at (-264, 100, 64) cm keeps both feet and the antenna visible. The second version solves a separate three dimensional direction from each eye to the lens or a point at (-6, 103.55054, 56) cm on the near face of the sensor.

| Frames at 30 fps | Direct | Look back |
|---|---|---|
| 0 to 3 | Lens | Lens |
| 19 to 63 | Sensor | Sensor |
| 66 | Blink | Blink |
| 74 to 77 | Sensor | Lens |
| 83 to 111 | Sensor | Sensor |
| Palm hold | 92 to 111 | 104 to 123 |

The checker measures both forward rays from frame 19 through 63, then 70 through 113 or 83 through 125 for the sensor. It checks the lens on the opening, the second reading's glance and the returns from 130 or 142 through 149. Transitions and the blink are outside the fixation windows. Each eye passed the 0.1 degree limit at 1,388 sensor samples and 285 lens samples. Maximum angular errors were 0.042 degrees or less at the sensor and 0.043 at the camera. The perpendicular misses stayed below 0.050 cm and 0.20 cm respectively. Both native HD renders passed silent QC and all 150 timestamps. Inspect frame 75 for the change in intent and 108 for the shared pose. The rays measure rig aim. Visibility still requires picture review.

## Between frames

The editor evaluated the compressed action at 240 Hz from the first to last displayed key of each take. That gives 2,386 poses including 2,086 between keys. Exclude the reset between readings and the closing key. Compare the imported markers with the Blender source at all 300 displayed keys. Transform the 304 rigid wrist vertices through three imported basis markers at every sample. The first checker picked a single deepest point. Two corners tied within rounding error and the chosen corner could be 4 cm from the palm marker. Check every touching vertex against the face and confirm the marker coincides with a vertex at the plane.

The test uses a 0.0005 cm band for this build and fixture. Across 306 hold samples, signed separation ranged from about -0.000214 to +0.000118 cm. The closest free sample was 0.000948 cm away. The tiny negative value is measured penetration within tolerance. Check precision again on any new import.

Changing just frame 94.5 by 0.01 cm in either direction failed. Reversing a sight ray, losing the audience glance at 75.5, dropping a tick and exchanging the right eye tracks also failed. Run the offline controls with `uv run python -m unittest discover -s tests/python -p test_unreal_focus.py`. The measurements cover a rigid source hand driven by imported bones. They leave gaps between samples and do not test continuous collision, final GPU skinning, other characters, Sequencer overrides or a second host.
