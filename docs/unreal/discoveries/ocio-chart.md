# Check the linear chart through OpenColorIO

Use the [fixed exposure EXR chart](linear-exr.md) with its original linear Rec.709 RGB values. The controller checks the EXR header at render time. This offline test assumes that source colour space and measures the chart pixels. Set --ev to the compensation used during the render. The checker scales the expected values only.

```sh
uv run --with opencolorio==2.6.0 python -m unittest discover -s tests/python -p test_unreal_ocio.py
uv run --with opencolorio==2.6.0 --with OpenEXR==3.5.5 examples/unreal-studio/check_ocio.py path/to/shot_0020.exr --ev 0
```

The pinned CPU processor uses cg-config-v5.0.0_aces-v2.1_ocio-v2.6, Linear Rec.709 (sRGB) input and sRGB - Display. Preserve scene-linear values above one. The two views serve different purposes.

* Un-tone-mapped checks the transfer function against the piecewise sRGB equation on ideal patches. Allow 0.00005 absolute error for processor arithmetic.
* ACES 2.0 - SDR 100 nits (Rec.709) maps both ideal values and observed linear patch medians. Keep the existing linear tolerances and require the largest display channel error to stay within 1/255 before quantisation. The test also checks monotonic neutral highlights and fixed reference samples at 0.18 and 8.

## Local trial

All 90 patch checks passed on nine corrected Mac Metal frames at minus one, zero and plus one stop. Maximum control error was 0.0000141. Maximum display error was 0.00310. The three early frames with residual camera colour adjustments failed red and green. Their largest display error reached 0.167. Testing only middle grey would have missed the problem.

Three interior frames viewed at zero, one and two extra stops showed how strongly the choice affects the actor against a dark background. Apply creative exposure before the view and keep it separate from chart compensation. The source EXRs stayed unchanged.

The ACES comparison exercises the same processor on both sides. It tests agreement with the expected chart under that view. It cannot independently establish ACES conformance, monitor calibration, encoded video playback or agreement with another machine.

## Check the viewing copy

The first five-second H.264 encode passed silent QC but ffprobe reported unknown transfer and primaries. For the sRGB view I used limited-range YUV with a BT.709 matrix and set the H.264 metadata explicitly during a stream copy. Use this only for pixels that have already received that display transform. A metadata change does not convert colour.

```sh
ffmpeg -i review.mp4 -c copy -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1 -colorspace bt709 -color_trc iec61966-2-1 -color_primaries bt709 tagged.mp4
ffprobe -v error -show_entries stream=color_space,color_transfer,color_primaries,color_range,nb_frames -of compact tagged.mp4
```

The corrected stream reported BT.709 primaries and matrix, IEC 61966-2-1 transfer, limited range and 150 frames. At 12 sampled frames the largest frame mean absolute RGB difference from the pre-encode display pixels was 1.02 on a 0 to 255 scale. This is a local decoder check. Keep the source EXRs for further editing.
