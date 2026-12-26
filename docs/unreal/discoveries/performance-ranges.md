# Cut several shots from one performance

> **Update.** Longer imported actions now run on a rented worker through the [dialogue command](dialogue-cloud.md).

Local Mac trial on Unreal 5.9.0, Metal and Blender 5.3.0. Based on 0de3aa0 with the local sequence changes. The earlier [timed mouth test](step-speech.md) covered a single five-second shot. This test asks whether different cameras can address a longer action without shifting a blink or a line.

## Two clocks

Keep the imported action on a 30 fps timeline. A local sequence still contains 150 frames. Set --clip-start to the first zero-based frame on the action. That pose appears at sequence frame zero. Subtract the chosen start from each source frame to find its local PNG number. Preserve the start with each shot and keep the output title duration separate from both clocks.

Use the [local Beacon workflow](../../../examples/unreal-studio/README.md#compare-two-beacon-performances) in a disposable project. A ten-second action is enough for the following one-frame comparison.

```sh
uv run tools/unreal_controller.py --project "$PROJECT" sequence --clip-start 0
uv run tools/unreal_controller.py --project "$PROJECT" sequence --clip-start 1
```

Render both returned Arc names with the same saved camera and lighting. Compare the second movie's frame 22 to the first movie's blink at 23. For a moving camera add --degrees, keeping the value between −45 and 45. Named readings retain their locked camera. Use one offset mechanism per shot. Restart the supervisor after updating the editor scripts. Check that the response echoes the requested clip_start.

The editor converts source frames to integer ticks using the Level Sequence tick resolution. It rejects a range that runs past the action end or an offset that would require fractional ticks. Run the offline tests with `uv run python -m unittest discover -s tests/python -p test_unreal_ranges.py`.

## Observed

One original 30-second action used 901 keys including the closing key. Six consecutive five-second ranges supported the edit. The last legal start was 750. The editor rejected 751 before creating a sequence. A locked close-up rendered twice from offsets 300 and 301. Over 35 frames starting at local frame 101 of the second render, the mean absolute grayscale error in a 350 by 240 face crop was 3.281 at coincident local indices. Advancing the first render by one frame reduced it to 0.465. Offsets from −2 through +3 gave the lowest error at +1. Motion and shading can change individual pixels across renders.

A separate draft edit passed all 1008 video timestamps at 30 fps including the title and tail. The first encoded audio peak exceeded the local limit by 0.03 dB. A lower limiter ceiling and a fresh decode brought the peak to −2.5 dBTP. Preserve the frame receipts, cut list, sound cues and editable source independently of the editor.

Only the local controller was exercised. The sample command for the contact fixture still reads its first 300 frames. This test does not qualify other rates, runtime retargeting or remote long-action imports.
