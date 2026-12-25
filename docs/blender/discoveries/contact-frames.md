# Did the hand move the prop?

A half-second contact sheet can miss the moment a hand touches an object.
A sequence of still poses can also hide which object moved first. Ask a
reviewer to describe the cause and result before explaining the intended
action. If the two disagree, inspect the contact at full resolution.

For example, at 24 fps a hand reaches a handle on output frame 36. The
handle turns four frames later. Use zero-based indices from the decoded
movie. If the Blender timeline starts at 1 with no trims, subtract one from
the Blender frame number.

```sh
uv run tools/contact_sheet.py out/video.mp4 --frames 35,36,39,40,41,47 --cols 3 --width 320 --keep-frames --json
```

Look for a gap before contact, fingers travelling with the prop and a clear
reaction after release. Check the last frame before a cut and the first one
after it. If a gesture is held, include the next distinct pose. Check the
full composition at phone size with captions visible. Play the clip with
sound to judge the timing.

The selector counts decoded frames on the first video stream excluding
attached pictures. Supply up to 64 distinct increasing numbers. A missing
frame fails the command. The JSON reports frameNumbers and leaves times
empty, since spacing can vary. This decodes from the start, so a late frame
in a long video can take time.

Use FFmpeg 5.1 or later and renders with a constant resolution and pixel
format. Midstream format changes can reset the filter frame counter.
