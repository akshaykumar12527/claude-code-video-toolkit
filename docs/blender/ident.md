# A logo and an ident

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

A studio prop of kind `logo` is an SVG in 3D: every filled shape becomes its own extruded, bevelled part in its
own colour, and beats can move the parts. With an `ident` shot, the dark stage and named sounds, that is a brand's
opening and closing ident from one spec. Like everything here it needs Blender, and nothing else in the toolkit
needs it. `examples/blender-ident` is the worked example: two idents for this toolkit's own mark.

```json
"set": {"kind": "studio", "stage": "dark", "palette": {"backdrop": "#0c111f"},
        "props": [{"id": "mark", "kind": "logo", "file": "assets/mark-parts.svg", "extras": ["caret"]}]},
"shots": [{"id": "open", "dur": 2.0, "type": "ident", "from": {"az": 14, "back": 1.035}}],
"beats": [{"at": 0, "do": "shear", "part": "mark.slash", "to": -20},
          {"at": "open+0.5", "dur": 0.17, "do": "shear", "part": "mark.slash", "to": 0, "ease": "in"},
          {"at": "open+0.667", "do": "hit", "part": "mark.slash", "sound": "clap"},
          {"at": "open+0.667", "dur": 0.4, "do": "grow", "part": "mark.play", "to": 1, "ease": "spring"}],
"sounds": {"clap": [{"file": "sfx/slate.mp3", "gain": 0.9}, {"tones": [98, 147, 196], "decay": 0.55}]}
```

**The prop.** A part's id is the shape's `id` in the SVG, or `p1`, `p2` in document order; a beat names it as
`"mark.slash"`. The logo stands on the floor facing the camera with its longest side `size` metres (0.3 unless
said); `depth` and `bevel` are in metres. `"lay": true` lays it on its back, and `"base": {"kind": "key"}` puts it
on a keycap in a plate that it can be pressed into. `extras` are parts the film needs and the finished mark does
not have (a cursor that turns into something): they are left out when the logo is measured and when the last
frame is compared with the mark. `parts` overrides one part: `{"play": {"color": "#ffffff", "material": "gloss",
"glow": 0.5}}`. The reader takes flat filled shapes (paths with curves and holes, polygons, rectangles, circles,
transforms). It does not read strokes, text, gradients or `<use>`, and says so in the check's notes: outline
strokes and text first.

**Materials** are `satin` (the default), `matte`, `gloss`, `metal` and `flat`. `flat` is the colour exactly,
whatever the lights do. The others are lit, and the dark stage's lights are set so a satin face reads as its own
colour.

**Brand colour.** A spec with a logo renders in the Standard view at exposure 0 unless its `look` says otherwise,
because the default view for films shifts a saturated colour. A part's own light is `glow`, where 1 is its colour
at full: past 1 a saturated colour clips toward white (the toolkit's blue turns cyan), so a brighter moment comes
from a `flash`, a `sweep` or `"look": {"bloom": {"strength": 0.6, "threshold": 0.8, "size": 0.5}}`, which adds the
glow after the render. Bloom is left out of transparent clips.

**Verbs.** A studio set's beats move a part (`"part": "mark.slash"`) or a whole prop (`"part": "mark"`, and a
phone, a card or a model too), from where it is to `to`, over `dur`, along an `ease`: `linear`, `in` (arrives at
speed: a fall, a snap), `out`, `in_out` (the default) or `spring` (goes a little past and comes back). A beat with
no `dur` is a jump, so a beat at 0 sets how the film starts.

| `do` | What it does |
|---|---|
| `turn` | Turns on a hinge: `to` degrees, `hinge` a spot on the part's box (`left`, `top`, `bottom_left`, `centre`, or `[u, v]`), `axis` `x` (a flap), `y` (a door) or `z` (in the logo's own plane) |
| `shear` | Leans one part with an edge staying put: `to` degrees from how it was drawn, `foot` the edge that stays (`bottom` unless said) |
| `grow` | Scales from a spot: `to` a share (0 is gone, and not drawn), `from` the spot |
| `move`, `sink` | Moves by `[right, up, toward the viewer]` in metres, or `sink` straight back by `to` metres |
| `press` | Goes down `depth` metres over `dur`, then springs back over `back` seconds (0 to stay down) |
| `show`, `hide`, `blink` | Visibility; `blink` goes on and off until `until`, off for `off` seconds of every `every` |
| `glow` | A part's own light, `to` 0 to 1 |
| `light` | Scales one of the stage's lights: `"light": "key"`, `"to": 0.2` |
| `flash` | A light in front of a part that comes on at `at` and dies away over `dur` |
| `sweep` | A light that crosses the face from `from` (`left` or `right`) over `dur` |
| `hit` | The moment something lands: a camera shake (`shake`, a share of the prop's width), a `flash`, and a sound |
| `sound` | Only a sound, at `at`; with `until`, a held tone is cut there |

Any beat can carry `"sound": "name"`. The sound goes on the beat's first frame (a `press` on its last, where the
key bottoms out), or at `"sound_at"`.

