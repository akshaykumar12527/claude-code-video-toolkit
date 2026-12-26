# Compare two renders on one clock

When a detail changes during a camera move, pause and drag a divider across
the frame. A pair of players can land on slightly different poses. Pack
the two images above one another in a single movie. The canvas takes the left
region from the top image and the right region from the bottom. If the
browser drops a picture, both sides advance together.

## Make a local review

Use the [split viewer](../../../tools/blender_compare.py) with FFmpeg,
ffprobe and two folders of numbered sRGB PNGs. The filenames can have
different amounts of padding. Both folders must cover the same continuous
range. Give both endpoints to review just part of a longer sequence.

```bash
uv run tools/blender_compare.py scratch/first scratch/second \
    --first 120 --last 239 --fps 30 --labels "Original" "Revision" \
    --out scratch/review-turn
```

Open `index.html` in the new folder. Keep `pair.mp4` beside it. Both files
work offline in a browser with H.264 playback. The page carries the labels
and frame numbers. Keep the two files private if either input is private.
There is no audio. Drag across the image, move the timeline, or use the
arrow keys on the focused slider. The number under the picture is the
original frame number. One frame also works as a still comparison.

- Supply matching, even dimensions and an integer rate from 1 to 120 fps.
  Use opaque RGB or RGBA. Composite any transparency over the same background
  first. Convert other colour spaces to sRGB before the comparison. The
  tool assumes sRGB and reads eight bits per channel.
- Use the same camera transforms, lens, light and pose times. Check landmarks
  and silhouettes. Matching filenames alone cannot establish that the camera
  and animation agree. See [framing the comparison](portrait-frame.md).
- This is a compressed preview. Check small edges on the original PNGs.
  Stacking doubles the height the browser must decode. Reduce both renders
  by the same amount if a device cannot play the result.

## Check the displayed picture

One test used 120 frames with three moving subjects at 30 fps. A seek a
quarter of the way into a frame avoids its boundary. At the end the media
time was 4 seconds. The last index was 119, so replay must return to the
first frame. Check backwards seeks and the last picture as well as play.

Captures in Chromium, Firefox and WebKit showed the right halves at the
start, middle and end of the divider. We compared three times in each
browser against the original PNGs and a control with the halves swapped.
The divider was hidden for those measurements. The correctly assembled
image was closer in all 27 captures. Check the two extremes too. A small
detail can stay on the same side of a fixed divider throughout the shot.

The first MP4 had a BT.709 matrix but no transfer tag or primaries in the
probe report. WebKit displayed lighter midtones. Changing only the transfer
tag to sRGB left every decoded YUV sample intact. Across nine WebKit
captures the largest mean absolute channel error against the PNGs dropped
from 7.58 to 1.75 on a scale of 255. We measured the same regions after
resizing each image to 360 by 202 and trimming two pixels from each edge.
The result describes these browsers and this footage.

Set the matrix during RGB conversion. Set colour properties on the output
of the filter as well as on the encoder. On one FFmpeg build, encoder
options alone left tags missing after stacking. Probe the actual movie for
the matrix, primaries, transfer and range. Check the frame count by decoding
the pictures. See [catching incomplete decodes](flicker-input.md).

Run `uv run python -m unittest discover -s tests/python -p test_blender_compare.py -v`.
The tests include a real encode and decode of distinct colour patches.

