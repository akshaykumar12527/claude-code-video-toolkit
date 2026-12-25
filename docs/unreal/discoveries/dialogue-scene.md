# Dialogue across cuts

A local test on macOS with Unreal 5.9.0 build 61469031 used a 30 second baked action for two characters and a moving prop. One skeleton with independent branches kept them on the same clock. A separate five second listening take replaced the corresponding interval in the edit. Keep a map from delivery frames to shot names and local frames, including title length and handles. Save the original images before discarding the editor project.

## What went wrong

- The first headless build failed to import `step_motion`. Keep the example's sibling modules beside the generator when staging a private copy.
- A bright prop appeared behind the actors in an early wide shot. Its intended close shot then opened on empty water. Check the first, middle and last frames of each setup in story order. Check the prop's whole path against the window edges and background occlusion.
- A hovering character dipped below the close frame on a reaction. Leave room for vertical motion as well as the resting pose.

The six imported material slots included `HarbourGlass`. The stage connects that optional slot to emissive colour for small lit windows. The five existing finishes still use base colour. Judge the windows at delivery size. They can draw attention even in the distance.

## Check the delivered sound

Use trusted local short clips. Give the checker a movie, its expected frame count and one or more pairs of zero-based start frame and dry voice file. Include any leading silence in the reference and count the title in the offset. For example, for a ten second movie with lines at two and six seconds, run

```sh
uv run examples/unreal-studio/check_dialogue.py cut.mp4 300 \
  --cue 60 first.wav --cue 180 second.wav
```

The check requires one 30 fps picture track and one 48 kHz audio track with consecutive decoded timestamps from zero and matching stream durations. It compares mono waveforms at complete reference positions within three frames of each cue. The strongest normalised match must reach 0.70 and fall within 80 samples of the expected start. Those are local tolerances for clear dialogue. Repeated sounds can give ambiguous results. Pitch changes, time stretching and heavy effects can break the match.

In a local AAC test encode, ten dry lines matched at zero sample offset with correlations above 0.97. Moving each expected cue one frame early and late failed all twenty controls. This checks sound placement against the cue sheet. Review the picture separately for gaze, speech motion and how the pauses feel at normal speed.

## Optional subtitles

Adding a mov_text track to the HD delivery exposed a difference from the audio test encode. FFprobe returned subtitle records without a frame media type. Indexing the missing field stopped the check before it reached the voice matches. Skip unrelated records and still require complete audio and picture timelines. Run the check on the final mux, including optional subtitles.

See [HD dialogue intervals](dialogue-cloud.md) for a longer imported action on a disposable worker.

See [rehearsing a hidden prop](sightlines.md) for a scene where two viewpoints need different information.

See [character finishes](character-finishes.md) for comparing enamel, trim, eye details and practical light size on a retained performance.
