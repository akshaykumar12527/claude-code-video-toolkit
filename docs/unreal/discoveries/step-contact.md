# Four steps and a touch

15 December 2026. Local Mac test on Blender 5.3.0 and Unreal 5.9.0 build 61469031 with Metal. Based on 2e8d015 and the [stationary wave](beacon.md). The question was whether root displacement, foot placement and a timed touch survive skeletal import.

## Reproduce

Use the [Beacon workflow](../../../examples/unreal-studio/README.md#compare-two-beacon-performances) in a new private project. For this variant append --step after the output directory in the Blender command. Use examples/unreal-studio/step.json for the stage. Preserve the load response as stage.json in the export directory. Cast the generated FBX, save the map and sample the action with the editor still running.

```sh
uv run tools/unreal_controller.py --project "$PROJECT" sample > "$P/imported.json"
uv run examples/unreal-studio/check_step.py "$P"
```

Generate both locked readings and render the returned sequences locally. Check feet at frames 18, 35, 50 and 66. Compare the hand at 94, 106 and 118. Save output separately. The managed wave command defaults to the original joint list and stage. The later [managed step trial](managed-step.md#mac-and-linux-comparison) used the step option to repeat this comparison on Linux.

## Measurements and limits

The first render put the moving boot across a hanging hand in projection. Raising both arms for balance separated the silhouettes. A marker on the revised right hand coincided with the furthest wrist mesh vertex during the hold. The sensor is an axis-aligned cube with its near face at Y 103.55054 cm. Its transform and the performer yaw must match the test stage.

The clip owns all 42 cm of lateral travel. Four alternating steps move each foot twice. The short mechanical legs extend to accommodate stride length. One foot stays down throughout. An earlier endpoint test found a positive residual around 1e-31 cm from sine interpolation. The source now keys zero lift explicitly outside swing intervals.

The local editor sampled the compressed animation at 300 source frames. Component-space bone translations were transformed through the actor into stage space. In this import the Blender X and Y coordinates exchanged places. The largest distance from the five matched source markers was 0.0112 cm at the left foot. The palm marker stayed within 0.001 cm of the sensor plane across the two 20-frame holds at frames 92 through 111 and 104 through 123 in their respective readings. Both draft movies passed timing and silent QC.

The checker allows 0.15 cm joint error, 0.1 cm target and foot error and 0.001 cm source penetration. This samples authored motion at frame times. It does not evaluate physics, intermediate subframes, the full skinned surface in Unreal or independent Sequencer overrides. Inspect rendered poses in addition to the bone check. See [interchange goals](../interchange.md) for further tests.
