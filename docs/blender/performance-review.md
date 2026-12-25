# Directing a bounded Blender session

A director can delegate creative decisions while retaining control of time and cost. Agree on a baseline, a visible result and the limits before starting. Include what must stay fixed, such as a voice recording, an identity or the timing of a cut. Make the smallest comparison that can answer the question. For dialogue, use a short line with a pause and an audible B, M or P.

## Choose a scope

These are suggested starting points. The CLI takes the agreed limits explicitly. No level grants permission to spend.

| Level | Useful question | Suggested maximum takes |
|---|---|---|
| Sketch | Can the audience read the action? | 3 |
| Explore | Which direction of look, pose or light works? | 10 |
| Refine | Can one detail carry the idea with less movement? | 20 |
| Cinematic | Does expression, gaze and body movement hold up in motion? | 50 |
| Director | What is the strongest performance within this brief? | Agree a limit |

A take is one proposed change and its comparison. A contact sheet with several matched frames can count as one take. Agree on that unit up front. A successful render says nothing about acting.

## Try it on the kitchen

First follow the [kitchen setup](../../examples/blender-studio/README.md) through the local session start. Leave it running. In another terminal, at the toolkit root, use a new folder for the log.

```bash
LOG=scratch/glance-review
uv run tools/blender_review.py "$LOG" init --baseline examples/blender-studio/looks.jpg \
  --objective "Keep both eyes and the cup visible" --minutes 15 --iterations 5 --patience 3
uv run tools/blender_experiment.py --session kitchen examples/blender-studio/refine.json \
  --review "$LOG" --change "Try later frames as the cup clears the screen"
uv run tools/blender_review.py "$LOG" status
```

Open the sheet in the printed directory. Compare against the best saved take. Look at neighbouring frames for movement and check the full composition too. Save the selected settings alongside their source scene. If Later works, substitute the printed directory for REPORT below.

```bash
REPORT=scratch/blender-sessions/kitchen/REPLACE_WITH_ID
uv run tools/blender_experiment.py "$REPORT/report.json" --select Later \
  --critique "The cup clears the screen. Check the bright fingers in motion."
uv run tools/blender_review.py "$LOG" review 1 improve --artifact "$REPORT/sheet.png" \
  --critique "The later frame keeps both eyes and the cup visible. Next check contact."
```

Repeat with a new change until the first stopping condition. If the result already satisfies the brief, use **accept** in place of **improve**. For a manually rendered clip or another workflow, call `uv run tools/blender_review.py "$LOG" begin --change "Check contact in motion"` before the work, then review the returned take number. The experiment command with `--review` already calls begin. Never double count. Stop the session when done.

| Decision | Effect |
|---|---|
| improve | Promote the inspected artifact and reset consecutive misses |
| reject | Keep the previous winner and count a miss |
| failed | Record a failed attempt even if there is no image, and count a miss |
| accept | Save the winner and finish |
| escalate | Preserve the winner and stop for a director decision |

Stop before a new take if `stop_before_next` has a value. Limits cover elapsed time, total takes, consecutive misses (default three) and exhaustion of a positive budget. A pending take must be reviewed even after a timeout. Record why a variant failed. A plateau is a useful outcome. Keep the best artifact and its recipe, document reusable lessons and return the decision to the director.

## Where the limits apply

The private directory contains review.json, a lock and independent copies of the baseline and inspected artifacts with SHA256 hashes. Keep it outside Git. Store the scene, variant JSON, timing report and final edit in the project too. The review log cannot reconstruct missing production assets. One writer and one pending take per folder. Use status to recover after interruption. Never edit a stored winner in place.

The default budget of zero means local work only. The integrated experiment path is for local sessions. It checks the pending take and wall clock before each submission. A submitted frame can finish after the deadline. The journal cannot kill external work. For a separate approved cloud session explicitly set `--budget-cents` on init and `--reserve-cents` on begin for the entire new commitment, including setup and idle time. Both are integer US cents. Reservations remain counted even after failure. Reserve each lease once. Do not start new takes after exhaustion. Check the remaining time before launching work and cap the lease accordingly.

The journal has no credentials, never provisions and does not inspect a provider invoice. It cannot police a different folder or a process that bypasses it. Apply the [session and project spending controls](../blender-cloud-studio.md) independently, including authorisation, provider shutdown and cleanup.

