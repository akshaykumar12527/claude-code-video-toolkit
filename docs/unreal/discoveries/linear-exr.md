# A fixed exposure chart for EXR

> **Update.** The same chart has since passed all 90 patch checks on Linux in the [private reference](runpod-reference.md) and on a [second host](second-host.md).

Local trial on macOS, Metal, UE 5.9.0 build 61469031, 15 December 2026. Based on [HD review](hd-review.md) at 288a639. The goal was to preserve linear RGB above reference white through an editable sequence and detect hidden changes in the colour pipeline.

## Before opening an editor

Run the offline half-float round trip and negative controls. The optional OpenEXR package can be isolated with uv.

```sh
uv run --with OpenEXR==3.5.5 python -m unittest discover -s tests/python -p test_unreal_linear.py
```

A synthetic FFmpeg encode and decode through planar float RGB clipped both 2 and 4 to about 1 on this machine. That round trip did not isolate which step clipped. The OpenEXR Python round trip preserved those values. Test actual float data before relying on a preview.

## Local reproduction

Use a new empty private project and the [local supervisor](../../../examples/unreal-studio/README.md#start-a-private-stage). In a second terminal generate a scene and run the project check. Pick the Arc name from the returned sequence and replace the example name below.

```sh
uv run examples/unreal-studio/check_linear.py > scratch/linear-chart.json
uv run tools/qc.py --project scratch/linear-stage
uv run tools/unreal_controller.py --project scratch/linear-stage load scratch/linear-chart.json
uv run tools/unreal_controller.py --project scratch/linear-stage save
uv run tools/unreal_controller.py --project scratch/linear-stage sequence --degrees 0
uv run --with OpenEXR==3.5.5 tools/unreal_controller.py --project scratch/linear-stage render Arc_0123456789 --profile exr --bounds 20 23
```

Use the directory from the render result. Run `uv run --with OpenEXR==3.5.5 examples/unreal-studio/check_linear.py path/to/shot_0020.exr` for each output. Repeat the load, save, sequence, render and measurement with --ev -1 and --ev 1 on both the generator and checker. Stop the supervisor with `uv run tools/unreal_controller.py --project scratch/linear-stage stop --wait`.

The camera field exposure_bias enables manual metering, disables physical camera exposure and sets compensation in stops. It also disables bloom, vignette, gamut expansion, blue correction and the tone curve for this camera. Remove the field and reload to return to default post processing. Save after each change. Keep calibration separate from the look of a review movie.

## What failed and what passed

The first analysis assumed a wider sensor. The file reported 23.76 mm width and 50 mm focal length, so the outside samples fell on adjacent patches. Correcting coordinates left two failures. With only the queue tone curve disabled, pure green measured roughly (−0.246, 1.066, −0.066). Disabling the remaining camera colour adjustments together fixed the measured shift. The test did not isolate their individual contributions.

The checker compares medians over 31 by 31 pixel squares against ten known emissive patches multiplied by two to the power of the exposure bias. Each channel must pass an absolute tolerance of 0.002 plus 2 percent of the target magnitude. On the second run all 90 patch checks passed over three frames each at −1, 0 and +1 stop. Middle grey measured 0.0903, 0.1802 and 0.3606. The brightest patch at +1 measured 8.0156 against a target of 8.

The exr profile uses 1920 by 1080 deferred output, four spatial samples, one temporal sample and half-float RGB. The controller checks channel shape, finite values, Rec.709 primaries, D65 white, frame numbers and 30 fps metadata. Bounds are zero-based with an exclusive stop and retain original numbering. No movie is made implicitly. The EXRs need an explicit view transform for display.

This tests an internal emissive chart on a single system. It cannot certify a monitor, an OCIO configuration, physical light transport or another host. See [Epic's render settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/cinematic-rendering-image-quality-settings-in-unreal-engine) and the [OpenEXR Python interface](https://openexr.com/en/latest/python.html).

## Interior edit

Five ranges from a fresh cast restore returned 186 frames including handles. Total queue time was 86.98 seconds. A 150-frame edit copied the selected files unchanged. All selected frame headers matched the edit clock. Each frame contained at least one RGB channel value above 1 and the sequence peak was 10.258. A separate display preview passed silent QC. Keep the raw sequence alongside the exact display transform and a labelled contact sheet. Disabling colour adjustments changes the appearance compared with the HD preview.