**Sounds.** `"sounds"` gives each name its layers: a recording (`file`, with `gain` and an optional `lowpass` in
Hz) or a chord (`tones` in Hz, with `attack`, `decay`, `hold`, and `beat`, a ratio such as 1.004 for a second,
slightly sharp voice). A recording is placed so the middle of its loudest 50 ms is on the event's frame, so a clap
with a soft lead-in still lands on the hit. The mix is written at one fixed gain (`"mix": {"gain": 0.65}`) and is
not normalised, so the same sound is the same level in every clip. Find recordings with `tools/sfx_search.py` and
keep their credit files beside them.

**The `ident` shot** films a prop square on, in the prop's own directions, so a logo lying on its back is filmed
from above. `az` and `elev` are the resting view (0 and 3 degrees), `"from"` and `"to"` (`{"az", "elev", "back"}`)
where the camera comes from by `settle` seconds and leaves for after `leave` seconds, `fill` the share of the
frame's tighter side the prop takes, and `"offset": [right, up]` moves the prop in the frame, as shares of it, to
leave room for a title or a wordmark. Where the move shows the prop from a side that does not fit the frame, the
camera stands back for those frames, so one spec works in 16:9 and 9:16.

**The dark stage** (`"stage": "dark"`) is a glossy floor in the backdrop's colour with no wall. `"floor":
{"rough": 0.6}` makes it matt, which a prop seen from above wants: a glossy floor then shows the lights
themselves. `"lights": {"key": 1.2, "fill": 0.5}` scales the stage's own lights.

**What `check` adds for a logo.** The frame a viewer is left with is the avatar, the favicon and the watermark, so
an `ident` shot is tested on it (`"mark": "end"`, the default; `"start"` for a closing ident, which begins on the
mark; `"none"` to skip):

- every part of the mark is where the flat SVG has it (to 1% of the mark's size) and on screen;
- no extra is still on screen;
- the lens is within 8 degrees of square on and the mark is not rolled;
- each part's face, read from the rendered still, is its own colour to within 10 (CIE76 Delta E): "slash reads
  #5ac8ff where the mark has #3771e0: lighter or clipped".

**What `render` adds.** Each `hit` is compared with the clip: the frame where the picture changes most, within
eight frames, should be the hit's own frame, because that is where its sound was put. A hit keyed a few frames
before what the eye takes as the impact fails, with the number of frames.

**Clips.** `render --clips --with-sound` writes one clip per shot with its sound in the file, for an ident that
plays by itself. `--clips --alpha` leaves the stage out, for an ident over any ground.

**Method** (how the two idents in the example were made):

1. Draw the mark flat first and test it with `tools/mark_sheet.py`. An ident cannot fix a mark that fails at 16 px.
2. Decide the move as one sentence with one sound in it ("the bar snaps to its lean and knocks the caret up into
   the triangle"). Write the timing as beats; put the `hit` on the frame the move lands.
3. Run `check` until the last frame passes, then render at half size (`--res 960x540`) and read twelve frames
   round the hit, not one still.
4. Make the fall heavy with the eases: a slow lean back (`in_out`), a fall that arrives at speed (`in`) a little
   past its mark, a `spring` back, and the thing it knocks up on a `spring` too.
5. Keep the hit's light inside what the colour can take: `glow` under 1, a `flash` under 1, bloom for the rest.
6. Render both shapes from the one spec with `--res`.

Learned while building it: a point light's reflection in a glossy floor is a hard blob, so a flash gives no
reflection of itself; an area light is dark behind its own plane, which draws a line across the floor as it
travels, so the sweep is a spot; screen-space reflections put a smudge of the logo on a far floor seen edge on,
so the dark stage's floor turns matt and takes the world's colour far off.