For dialogue, use the [speech example](../../examples/blender-studio/README.md#check-a-line-of-dialogue) and [findings on speech timing](discoveries/speech-cues.md).

## Rebuild a live neck offset from the shot spec

**Verified with Blender 5.3.0 on macOS, 15 December 2026.** A second
character test used the [desk example](../../examples/blender-disk-panic/spec.json).
At frame 152 the neck pitch was already negative two degrees. A session
offset of negative five therefore needs an absolute target of negative
seven degrees. A glance changes the pupils. Use a look to move the neck.

1. Check the original spec. Save its scene, timing and camera checks.
   In a local session render frames 151 through 153 at inspect quality with
   seed 17 and `{"dev_neck.pitch": -5}`. Checkpoint the edits, reset, restore
   with `--restart` and render the same range without additional offsets.
2. In a separate spec add the two beats below in time order among the
   existing beats. The first reaches the pose before the measured range.
   The second brings the pitch back before the gulp.
3. Check the new spec in a fresh output directory. Compare shot boundaries,
   camera transforms, lens and neck pose. Render the same range from the
   rebuilt scene using the same profile and seed with an empty edit map.
   Applying the old offset again would double the change.

```json
[
  {"at": "S3_face", "do": "look", "target": -7, "dur": 0.5},
  {"at": "S3_face+1.05", "do": "look", "target": -2, "dur": 0.4}
]
```

All three RGB images matched exactly after restart. After recompilation
the camera transforms matched and each neck matrix element differed by
less than 0.000001. The largest RGB difference was one level out of 255.
The original neck pose returned on frames 177 and 217. All eight shot
ranges stayed fixed. This example tests a seated reaction. On a reach
or a lift, repeat the [contact checks](discoveries/grasp-contact.md)
before carrying a choice into production. Leave the performance decision
with the director.

## Check a second scene with a held prop

[Replay both examples](../../examples/blender-studio/README.md#carry-a-live-pitch-edit-into-the-source) using only the public fixtures. The desk example reconstructs the choice above. The kitchen is a separate test of the same technique. Mara starts at seven degrees. A five degree lift takes her to two. The shot calls for a partial sip.

```json
[
  {"at": "T6_sip+1.85", "do": "look", "target": 2, "dur": 0.25},
  {"at": "T6_sip+2.55", "do": "look", "target": 7, "dur": 0.3}
]
```

For another choice, measure the original pitch at each selected frame. If the pitch varies, a single target may flatten the performance. Keep the edit relative during review and make it absolute in the source. Pick a return frame before the next action. Check for intervening neck keys. The example assumes a level roll and zero yaw. A look can also change those axes.

The checks compare shot boundaries, event data, camera names, focal lengths and world matrices on all 540 desk frames and 662 kitchen frames. Neck matrices must match on the selected frames and outside the intended transitions. The desk allows easing inside frames 134 to 167 and the kitchen inside 488 to 510. Compare the handle and all sampled finger positions on frames 467 through 523. The matrix and coordinate tolerance is 0.000001. The separate [grip probe](discoveries/grasp-contact.md) checks the rebuilt skin, contact and clearance between whole frames.

For local Cycles CPU inspect renders at 640 by 360, two samples and seed 17, the direct comparison flags a peak above 32 RGB levels or more than 230 pixels with any channel differing by over one level. That covers about 0.1% of the image. Inspect changes near the eyes and contact even when the average passes. The limits are specific to these poses and render settings.

The desk comparison also flags a mean absolute difference above 0.02 levels out of 255. In the kitchen, check that mean separately for two steps. The first compares the relative edit to a two degree absolute key in the original scene. The second compares that absolute pose to the source rebuild. Both steps also use the peak limit. The control keys exist in memory only, after the live render.

**Observed on Blender 5.3.0, 15 December 2026.** The three desk frames matched the selected images within one level. In the kitchen, relative pitch evaluated to 2.00000084 degrees. A two degree absolute key in the same scene reproduced the sparse 19 and 29 level differences at the mug and eye on 494 and 496. The handle and sampled finger positions matched exactly on all 57 frames.

In a fresh fit, the direct mean reached 0.0208 on 496. Rerendering each saved scene with four threads reproduced its images exactly. The absolute control and rebuild had identical evaluated mesh coordinates and object matrices on 496, but their pixels still differed. Mean differences were 0.0031 for the pitch change and 0.0189 for the rebuild. The direct comparison counted 133 pixels over one level. A single mean limit for both effects rejected this take. Keep the two measurements and inspect the images before attributing a difference to acting.
