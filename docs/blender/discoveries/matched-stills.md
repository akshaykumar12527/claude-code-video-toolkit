# Find a small change in two stills

A patch of paint can reach the skin below a few hundred fine hairs.
Check both renders at the same place before deciding which layer to fix.
Use the [still loupe](../../../tools/blender_loupe.py) to put the two
crops side by side and keep the whole picture in view.

```bash
uv run tools/blender_loupe.py scratch/earlier.png scratch/revised.png \
    --size 128 --labels "Earlier edge" "Revised edge" --out scratch/edge.html
```

Open the new HTML file in a browser. It works offline. Tap a point or
drag the square. With focus on the picture, use the arrows for one pixel
or hold Shift for ten. Switch the full picture with the A and B buttons.
The crops stay in place. Select **Show pixels** to see the individual
samples when enlarged. **Largest change** returns to the starting square.

## Prepare the pair

- Use two opaque, eight-bit sRGB PNGs of the same dimensions. RGB and
  fully opaque RGBA work. Apply any rotation and composite any transparency
  first. Convert other colour spaces to sRGB before the comparison. The
  tool reads the stored channel values and discards profiles and other
  PNG metadata. Rename text notes called `xmp` or `exif` first. They can
  hide the orientation data from the image reader.
- Match the pose, projection, lights, sample count, seed, denoising and
  display transform. The tool assumes the images already line up. A
  subpixel camera shift can dominate a fine change. Render the original
  again to estimate variation between identical runs.
- Choose a square in source pixels. The default is 128 pixels or the
  shorter side, whichever is smaller. Use one size for the whole series.
  The output path must be a new HTML file. The file contains both complete
  pictures and both labels. Keep it private if either image is private.
  For a blind review, [prepare separate comparisons](blind-comparison.md).

## Read the number

Take the absolute difference in each red, green and blue channel.
Average these values over the square. The tool tries every top left
position, including the last row and column where the square fits.
It reports the highest mean on the 0 to 255 scale. Coordinates start
at zero in the upper left. A tie goes to the first result in reading
order, top to bottom and left to right within a row. Identical images
start at (0, 0) with a mean of zero.

Use the number to find a region. A brighter edge or a large patch of
wrong colour can both give a high value. In a [hairline study](hairline.md)
the largest changes from moving the pale colour under a short cut
landed near the temples and nape. In a second study, changing the
colour for the whole person also moved the brows. Fix the control by
applying the swatch only on the scalp. Compare the brow coordinates
before judging the new edge.

## Check the viewer

The search reproduced all 36 starting positions from a separate
box filter on two studies of three heads at six angles. For the browser
test use a synthetic still whose red and green values give the pixel
coordinates. Change the blue channel in the bottom right square.
[Move the selection](../../../playwright/scripts/check-blender-viewers.cjs)
by keyboard, touch and mouse, switch the full picture and compare every
pixel of both canvases with its expected value. Check the square on the
full picture separately. A correct crop can still have a misplaced outline.

On a touch-enabled browser a mouse sequence arrived without a matching
pointer press. Keep a mouse fallback and suppress it while a pointer
owns the drag. Check the corners again after changing the window size.
In local tests on Chromium, Firefox and WebKit, both source crops
matched exactly in five checks each on six rendered pairs and three
synthetic pairs. The browser may resample the displayed enlargement.
See [how to run the browser checks](portrait-frame.md#repeat-the-browser-checks).
For movement, use [two renders on one clock](matched-frames.md).
