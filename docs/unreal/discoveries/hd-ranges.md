# Plan HD renders across camera cuts

A camera may appear several times in one edit. Use one job per setup and keep the intervening frames. This avoids starting another render for every flash or reaction. Keep the [performance clock](performance-ranges.md) separate from the local sequence clock.

## Check the edit offline

From the repository root, try a 300-frame edit with an eight-frame insert and a return to the wide camera.

```python
from lib.unreal_studio.stage import plan_ranges

cuts = [(0, "wide"), (92, "detail"), (100, "wide"), (150, "next")]
starts = {"wide": 0, "detail": 0, "next": 150}
jobs = plan_ranges(cuts, starts, stop=300, before=6, after=2)
assert jobs == {"wide": (0, 150), "detail": (86, 102), "next": (0, 150)}
```

Cuts and setup starts are zero-based story frames at 30 fps. A setup starts where its sequence frame zero falls in the story. The --clip-start option indexes the source action, which can run on a different clock. Use a continuous story timeline without gaps. Count from the first story frame after any opening title. Insert any internal titles in the edit after planning the uninterrupted action. Give each change of lighting, lens or performance offset its own label. The planner checks that every cut fits its 150-frame sequence before adding handles. Only the handles can be shortened at a boundary. Check the actual animation length when creating the sequence. The planner cannot inspect the source clip.

## Test one insert

Restart the local supervisor with the updated editor code. Use a saved stage and the generated Arc name for the detail view.

```sh
uv run tools/unreal_controller.py --project "$PROJECT" render "$ARC" --profile hd --bounds 86 102
```

On Mac Metal with Unreal 5.9, a fresh local restore produced 16 native 1920 by 1080 PNGs numbered 0086 through 0101 in 7.4 seconds of queue time. The 30 fps preview also contained 16 frames. Use PNGs 0092 through 0099 for the insert. Preview frame zero corresponds to PNG 0086. Pass the first number to FFmpeg before the input or it can miss a sequence that starts late. Wait for the ready record before loading the stage. An early request during this trial failed before editing the project.

A 900-frame edit with 25 cut entries and 14 setups planned 1,109 frames including handles and gaps, down from 2,100 full-length frames. This measures frame count. Job startup and encoding also contribute to elapsed time. Check rendered frames against the draft, especially the first frame after a cut. Six frames of lead-in and two of tail are editing choices here. They provide no guarantee of identical exposure or temporal history.

Draft keeps the full shot. HD uses the [existing PNG settings](hd-review.md). The [linear EXR workflow](linear-exr.md) retains its fixed exposure requirement.
