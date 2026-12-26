# When does the listener understand?

15 December 2026. A caller gives Beacon news about someone close. Both five second readings use one locked close-up, the same recorded line and the same room sound. The listener looks towards the caller, looks down, then meets the viewer's eyes. The camera holds through the blink and the smile. Moving the whole response by 18 frames lets us ask whether a viewer detects that difference.

See [Move only the smile](smile-timing.md) to keep the gaze fixed and vary the expression.

## First viewing

Copy [the viewing page](../../../examples/unreal-studio/listening.html) next to the two finished movies described below. Keep the timing notes away from the viewer. Open the copy locally with sound on. A fresh load randomises which take plays first. Tap Now once per take, or leave it unmarked if no moment reads clearly. After both takes ask which detail made the news land. Record the order, both times and the viewer's own words with permission. The page keeps results in memory until reload and sends nothing.

If the marks move with the animation, ask whether the viewer used the eyes, head or smile. Similar marks in both takes may follow the spoken word. A late tap includes response latency. Preserve unclear answers and order effects. A second viewing of a familiar line can change what a person anticipates. These observations cannot establish what an audience perceives without viewer responses.

## Make the two readings

Use Blender 5.3.0 and Unreal 5.9.0. Follow the [local focus procedure](focus.md#reproduce-locally) with a fresh project and export folder. Append --listen after --step --focus in the Blender command. Use the generated set.json and retain the sample --focus output as imported.json. Skip check_focus.py because the new action has no walk or contact. Keep both named sequences at zero camera travel. Render each with --profile hd after project QC. Copy the returned videos into the export folder as prompt.mp4 and pause.mp4. Stop the editor with stop --wait.

Prepare one original five second stereo mix at 48 kHz. At 30 fps each picture frame occupies 1,600 samples. In the trial the call started at frame 7 and the short answer at 71. A sibilant led into the stressed vowel around frame 82. Measure your own words and adjust the pauses before using this timing. Avoid music or a sound effect timed to the listener. Keep private recordings outside Git.

```sh
ffmpeg -n -i "$P/mix.wav" -c:a aac -b:a 256k "$P/sound.m4a"
ffmpeg -n -i "$P/pause.mp4" -i "$P/sound.m4a" -map 0:v:0 -map 1:a:0 -c copy "$P/A.mp4"
ffmpeg -n -i "$P/prompt.mp4" -i "$P/sound.m4a" -map 0:v:0 -map 1:a:0 -c copy "$P/B.mp4"
uv run tools/qc.py --render "$P/A.mp4"
uv run tools/qc.py --render "$P/B.mp4"
uv run examples/unreal-studio/check_listening.py "$P"
cp examples/unreal-studio/listening.html "$P/"
```

Keep the session record and both render receipts with the imported sample. From inside the export folder, run `shasum -a 256 Beacon.fbx source.json set.json stage.json imported.json A.mp4 B.mp4 > SHA256SUMS` when you assemble the takes. Verify with `shasum -a 256 -c SHA256SUMS` before reuse. This detects later substitutions. The checker cannot establish that a pose file and movies came from the same run.

## Timing key for the director

| Event at 30 fps, from zero | A | B |
|---|---:|---:|
| Face motion crosses the threshold after the news | 108 | 90 |
| Both eyes settle on the lens | 112 | 94 |
| Head lift starts | 111 | 93 |
| Mouth corners start to lift | 121 | 103 |
| Blink reaches minimum opening | 127 | 109 |

The face has seven individually posed amber blocks. These turn the worried mouth into a smile without giving the listener dialogue. Eye travel precedes the head. The chest rises briefly, then settles as the eyes close. The table mixes measured picture onset, sampled gaze and authored timing for the head, mouth and blink.

## Evidence and limits

On Mac Metal build 61469031 both HD movies had 150 exact timestamps. Both five second audio decodes matched sample for sample at 48 kHz stereo. Separately, correlation against the guide recordings peaked at samples 11,200 and 113,600 with scores above 0.993. Both mixes measured -14.5 LUFS and -3.5 dBTP. Checking that mixes match cannot identify a wrong line present in both. Check speech against the intended recording separately.

All four eye and sight markers stayed within 0.01 cm of the source at the 300 displayed keys. The checker allows 0.02 cm. It measures both forward eye rays on the imported action at 240 Hz. It checks the virtual caller at frames 14 through 46, the downward hold from 67 until the response and the lens from each fixation to the last frame. Errors stayed below 0.031 degrees. These rays come from the rig. The picture check decodes greyscale at 480 by 270 and measures mean absolute change in the fixed face crop. After frame 72 it looks for a change above three grey levels. The first crossings measured 4.68 and 4.76 in the prompt and delayed renders. Earlier changes in that quiet window stayed below 0.24.

Comparing prompt frames 88 through 122 against shifts from -5 through 25 gave a mean error of 0.42 at 18 frames and 12.12 at the next best shift. Swapping the movies, repeating a take, advancing one by a frame, freezing the reaction, shifting one soundtrack and corrupting a gaze marker each failed. The threshold and crop depend on the fixture and renderer. A passing result verifies timing and leaves interpretation to the viewer. Local browser tests exercised both orders, keyboard and button taps and two unmarked takes. Automated taps provide no audience evidence.
