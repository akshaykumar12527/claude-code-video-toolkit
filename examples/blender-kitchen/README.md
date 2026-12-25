# Tea first (a fitted character in the kitchen)

A 27.6 s film from `spec.json`, with a character made from a generated 3D model in place of the clay cast. Mara
comes through the door with her tea, crosses the kitchen, sits, puts the mug down by its handle, opens the laptop,
takes the mug up again and drinks, while Claude the CRT types on the counter. Eight shots, twelve beats.

Mara is invented and nobody's likeness. Her model lives in `tests/fixtures/blender-fitted`, so this runs from
the repo alone.

```bash
# 1. seat her model on the rig (8 s): writes out/mara-fitted.blend, which mara.json names
uv run tools/blender_render.py fit --model tests/fixtures/blender-fitted/mara.glb \
    --fit tests/fixtures/blender-fitted/fit.json --out examples/blender-kitchen/out/mara-fitted.blend

# 2. build the scene, verify every camera and the body, write a contact sheet (30 s)
uv run tools/blender_render.py check examples/blender-kitchen/spec.json

# 3. render (about 25 min on an M4: a fitted character in a lit room is 2.2 s a frame)
uv run tools/blender_render.py render examples/blender-kitchen/spec.json
```

Needs Blender 4.2 or later (`uv run tools/blender_render.py doctor`). Output lands in `out/` (gitignored):
`contact_sheet.png`, `checks.json`, `scene.blend`, the film.

What it shows:

- **A character from a model.** `mara.json` is one line: a `model` fitted to the shared rig. Every verb the clay
  cast has works on her, and she has a face and fingers of her own.
- **On her feet.** `open_door`, a `walk` that bends round the table (`"curve": true`), `sit_down`, `pull_in`.
- **A thing in the hand.** `carry` holds the mug by its handle and keeps it level through the walk and the sit;
  `put_down`, `pick_up` and `sip` do what they say.
- **The body is checked, not only the cameras.** `check` measures a hand inside the body, a limb through
  furniture, a sliding foot, a missed touch, a stretched sleeve and how far the mug tips (9.3 degrees here,
  limit 12), and fails the spec before a frame is rendered.
- **Cameras by type, and by hand where the type does not fit.** `full`, `wide`, `side` and `closeup` are placed
  round their subject; `check` swung the `side` camera 24 degrees because a cupboard was in the way. The walk,
  Claude and the last two-shot are `fixed` cameras, put where the spec says.

Two things this spec works round, both worth knowing before you write your own:

- **The sip is half height (`"part": 0.45`).** Raised all the way, Mara's sleeve stretches past the check's limit
  (4.7x against 4). The check is right and the rig is not finished here; a lower sip reads as a sip in a close-up.
- **The sip is a `closeup` turned 30 degrees (`"az": -30`).** From the front (`medium`) the laptop's lid hides
  the mug and both hands, and `over_shoulder` is a desk shot that lands under this table (`check` fails it).

## The same kitchen, another body

`spec-conal.json` is a second film in the same set: "An ordinary evening", 27.5 s, with the toolkit's author as
the character (a caricature he shares, in `tests/fixtures/blender-fitted` beside Mara). He walks in whistling
with his tea, sits, puts the mug down, opens the laptop and starts to type. It is the opening of the toolkit's
own trailer, without its voice.

```bash
uv run tools/blender_render.py fit --model tests/fixtures/blender-fitted/conal.glb \
    --fit tests/fixtures/blender-fitted/conal-fit.json --out examples/blender-kitchen/out/conal-fitted.blend
uv run tools/blender_render.py check  examples/blender-kitchen/spec-conal.json
uv run tools/blender_render.py render examples/blender-kitchen/spec-conal.json   # writes out/spec-conal/
```

The two specs are not one spec with the name changed, and that is the point of having both. Mara's film fails
on his body by a hair (the sleeve at 4.1x while he sits with the mug) and his passes; each film was timed on
the body that plays it. A rig is proven by running one spec on two bodies (`docs/blender/characters.md`, "Refining a
rig"); a film is finished on one.

Method and format: `.claude/skills/blender/SKILL.md`. How a model is fitted, and how a film like this is made
over several sessions: `docs/blender/film-over-sessions.md`.

## Test a fitted grip

[grips.json](grips.json) contains two experimental left hand calibrations.
Each belongs to a specific fit, table layout, frame rate and action.
The example keeps its original poses unless you add a calibration.

For Mara, fit the model as above. Make a separate spec from the
example and check it in a separate output directory. From the toolkit root
with Blender on PATH, run

```bash
mkdir -p scratch/mug
uv run python - <<'PY'
import json
from pathlib import Path
p = Path("examples/blender-kitchen")
spec = json.loads((p / "spec.json").read_text())
spec["cast"][0]["from"] = str((p / "mara.json").resolve())
spec["set"]["mug"]["grip"] = json.loads((p / "grips.json").read_text())["mara"]
Path("scratch/mug/spec.json").write_text(json.dumps(spec))
PY
uv run tools/blender_render.py check scratch/mug/spec.json
blender -b --factory-startup --disable-autoexec scratch/mug/out/scene.blend \
  --python-exit-code 1 -P examples/blender-studio/mug_contact.py -- \
  mara_body 364 467 468 523 --check-faces
```

The second calibration is for the 30 fps pickup, two sips and release in
`test_a_mug_is_taken_by_its_handle_drunk_from_and_put_down_level` in
[the spec tests](../../tests/python/test_blender_spec.py). For that study, add
`"skin_smooth": 20` to the fitted character in `cast` to bring the
[skin stretch](../../docs/blender/discoveries/grasp-contact.md#correct-skin-stretch-after-posing)
within the compiler limit. The [revised finger poses](../../docs/blender/discoveries/grasp-contact.md#separate-the-fingers-during-the-reach)
also extend the withdrawal. Check the hand against the chest during
the short sip and at rest. The longer
`spec-conal.json` uses a different action.

The [grip measurements](../../docs/blender/discoveries/grasp-contact.md#calibrate-a-fitted-grip)
describe the controls, failed attempts and limits.
