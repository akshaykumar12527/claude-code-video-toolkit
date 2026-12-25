# Where Beacon looks during the reach

The [step movie comparison](managed-step.md#compare-rendered-motion) checks the timing of the hand and feet. It would miss a blink on the wrong frame. Run the face check separately on the two original step readings without speech. Keep source.json from the Blender export and both 960 by 540 movies, named prompt.mp4 and pause.mp4.

```sh
uv run python -m unittest discover -s tests/python -p test_unreal_step_face.py
uv run examples/unreal-studio/check_step_face.py "$SOURCE/source.json" "$MOVIES"
```

## Assumptions

This fixture uses the step.json camera at (−270, 42, 63) cm, looking at (0, 42, 51), with a 28 mm lens and 23.76 mm sensor width. Swap the Blender X and Y coordinates. Use the horizontal direction from Head to Eyes, advance one centimetre to the eye panel centres and offset nine centimetres to either side. Use the same forward offset from Smile. A different rig, camera, crop or colour treatment requires new measurements.

Find the bright eye centres inside small windows around the projected points. Require under three pixels of error on each eye. Both eye areas must reach their minimum at frame 66 below 30 percent of their respective medians. Only frames 65 to 67 may drop below that threshold. Measure the height of the orange mouth. It must reach 15 pixels during the entire 20-frame hold and stay below that outside a five-frame handle on each side. This checks expression over the hold. A mouth-only shift of a few frames can fit inside the handles.

## Local result

The Mac movies matched both eyes within 1.59 pixels across 300 frames. Both blinks reached their minimum at 66. The mouth reached the threshold at frames 89 through 114 in the prompt take and 101 through 126 in the delayed take. Both contrast-adjusted controls passed. Shifting the movies one frame moved the minimum to 65 or 67. Swapped readings lost an eye at frame 123 as the head returned at different times. The frozen control lost an eye at frame nine.

The head turns 30 degrees towards the sensor. At first contact the forward direction from the source eye joint is still 74.1 degrees away from the centre of the near sensor face. The eye panels have no pupils. A pass establishes agreement with the authored turn and expression in this framing. It cannot establish that the character looks directly at the sensor. For a precise gaze, author a separate performance and check that the head turn keeps both the face and target readable. Preserve the reference for cross-host comparison.