For the on-screen check, [run the local viewer tests](portrait-frame.md#repeat-the-browser-checks).
The split test checks nine screenshots using three pairs of known colours.
To inspect a small change in one frame, [compare two stills](matched-stills.md).

## Check the decoder before changing the grade

A portrait looked about two levels too dark in a comparison with the
source PNGs. The same file looked much closer in three browsers. Keep
the movie and the reference still fixed. First check the tags, then
change just the conversion from YUV to RGB.

For an eight bit, limited range, BT.709 matrix input with the sRGB
transfer used here, try this FFmpeg filter at native resolution. The
output is in BGR byte order for comparison with OpenCV. Use the actual
matrix and range of your source. This step does not convert the transfer
function or primaries.

```text
scale=in_color_matrix=bt709:in_range=tv:out_range=full:flags=accurate_rnd+full_chroma_int,format=bgr24
```

On an Apple silicon Mac with FFmpeg 9.0.2 we read eight pictures from a
1080 by 1620 H.264 movie once as `yuv420p`. We padded the right of each
picture in YUV before converting it. Cropping back to the original width
reproduced every input byte in YUV. To score the RGB result, discard the
padding and eight pixels on all four sides. The table gives the mean
absolute channel difference from the original PNGs on a scale of 255.

| Flags on the scale filter | 1080, 1082, 1096 wide | 1088, 1104, 1120 wide |
| --- | ---: | ---: |
| Default | 2.265 | 1.091 |
| `accurate_rnd` | 2.235 | 2.235 |
| `full_chroma_int` | 2.265 | 1.091 |
| Both | 0.928 | 0.928 |

Both flags together gave identical interior bytes at all six widths.
Accurate rounding alone also made the result independent of width here
but retained the bias. Measure both consistency and agreement with the
reference. Do this on the build you use. Other machines and formats can
take different conversion paths.

For a small control, send the same limited range grey ramp through two
widths. This uses Python's standard library and FFmpeg. Here the default
comparison printed `False` and the second printed `True`.

```python
import subprocess

width, height = 1080, 360
row = bytes(16 + i * 219 // (width - 1) for i in range(width))
grey = row * height + bytes([128]) * (width * height // 2)

def pixels(padded, flags):
    vf = f"pad={padded}:{height}:0:0,scale=in_color_matrix=bt709:in_range=tv:out_range=full"
    if flags:
        vf += ":flags=" + flags
    run = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p",
            "-s", f"{width}x{height}", "-i", "-", "-vf", vf + ",format=bgr24",
            "-f", "rawvideo", "-",
        ],
        input=grey, stdout=subprocess.PIPE, check=True,
    )
    if len(run.stdout) != padded * height * 3:
        raise ValueError("Check the output format")
    return b"".join(
        run.stdout[(i * padded + 8) * 3:(i * padded + width - 8) * 3]
        for i in range(8, height - 8)
    )

for flags in ("", "accurate_rnd+full_chroma_int"):
    a, b = [pixels(w, flags) for w in (1080, 1088)]
    print(flags or "default", a == b)
```

Check the actual player too. In a separate measurement at the original
size, capture the same eight paused frames at one screen pixel per video
pixel. Across all 24 captures in Chromium, Firefox and WebKit the largest
per-frame mean absolute error was 1.384. This includes the edges. Compare
the foreground and background separately before attributing a visible
change to the grade.

## Judge the join as well as each picture

For a loop, keep the first pose repeated once after the end of the
source sequence. Check it against the first picture and leave it out
of the encode. The last picture of the movie should lead naturally
into the first. Compare that change with the same step in the source.
A smooth join alone can hide noise throughout the rest of the film.

In a six second loop of 144 frames we measured the mean absolute
channel change for every adjacent pair, including the wrap. We used
BGR frames with both flags above and reduced source and decoded
pictures to 360 by 540 using area averaging. The join in the source
changed by 0.578 on a scale of 255. The last column averages the
absolute difference between the decoded and original step sizes
over all 144 pairs.

| libx264 at the slow preset | Size in MB | Join | Mean step error |
| --- | ---: | ---: | ---: |
| CRF 13, maximum key interval 12 | 8.03 | 0.952 | 0.054 |
| CRF 10, maximum key interval 12 | 13.43 | 0.872 | 0.055 |
| CRF 13, every frame a key frame | 22.36 | 0.940 | 0.328 |

With a key on every frame, the step at the join and the next step
nearly agreed. The picture changed too much elsewhere and the
[stationary lettering check](flicker-input.md#include-the-loop-boundary)
picked up a six level jump. We kept the middle encode. It had the
smallest join error and the closest match to the original stills.
Check motion by eye too. These whole frame means can miss a jump in
one small feature.
