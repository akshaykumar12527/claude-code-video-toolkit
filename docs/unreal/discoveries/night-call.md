# A lighting cue across matched shots

15 December 2026. Local trial on macOS, UE 5.9.0 build 61469031, Metal. Follows the [Beacon test](beacon.md) at 7c867a3 with the primitive surfaces added here. The question was whether a single performance could survive set changes, camera cuts and a fresh restore.

## Build a set

The optional surface field accepts walnut, birch, ivory, ink, marine, poppy, ochre or jade for base colour. Use moon, signal or bulb for emission. Only cube, cylinder and sphere accept the field. Omit it for the original material. A small display bar can be specified as follows.

```json
{"Bar":{"type":"cube","position":[-45,87,52],"scale":[0.01,0.03,0.28],"surface":"signal"}}
```

Add the bar to a complete stage. Use a separate point light for spill. The initial local preview with intensity 12 washed out the expression and hid several bars. Reducing the spill to 1.3 and reducing the other lights restored separation. Check a lit and unlit pair with the same lens before queuing the movie. These numbers depend on distances and exposure. Saved materials are reused by name. A changed palette needs a fresh project or a versioned material name.

## Rebuild the edit

Restore the cast snapshot. For each setup load a complete stage, save, run sequence --reading pause, then render the returned sequence. Keep each stage description with its own camera, light state and frame range. A sequence alone cannot restore the shared map after the next load. Preserve the cast snapshot separately from the mutable project.

Use absolute source frame numbers throughout. Compare a wide view, a display insert and a reaction close-up against the same animation clock. For the reaction test cut from dark wide to lit wide at frame 14, close at 19, medium at 54 and lit wide at 116. The blink at 23 stays in the close-up. The cue switches between two renders. This does not test animated lights or temporal history through the switch.

For an editorial copy convert full-range RGB PNGs to limited-range BT.709 YUV with an explicit matrix and tags. Decode and inspect frame count, timestamps, channel differences and the cut boundaries. Preserve PNGs for editing. This checks encoding drift in a draft. It does not establish a display transform, calibrated grade or production preset.

See [Movie Render Queue](https://dev.epicgames.com/documentation/en-us/unreal-engine/movie-render-pipeline-in-unreal-engine) and [FFmpeg scale options](https://ffmpeg.org/ffmpeg-filters.html#scale).

## Local result

Five 150-frame setups produced three silent edits at 960 × 540 and 30 fps. A second editor restored the cast into a different project and rendered the four setups required by the reaction edit. Across all decoded frames mean SSIM was 0.996741 and the minimum was 0.995106 at frame 30. The two files differed in digest. The first edit averaged absolute channel errors of 1.95 red, 0.98 green and 2.37 blue on an eight-bit scale against its source frames.

The initial FFmpeg command left primaries and transfer unknown despite output flags. Setting the H.264 bitstream fields with h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1 and probing again confirmed limited range and all three BT.709 tags. Inspect actual decoded metadata before delivery. This is one local reproduction. Check the same cuts against a separately measured final preset before using these observations for finished work.
