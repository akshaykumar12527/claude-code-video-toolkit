# A line of dialogue on a mechanical face

15 December 2026. Local Mac, Blender 5.3.0 and Unreal 5.9.0. Based on the [contact action](step-contact.md) at b36632a. Test whether a moving character can keep the hand target while its mouth follows an independently timed line.

## Reproduction

Use an authorised short English recording with enough time left in the 150-frame shot. The line and transcript stay local. The first command uses the existing [speech alignment helper](../../blender/discoveries/speech-cues.md). Review the phone spans against the recording. The example uses zero-based frame 101, or 101 divided by 30 seconds.

```sh
uv run --with pocketsphinx==5.0.4 python tools/blender_speech.py "$AUDIO" --text "$WORDS" > "$P/speech.json"
"$BLENDER" --background --factory-startup --python-exit-code 1 \
  --python examples/unreal-studio/performer.py -- "$P" --step --cues "$P/speech.json" 101
```

Use a new step project and follow the contact workflow. The optional mouth track replaces the expression tied to arm lift. It uses the same placement in both readings. The step animation repeats in the second five seconds with a delayed reach. Choose the reading and frame origin together. Keep the aligned recording in the edit and place it at the same origin. At 48 kHz one frame is 1600 samples. The FBX carries the animated joint only.

Use speech.json for the aligner response. Our first file name cues.json conflicted with the project QC schema, which expects a list of events with absolute times. Keep the original phone spans and relative cues. Write a separate cues.json with each at value equal to the origin in seconds plus the relative time. If trimming, use the same trimmed audio in the edit.

## Local observation

A two-word guide line used a B closure, a following open vowel and an OW glide to a final M. SpeechTrack anchored the two B cues to frames 108 and 109. The baked display scale along the height axis was 0.48 at both samples. A 1920 by 1080 close-up showed a 16 pixel high amber mouth at closure and 76 pixels at frame 111. Its width decreased from 114 pixels at frame 120 to 80 at 123. A separate check on the compressed skeletal animation still passed both contact holds. Viewport geometry, camera and the colour mask affect those dimensions.

Use the actual close-up and audio when judging timing. A lit mouth bar has no tongue, teeth or skin. This tests a mechanical display with joint scaling. It does not establish human lip sync or shape key import.

The first audio test applied high-pass and low-pass filters to the guide. Correlation with the unfiltered line peaked five samples early at 0.842, below a 0.90 diagnostic threshold. Removing those filters moved the peak to the expected sample 161600 with a coefficient of 0.995 on the decoded stereo mix folded to mono. A phase shift can move the peak without any edit offset. Check the source and processed reference before moving a line.

The final 150-frame encode retained the two 16 pixel closures and 76 pixel opening. The decoded glide narrowed from 114 to 79 pixels. The mix measured −13.9 LUFS integrated and −2.0 dBTP. These measurements cover the short guide trial only.
