# Check the first frame after a cut

A frame count can pass even when a held pose crosses a cut. Use two shots of three frames each at 24 fps. Start a new hold on each shot's first frame. With a hold of two, render poses 1, 3, 4 and 6. The decoded picture should show 1, 1, 3, 4, 4, 6 in that order. Both streams should last a quarter of a second, within 0.02 seconds.

## Repeat the check

Run `uv run python -m unittest discover -s tests/python -p test_blender_batch.py -v` with FFmpeg and ffprobe installed. Confirm that `test_controller_hold_playback` ran. It uses a synthetic compiler report without launching Blender, sends solid grey PNGs through the dispatcher and assembles from a separate controller journal using the batch command parser. The grey value is 36 times the source frame number. Decode the export to eight-bit grey and allow four levels of compression and colour conversion error on each frame's mean.

On macOS with Blender 5.3.0 and FFmpeg 9.0.2, substituting 1, 1, 3, 3, 4, 6 for the output pose order kept all six frames but failed at frame 4. The measured level was 108 instead of 144. The correct sequence passed.

Use labelled poses or distinct swatches when testing another cadence. Adjacent animation frames often have nearly identical brightness. For real footage, inspect the decoded cut against the source poses and listen to a timed cue. Matching stream lengths alone cannot verify dialogue sync. A repeated frame also freezes the camera and every moving object in the image.
