# HD review of a matched interior

> **Update.** HD output has since been repeated on Linux in the [private reference](runpod-reference.md) and in a [second data centre](second-host.md).

15 December 2026. Local Mac Metal test, Unreal 5.9.0 build 61469031. Based on the [interior trial](night-call.md) at b0d2ec6. The aim was to change the sampling and resolution while retaining the approved camera cuts, action and cue.

## Before opening Unreal

Use check_edit from lib/unreal_studio/stage.py with a profile, ordered pairs of start frame and source name, and a dictionary of source descriptions keyed by name. A minimal HD example follows.

```python
take = dict(width=1920, height=1080, fps=30, first=0, stop=150)
check_edit("hd", [(0, "wide"), (19, "close")], {"wide": take, "close": take})
```

All sources cover the same timeline. The end is exclusive. Reject mismatched dimensions, rate or range, unordered cuts and unknown takes. This checks declarations only. Use arc_timing from tools/unreal_benchmark.py on each rendered movie, then check the observed sizes and frame counts against the plan. Test the final export separately.

## Queue settings

Restore a cast snapshot to a fresh project. Use the same lighting descriptions, camera targets and locked performance as the draft. Append `--profile hd` to the local controller render command for each setup. Movie Render Queue uses deferred PNG output at 1920 by 1080 with four spatial samples and one temporal sample. Override the anti-aliasing method to None so the spatial samples accumulate without an additional temporal filter. The default draft retains 960 by 540 and its original sampling. The controller checks the PNG list and dimensions before encoding. A live editor loads its Python on startup, so restart after changing the implementation.

Keep the review separate from a production colour pipeline. Increasing resolution and sampling together cannot isolate the effect of either. The PNG source is eight-bit. A ten-bit editing codec preserves headroom for subsequent processing without creating source precision. Use [Movie Render Queue settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/cinematic-rendering-image-quality-settings-in-unreal-engine) as a reference for further trials.

## Observed locally

The supervisor started in 24 seconds. Queue requests for four 150-frame setups took 32.72, 36.75, 36.72 and 45.54 seconds. The loop including scene changes, four preview encodes, file copies and QC took 168.47 seconds. The test used no rental time. Four setups are deliberately more work than a 150-frame assembly. Keeping full timelines permits moving cuts later without another render.

Across the selected 150 frames the largest difference in frame-average grayscale level from the matched draft was 1.81 or less on an eight-bit scale after both were resized to 480 by 270. A stationary 200 by 200 patch near the upper left of each setup showed at most 0.37 mean absolute change between adjacent frames within a setup. Contact sheets covered the cut boundaries, blink and hand motion. No obvious double image appeared in the sampled wave. These checks can miss local flicker elsewhere.

The first ProRes HQ export had a BT.709 matrix with unknown transfer and primaries. Setting only the prores_metadata filter during stream copy still left two fields unknown. Remuxing with both the bitstream filter and explicit container tags resolved all three. Check the actual files with ffprobe.

```sh
ffmpeg -i intermediate.mov -c copy -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -bsf:v prores_metadata=color_primaries=bt709:color_trc=bt709:colorspace=bt709 \
  -movflags +write_colr review.mov
ffprobe -v error -show_entries stream=color_space,color_transfer,color_primaries,color_range review.mov
```

This qualifies an HD review on one local setup. Before using it for a final grade, test a chart under locked exposure with a known display transform. A linear EXR delivery and cross-host HD equivalence remain untested.
