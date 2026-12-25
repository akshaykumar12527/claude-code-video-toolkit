# Move only the smile

15 December 2026. A second [listening study](listening.md) asks whether the point of recognition is tied to a change in gaze or a later expression. Both shots keep the prompt reading's eye travel, head turn, blink, chest and shoulders. The seven amber mouth blocks move later in one reading. Keep the same mix so the voice gives no hint about which take is playing.

## Run locally

Use Blender 5.3.0 and a fresh [local listening project](listening.md#make-the-two-readings). Append --smile-only after --step --focus --listen in the export command. Retain source.json, the load response stage.json and the sample --focus response imported.json. Save and render both named sequences with zero camera travel and the hd profile. Run project QC before rendering. Keep the 150 frame originals as prompt.mp4 and pause.mp4 in the export folder. Check the sequence receipts against the same camera. Stop the local project with stop --wait.

Reuse the original five second sound.m4a. Use a single 48 kHz stereo track starting at zero. From the repository root with P set to the new export folder, run the following.

```sh
ffmpeg -n -i "$P/prompt.mp4" -i "$P/sound.m4a" -map 0:v:0 -map 1:a:0 -c copy "$P/C.mp4"
ffmpeg -n -i "$P/pause.mp4" -i "$P/sound.m4a" -map 0:v:0 -map 1:a:0 -c copy "$P/D.mp4"
uv run tools/qc.py --render "$P/C.mp4"
uv run tools/qc.py --render "$P/D.mp4"
uv run examples/unreal-studio/check_smile.py "$P"
cp examples/unreal-studio/listening.html "$P/"
```

Open the copied listening.html with #2 appended to its file URL before loading the page. The default screen uses the earlier A and B pair. Keep the timing key below away from viewers. Record order, marks, unclear answers and the viewer's own explanation privately. Compare the signed separation of the two marks with the timing change. Prior exposure to the same words, order and reaction time can affect the result. A prompt tap in both takes and a tap that follows each smile suggest different follow-up questions. Neither establishes which cue caused the response.

## Timing key

In both takes the eyes rise at frame 90 and settle at 94. C starts the smile at 103. D starts it at 121. The mouth curves upwards through a near-flat pose around frames 107 and 125 respectively. The blink and head tilt continue on their original schedule. Inspect 94, 108, 116 and 142. At 116 the heads are tilted together while one expression is still worried.

## What passed

On Unreal 5.9.0 build 61469031 with Mac Metal, all 19 non-mouth joints had identical local matrices and positions at the 150 paired Blender keys. Local mouth offsets matched across the 18 frame shift. A separate comparison with the earlier prompt export matched every recorded joint position in the new prompt reading. Both decoded soundtracks also matched the earlier prompt soundtrack. Each finished movie passed silent-picture timing checks and sound QC at -14.5 LUFS and -3.5 dBTP.

The imported action had small compression differences. Across 1,193 paired poses the largest difference between corresponding eye and sight markers was 0.01356 cm. The checker allows 0.02 cm. In 480 by 270 greyscale the largest frame mean difference over the upper face was 0.95 levels or less. The whole-frame mean with the mouth region zeroed during the transition stayed below 0.61 levels. The limits are three and two levels respectively. The movies have small differences beyond the mouth.

The checker fits a quadratic through amber pixels in a half-size mouth crop. A linear term allows tilt. The first colour mask in the earlier trial included warm reflections, so retain pixels near the median row and column of the display. Estimate the transition halfway between clear bends in opposite directions, ignoring near-flat coefficients within two pixels of zero. Allow one frame either way for the crossing estimates and require the measured separation to equal 18 frames. Trimming to frame 80 without resetting timestamps initially produced 150 decoded frames because FFmpeg filled the leading gap. Resetting timestamps returned the expected 70 frames.

Substituting the earlier full-body delay, slipping one soundtrack, editing a head transform and moving an eye marker each failed. These checks cover one camera, lighting setup and rigid display. The source matrices describe authored keys. The imported check covers eye rays and the picture measurements cover selected regions. Keep render receipts and hashes with the source as in the [original procedure](listening.md). The checker cannot establish provenance or viewer perception on its own.
