# Editing a performance after import

Use a fresh private studio project and keep the original sequence. In Unreal 5.9 the same skeletal clip can support a second take with a layered FK Control Rig. No second FBX import is required.

## Rehearse one change

Keep the source hash, clip offset, display rate, orbit, camera target and HD interval fixed. Start with the unmodified stage. For each trial add just one of these fields to the existing Camera object and run the [managed dialogue workflow](dialogue-cloud.md) again. Use the same lease and omit the cast upload after the first successful save.

| Camera field | Example | Meaning |
|---|---|---|
| `head_y` | `[[0,0],[24,0],[38,-12],[47,-10],[64,3],[79,0],[149,0]]` | Degrees on the FK head control's local Y channel. Requires a clip offset and a compatible Head bone. |
| `focus_cm` | `[[0,520],[14,520],[37,222],[149,222]]` | Manual camera focus in centimetres. |
| `push_percent` | `14` | Ease toward the target by this percentage of the starting distance over the entire 150 frame orbit. |
| `lumen` | `true` | Request Lumen global illumination and reflections on this camera. Omit to reset. |

Supply two to 32 ordered pairs of shot frame and value. Frames run from 0 to 149 before trimming. Keep head keys within ±25 degrees, focus between 5 and 5000 cm and push between 0 and 30 percent. Use an explicit orbit angle for focus and push. A push moves the camera without refocusing it. Match focus to the changing subject distance when combining them.

To test a particle source, add a separate actor such as `"Mist": {"type":"spray","position":[90,-65,30],"size":0.5}`. This uses the bundled Niagara FountainLightweight template. The size sets uniform actor scale between 0.01 and 3. Check actual particle coverage in motion. A system count alone says nothing about visibility.

For a matched lighting trial add `--distance-fields` when starting a new blank worker. Both control and treatment share that startup setting. It writes the mesh distance field setting once before the editor starts. Existing projects and restored takes are excluded. Check the returned settings and camera overrides independently. A camera override does not change the global method variable. These observations cannot establish which rays or passes ran.

## Check persistence separately

On Mac, render a baked sequence and a second sequence with the seven head keys above. Force a save before closing Sequencer. Stop the editor, wait for the supervisor lock to release, start the same project and reopen the saved sequence by asset path. On the first attempt the channel list was incomplete on the opening tick. Inspect on a later editor tick. The hierarchy query that worked was `get_all_keys()`. The channel name included a numeric suffix. Read back the keys before rendering the existing sequence again.

In one 100 frame HD test all seven times and values survived. Across decoded RGB pixels the mean absolute difference was 6.49 levels out of 255 for the change in acting and 0.32 for replay. The largest frame means were 20.91 and 0.35 respectively. This demonstrates saved local replay with small image differences. It does not test transfer to another machine. The cloud workflow rebuilds each sequence from the approved stage and clip. Preserve the matching level too, since later stage changes affect bound actors.

## Compare rendered controls

On Linux UE 5.9 with a 4090, one private cast and one level produced separate 100 frame HD shots. The baseline had zero Control Rigs. The layered take had one and changed the turn while retaining the expression. The rack moved focus from the harbour to the face. The full push crowded the face. The fountain produced large, bright discs and changed the exposure. Removing the source and restoring the original camera recovered the original look.

For each pair, decode both movies to RGB at 480 by 270 and average absolute channel differences over all 100 frames. This includes compression and render variation. The repeated baseline measured 0.70 levels, the head adjustment 6.75, focus 4.50, push 22.76, spray 38.57 and Lumen 5.99. The camera reported both Lumen overrides, mesh distance fields and both allow flags were on, and global GI and reflection methods remained 0 and 2. Compare the light on the housing and water. A large difference alone is a poor selection criterion.

## Limits after review

The comparisons above used the engine default tangent mode. The shipped helper explicitly uses linear interpolation for focus and head channels to prevent overshoot between bounded keys. Curves may differ between the same key times. The spray has no controlled seed or dedicated warm-up. Do not expect identical particle paths.

The original trial omitted project configuration. [Portable replay](portable-replay.md) now records the studio mesh distance field flag separately. Managed publication remains blocked on workers started with distance fields until the return path is qualified.
