# Check the consonants before adding more facial movement

**Observed, 14 December 2026.** On an Apple M4 with Blender 5.3.0, local Cycles CPU, 24 fps and 16 kHz mono alignment audio, a procedural close-up had plausible motion on open vowels but no contact on a B. A second subject, the fitted kitchen character, had to work with the same cues. Keep private recordings, faces and creative decisions in the production folder.

## What changed

* Loudness alone missed voiced closures. A hand-timed seal could still disappear between film samples. At 24 fps a frame is about 42 ms. Anchor the closure to the nearest actual film frame, including the fractional offset of the trimmed clip. Smooth chin travel separately. On a fitted face whose lips open with the jaw, force the speech jaw to zero at closure too.
* Comparing a single pose for a long vowel with two successive poses showed why the mouth stayed open too long. For an AW such as the vowel in “now”, start open and move towards rounded lips. Compare in motion before judging a still. The glide thresholds in the helper are starting points for direction.
* On a custom face the new mouth slid to the side during turns. It was attached after posing the parent. For geometry in the sculpt's own coordinates, copy the sculpt's original parent inverse. Inspect the centre of the upper lip against the philtrum on a turn. Apply jaw falloff to beard fibres as well as skin.
* In the two-sample preview, a bright continuous row of teeth read as a white line. Narrower, dimmer enamel and relaxed corners mattered more than individual gaps at that size. Inspect again in the delivery profile. A closed lip, a held vowel and an ordinary pause are more informative together than an attractive isolated frame.

## Reproduce

Run the [silent kitchen example](../../../examples/blender-studio/README.md#check-a-line-of-dialogue). In Blender inspect the shape keys on mara_mouth and mara_body after reopening the saved copy. In the 24 fps diagnostic these were the evaluated values, rounded.

| Frame | Cue | talk | talk_round | talk_jaw |
|---|---|---:|---:|---:|
| 456 | Seal | 0 | 0 | 0 |
| 462 | Open | 1.05 | 0 | 0.817 |
| 468 | Rounded | 0 | 0.66 | 0.333 |
| 474 | Rest | 0 | 0 | 0 |

**Verified locally.** The [comparison sheet](../../../examples/blender-studio/speech.jpg) was rendered from that copy. The original kitchen animation also turns the head, so compare the key values when the angle obscures the lips. A smile or jaw opening already keyed by another expression can still change the result. Avoid layering two speech tracks.

Run `uv run python -m unittest discover -s tests/python -p test_blender_review.py` to check fractional placement, holds, invalid sequences, trims, vowel changes and review limits without Blender.

## Reuse

The existing word-driven `acting.talk` remains the default. For tighter timing, `tools/blender_speech.py` uses the [PocketSphinx two-pass alignment API](https://pocketsphinx.readthedocs.io/en/latest/pocketsphinx.html#pocketsphinx.Decoder.set_alignment) on a known English transcript. A source build with Python 3.15 failed on this machine. A Python 3.12 wheel for PocketSphinx 5.0.4 worked on three short lines. The bundled dictionary can miss names, numbers and accents. Spell out numbers. If alignment is poor, edit the cues against the recording. Phone spans use original seconds. Cue times use trimmed seconds. Check the transcript separately before relying on the pronunciation estimate.

* R means rest. M closes both lips. F brings lower lip towards teeth. W and O round. A opens. E and I spread. S narrows. D and U are intermediate consonant and relaxed shapes.
* On fitted characters `acting.talk_cues(person, cues, first_frame, fps)` projects these poses onto the existing open, round and jaw controls. The representation cannot animate independent teeth or a tongue. Key a fresh character before saving, or use the example on a copy.
* For a custom rig import `SpeechTrack` from lib/blender/visemes.py with lib/blender on the Python path. Use the actual frame of time zero, including any fractional part. Provide a rest cue at each end for a neutral hold. Map each code to the corresponding shape keys on all affected meshes. The neutral basis is R.

```python
track = SpeechTrack(cues, fps=24, origin=first_frame)
for f in range(round(first_frame), round(last_frame) + 1):
    track.key_shapes(f, blocks_by_pose)
    jaw.value = track.jaw(f, jaw_amount_by_pose)
    jaw.keyframe_insert("value", frame=f)
```

**Recommended.** Render a line with a pause and visible closures. Check it with sound, then with the sound off. Inspect the face at its actual size in the edit. Keep a direct look and a look away as alternatives until the joke or emotion reads. Record the decision with the [review tool](../performance-review.md).

## Exact thresholds after trimming

**Verified.** A 50 ms M from 1.10 to 1.15 seconds was treated as shorter than 50 ms because binary subtraction produced 0.04999999999999982. One centre cue and a small anticipation put the closed shape one frame early. A check allowing the neighbouring frame masked the miss. Compare duration at the precision of the emitted cues before choosing a hold or a glide. The regression test `test_exact_phone_boundaries_survive_trim` covers both choices.

When inspecting a baked rig, sample the actual evaluated lip edges during the aligned interval. Also inspect adjacent frames for a natural lead into contact. Log any interval that contains no frame sample separately. A measured closure verifies geometry against the estimated timing. It cannot verify pronunciation or acting.

## When a smile keeps the lips apart

**Observed, 15 December 2026.** In the [two-person exchange](../../../examples/blender-studio/README.md#check-a-two-person-exchange), the fitted speaker's `happy` expression adds 0.4 to the open shape. At frame 31 the M cue set all three speech controls to zero, yet the middle of the mouth stayed 6.91 mm open. The same thing happened at rest. Changing the expression to `content` kept the smile and closed the lips.

On Blender 5.3.0, local Cycles CPU at 24 fps, the saved take gave these results.

| Frames | What to watch | Measurement |
| --- | --- | --- |
| 9 to 21, 34 to 46 | Each actor looks at the other | After three frames each pair of pupils had turned 25° while each neck had turned less than 1°. Horizontal aim stayed within 2.14° and 3.74° of the partner's head from the end of each turn. |
| 21 to 26, 46 to 51 | Shoulders follow as the head settles | The neck turned back 2.33° and 2.74° while the chest continued another 0.41° and 0.48°. |
| 28, 31, 37, 43, 49 | Open, seal, open, round, rest | At the seal and at rest all nine central lip pairs overlapped by 0.63 to 0.84 mm. The openings exceeded 16 mm on both open vowels and 10 mm on the rounded cue. |
| 50 to 62 | Dev hears the line before smiling | The first angle hid the reaction in profile. The second shows the frown through 55 and the smile at 62. |

The broken take also starts Dev's turn at 46 and the smile at 36. It misses the planned eye lead, aim and follow-through windows and smiles before turning. The test checks those windows against the original timing. Run `uv run python -m unittest discover -s tests/python -p test_blender_spec.py -k character_exchange` with Blender and FFmpeg installed to rebuild and test both takes.

The gap uses world vertical between opposing ring vertices on this 660-vertex mouth. It allows up to 2 mm of overlap for the stylised seal. Recheck the axis, vertex order and limits for another head or pose. The gaze estimate uses the rig's horizontal pupil travel and the partner's head centre. Check vertical gaze, eyelids and timing against any real recording separately.
