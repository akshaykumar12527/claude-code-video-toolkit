# Sets: a kitchen, a living room, a pub, a video call, a fireside and a drawing room

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

A set that a lecture can be given in has a board, and says so in `lib/blender/boards.py`: where the board is, how
big, which way it faces, where its camera stands, where the door and the switch are. The lecture hall and the
fireside room are such sets; [lecture.md](lecture.md) has what a set needs for it ("The board is something a set
declares") and what the second one taught ("A second room: the fireside"). The fireside as a room, its dressing
and its light are at the end of this page.

## A kitchen

Set kind `kitchen` is a home kitchen at night round the desk room's table, chair and laptop: units with a sink
under a window, a fridge, a pendant lamp over the table. It adds a mug of tea to carry in and put down, a lid
that starts shut and is opened and shut by hand (`open_lid`, `close_lid` with `"by"`), and Claude: a beige CRT
on the worktop with a face on its screen, a tinfoil hat and two arms at a keyboard (`claude_type` gives a
`key_click` event per key, `claude_turn` turns him). The fields and a worked entrance are in the skill.

What building it taught, each now in the code or a check:

- **A lid is further off than a seated arm.** The far edge of an open laptop was 0.85 m from the shoulder of a
  character whose arm and hand reach 0.62 m. The first spec made up the difference with a 28 degree lean, and
  the check reported "3 cm into the table". That number was the measure's ceiling for a thin solid: both
  forearms and hands were through the table top, because hands hang from the chest and a lean takes them with
  it. Now the chest turns the reaching shoulder to the lid and leans only as far as the table's edge allows,
  solved from the reach on each frame; the fingertips take the lid's edge; and a hand lying on the table is
  held where it lies while the chest moves.
- **A set that replaces a piece of furniture keeps its edges.** The kitchen table was 10 cm deeper than the desk
  on the same centre, so its near edge was 5 cm nearer the chair than the fit's belly room allows for, and the
  chest was in the table at any lean. The table is deeper away from the chair now.
- **When a check says the same depth for many frames, find what is in the solid.** List the body's vertices
  inside its box by bone before changing anything: "the chest" was two forearms, then a hand still finishing the
  move before, then one little finger under a mug.
- **A beat that starts inside another's move** takes the hand from wherever it is on that frame, and the result
  is a one-frame jump or a hand left in the air. A hand's move runs about half a second past its beat.

What the first viewing taught ("I seem to be carrying a candle", and "some of the alignment is out"):

- **A prop is told by its outline, its colour and its size against the hand.** The first mug was a cream cylinder
  8 cm across, held from above with its handle inside the fist: a candle. Now it is 12 cm tall in the room's
  accent colour, with tea in it and a handle a hand fits, and it is held by that handle, out past the knuckles
  where a camera sees it.
- **What a hand carries needs its own checks.** The body's checks passed while the mug went through the table's
  edge: a carrying hand went to the thigh with the other one when he sat, and took the table's edge with it when
  he pulled the chair in. A carrying hand now keeps carrying through posture verbs and lifts clear of the table,
  and the check reports `carried_tilt_deg` (a full mug stays level) and `carried_through_m`.
- **A hand held one way in the room runs into the wrist's limit as the forearm swings**, and the mug tips with it.
  A hand that carries follows its own forearm and only stays level. An upright forearm has no level direction, so
  the elbow rises out to the side for a sip, as a drinker's does.
- **The straight line from the mouth to the table passes the shoulder.** The arm folded shut on the way and the
  hand swung right round. A hand with something in it comes down to where it carries first, and no point of its
  way is nearer the shoulder than a bent arm holds a mug.
- **Rotation keys are written in the order the verbs run, not the order of their frames.** Two neighbours can
  hold opposite signs of the same rotation, and the curve between them passes through zero: the hand spun 139
  degrees in six frames. Each carrying verb now ends by putting the hand's keys in order. On a frame between two
  keys the four numbers are not a unit rotation either; read without normalising, they keyed the hand a long way
  off for one frame. That was an old fault in every fitted hand, found by the new check.
- **A fitted face's brows are shaped, not slabs.** On a sculpted face a box read as a shelf over each eye, in the
  hair's colour, half hidden by the glasses. They taper, arch, follow the head, are a shade darker than the hair
  and clear the frames at rest. The clay cast keeps its slabs, which suit it.
- **Choose the camera for what the hands are doing.** Seated at an open laptop, a front `medium` shows a face
  over a lid: the lid hides the mug and both hands. A `closeup` turned to one side (`"az": -30`) shows the mug
  reach the lips, and a `side` shows the hand on the lid. `over_shoulder` is placed for the desk sets and lands
  under the kitchen table; `check` fails it, so read the contact sheet before believing a shot type.
- **A check that fails on one beat can be met by the spec while the rig catches up.** A full `sip` stretches a
  fitted sleeve past the limit (4.7x on Mara, limit 4); `"part": 0.45` raises the mug less far and passes. Say
  so where the spec lives (`examples/blender-kitchen` does), and never render past a failing check in something
  other people will copy.
- **Changing one beat moves the numbers of the next.** The same sip passed at one height in one shot and failed
  in another, because a `look` before it turned the chest. Run `check` after every edit, not after a batch.

## A living room, a pub and a video call

Two more sets, made for a short in which a wife on a sofa calls her husband in a pub. One character to a set
still holds: each end of the call is its own spec, and the two are cut together afterwards.

- `living_room`: a sofa where the chair stands, no desk, hands in the lap, a bright afternoon.
- `pub`: the kitchen's table and chair places dressed as a snug, with a pint of stout to hold in place of the mug.
- `phone`, `wag`, `lap`, `let_go` and `pick_up` with `"lift": false` are the verbs they needed; a `fixed` camera
  takes `"cam": "phone"` to look back at the face from the phone. Fields are in the skill.

What building them taught, each now in the code, a check or a rule:

- **A cartoon arm is short and a cartoon hand is big.** A phone asked for 36 cm from the eyes was out of reach
  of an arm 38 cm long from shoulder to wrist; the first build raised an error, the second put the phone beside
  the ear. `phone` now holds it as far out as the arm goes along the line asked for and reports the distance. A
  phone and a pint at their real sizes looked like a matchbox and an egg cup in a hand made for a cartoon, so
  both are sized to the breadth of the hand that holds them, never under their real size.
- **A camera at the phone is very close to a big head.** At 20 cm a 20 mm lens showed one eye and a nose. Hold
  the phone out as far as the arm goes (`"dist": 0.6` is clamped to the reach), use a 17 mm lens, and set
  `"clip"` so the fingers round the phone are not drawn across the frame.
- **Give a spec a shot that is never used.** A beat at 0 that puts a hand on a glass leans the chest and looks
  at the glass, then puts the head back where it was: the `look_at` before it was undone, and the first frame
  of the film had the hand still on its way. A one second shot at the head of each spec (`P0`) takes all of
  that; the film is cut from the shots after it.
- **A set with no desk needs somewhere for the hands.** Every character starts with its hands where a keyboard
  would be. A set says where its sitters' hands rest (`rest_pose = "lap"`) and the compiler lays them there on
  the first frame. Keyed on two frames, that start overwrote the phone hand on frame 2, so it is keyed on one.
- **A hand round a glass is on its side on purpose.** The check for a hand rolled off a table top (96 degrees)
  fired on the hand holding the pint. A hand's stretches on a glass are recorded (`side_spans`) and left out,
  as a hand on a mug's handle already was.
- **Look at a generated hand before writing a beat for one finger.** The open-hands model had its fingers
  joined by skin from knuckle to tip. Flat, and round a phone, they read as fingers. With the index raised and
  the rest curled, the skin between them stretched into a lobe the size of the palm. Look at the hands the fit
  made (a still of each, flat and in a `point`) before a finger wag or a count is written into a storyboard;
  if they are joined, make the open-hands picture again with gaps between the fingers, or act the beat with
  the whole hand (`wag` with `"shape": "open"`).
- **Hands asked for with gaps between the fingers come back fanned.** The second open-hands picture (an A-pose,
  hips up, "clear gaps of background between every finger") gave five separate fingers on each hand and a
  clean raised index, with one generation. At rest the same hands lay like a starfish: the little finger 20
  degrees off the hand's line. The rig now measures that and swings the fingers of a fanned hand back in, in
  every shape, to 9 degrees (`FAN`); hands made with their fingers nearly side by side (14 degrees on the
  other two bodies) are left alone, so their films render as before. A hand's breadth measured across fanned
  fingers is wide, and a phone sized by it came out the size of a tablet: give such a hand's phone a `scale`.
- **A `fixed` camera's lens is across the frame's width.** The shot types fit the lens to the longer side, so
  in 9:16 a `medium` at 45 mm and a `fixed` at 45 mm are different pictures: the fixed one is 1.78 times as
  wide. To copy a `medium`'s framing into a `fixed` shot in a vertical film, multiply the lens by 16/9.
- **A new pair of hands is a side job.** The body, its joints and its face do not change, so a second agent
  made the picture, the model and the fit into a new file (`fit-hands2.json`, a new `.blend`, a new cast file)
  while the film's sets were being built, and the film changed one line to use it. Never fit over the file a
  proven character is in.
- **A lamp inside its own shade makes the ceiling shimmer.** The pub's wide shots failed the flicker check on
  the ceiling, the beams, the shelves and the mantel at once. Four guesses were wrong, each a render: more
  samples (96 changed nothing), the camera's drift, the depth of field, and screen-space ray tracing (off, the
  picture looked the same and one test passed by chance). A metal disc for a mirror did flicker on its own (48
  levels, nothing to reflect), and making it glow set the shelves beside it going. What found the cause was
  the difference between two neighbouring frames, multiplied by eight: it was all on the ceiling over the
  pendants and round the fire. A point light 6 cm under a shade, with a soft shadow, has that shadow drawn from
  a different handful of rays on every frame. Lights that sit inside a shade or a hearth now cast no shadow
  (`use_shadow = False`); the key and the window still do. When many still objects fail the flicker check on
  the same frames: measure one region's mean brightness frame by frame at full size (a half-size draft hides
  it), then look at an amplified difference of two frames before changing anything. `"look": {"raytracing":
  false}` is there for a room that still shimmers.
- **When a hand looks wrong, print the angles before reading more pictures.** Four rounds of stills were spent
  on a wrist that looked bent double. The wrist was 42 degrees from the forearm, as asked: the picture was an
  upright hand with a lobe of stretched skin over it.
- **Frame the prop clear of the captions.** A pint that matters to the joke stood in the lower third of a 9:16
  frame, where burned captions go. Decide the caption band first (above the Shorts interface, below the faces)
  and aim the camera so the prop and the hands sit above it.

## A fireside, and dressing it for Christmas

Set kind `fireside` (experimental) is a sitting room on a winter evening for the lecture format: a blackboard on
a stand beside a fireplace, a window on the night, an armchair, a door in the side wall. `"dress": "christmas"`
adds a tree with fairy lights and a star, presents, stockings, a garland, a wreath and snow past the window. The
room is `lib/blender/fireside.py`, the props `lib/blender/festive.py`, the colours `lib/blender/fireside_look.py`.
The fields are in the skill. What building it taught:

- **Lay a room out from the thing the film is about, and scale it from one empty.** The hall multiplies every
  number by the presenter's scale by hand. The fireside's board plane is y = 0, the room is written in metres for
  a 1.75 m presenter, and every mesh hangs from one empty whose scale is the presenter's. A prop is then written
  once at its real size (`festive.tree(parent, loc)`), and the board, which the stage has already scaled, lands
  where the room's own numbers put it. Lights are not children of that empty: a light's power does not scale with
  an object, so the room places each one at the scaled point and gives it its watts times the scale squared.
- **A prop says what it gives the room, not only what it draws.** Each of `festive.py`'s functions returns its
  objects, its lights, its `emitters` by name in the order they come on (`string0` to `string3`, then `star`) and
  a `region`, the box round what it moves on purpose. The room puts the emitters in banks of `kit.Lamps`, scales
  the lights and lists the regions for the flicker check, and never reaches into a prop.
- **Two things can dim one bulb if they own different things.** `kit.Lamps` keys a material's emission strength
  in steps (on or off), and makes every curve on that material a step. A twinkle keyed on the same material
  would become steps the moment the room banked it. So the twinkle is keyed on each bulb object's own colour,
  smoothly, three or four objects to a string out of phase, and the bulb material reads that colour (an Object
  Info node). Neither undoes the other. A light whose power is keyed (the fire's) is made brighter by scaling
  its keys (`festive.scale_light`): setting the number is undone on the next frame.
- **A brand's colours are four roles, not a list of every surface.** `"palette": {"brand": {"field", "field2",
  "accent", "accent2"}}` puts the fields on the walls, the board and the rug, the accents on what a room dresses
  in (the chair, the stockings, the ribbons, the baubles, the bulbs), and mixes the neutrals (floor, wood, white
  paint) toward the field so they sit with it. A fire stays the colour of fire and a tree stays green: they are
  things, not branding, and a palette can still name `fire` or `tree` itself.
- **A small board shows more of its presenter, so the cover limit is the set's.** At the hall's 4 m board the
  presenter hides under a tenth of it. A board that fills the frame in a sitting room is under 3 m wide, and a
  presenter seen from the chest up hides a seventh of it. The first try kept the tenth by raising the board
  until only a head showed, which lost the hands. The set now declares `"cover"` (a fifth), and the lecture's
  layout keeps the presenter's corner of the board clear, as it does in the hall.
- **What stands in front of a fire hides it.** Three stockings across the mantel covered the flames from every
  camera. They hang in pairs over the jambs.
- **Lights close under a ceiling paint a shape on it.** The presenter's key and top lights, a metre under a 3 m
  ceiling, drew a hard bright wedge across it. The ceiling is left out of those lights (light linking, as the
  hall leaves its back wall out of the top light) and takes the lamps' fill alone.

### A fire that reads as real

The modelled flames (`festive.fire`) read as a cartoon beside a fitted face in a close shot. `"fire": {"video":
"fire-loop.mp4", "brightness": 1}` in a fireside's `"set"` plays a clip of a real fire on a card that fills the
firebox instead, round and round, and keeps the light that wanders. What made the clip:

- Two LTX-2.3 clips from "realistic log fire flames ... isolated on a pure black background, locked-off static
  camera" (8 s, 768x512, about $0.10 each). One looked down on the fire from above and read wrong at eye level;
  the other was straight on. Pick the one shot from the height the camera will see it from.
- Cropped square (the clip had a firebox wall down one side), set to the film's fps, and made a loop by
  crossfading its first 1.5 s over its end (6.5 s). A clip plays one frame a scene frame, so it is made at the
  film's fps.
- The card is unlit emission (`kit.media`), cast no shadow, and sits in the box the flicker check does not read.

## A living room with a TV over the fire

Set kind `drawing_room` (experimental) is a second Christmas room, built on the fireside: ink blue panelling, a
fireplace in a chimney breast with a TV over it, bookshelves, a bay window with the tree in it, and a brown
leather sofa against the wall that faces the fire. The TV is the room's board: `"board": {"image": file}` takes a
picture or a video, and `"cam": "board"` fills the frame with it. It began as a drawing room with a projection
screen on a tripod; four rounds of review of a greeting film turned it into this (the name of the kind stayed).
The room is `lib/blender/drawing_room.py`; its colours are the `drawing_room` entry of `fireside_look.ROOMS`.

```json
"set": {"kind": "drawing_room", "lights": "off", "kindle": 2.2,
        "chair": {"at": {"board": [960, 3.05]}, "facing": 180},
        "board": {"image": "tv.mp4"}, "pictures": ["/abs/one.jpg", "/abs/two.jpg"], "open": true}
```

- `"chair"` at `{"board": [960, 3.05]}` facing 180 is the middle of the sofa, looking at the fire and the TV.
- `"pictures"`: up to three image files framed over the sofa with tinsel on them (two more go on the side
  walls). They are in the lamps' bank, so they are dim until the lamps come on.
- `"open": true` leaves out the front wall, for a camera that stands behind the sofa. Render those shots from a
  second spec that is the same but for this key; every other shot keeps the wall, which is what lights the room.
- The one prop is a `remote`: `{"do": "hold", "prop": "remote"}`, then `point` aims it and `{"do": "click"}`
  presses its button with the thumb (the button flashes; event `remote_click`).
- `{"do": "lights"}` with no `"by"` brings the tree on string by string, then the star, then the lamps, with no
  switch pressed. `{"do": "lights", "dim": 0.3, "dur": 1.2}` turns the lamps down to that share (0 is off) or back
  up, and leaves the tree lit (event `lamp_dim`).

### The rich finish: what things are made of, and things from a real house

A room of beveled boxes in flat colours reads as a toy. `"finish": "rich"` (the default; `"flat"` is the room as
it was) changes three things and no layout, so every camera of an earlier film still works.

- **Surfaces** (`lib/blender/surfaces.py`): leather, wood, planks, cloth, pile, plaster, stone, brick and metal as
  node materials in object space, with no image files. `surfaces.dress(plan)` takes the names of materials a set
  has already made. Keep any pattern coarser than 6 mm or it shimmers when the camera moves. Sheen on a rug's pile
  washed it pale, so pile has none.
- **Light from the lamps you can see.** The floor lamp, table lamp and sconces are brighter and cast shadows; the
  three lights on the sitter and the fill off the ceiling are turned down. A light's share is applied as the light
  is made (`LIGHT_SHARE`), because a dark room keys every light from the energy it had then.
- **What it costs.** A 1080p frame of the rich room takes about 3.5 s where the flat room took 2.5 (EEVEE, 32
  samples, an M-series laptop). Shadow jitter on the lamps took that to 8 s and the picture looked the same, so it
  is off. Time one frame with each setting turned down in turn before a long render: the cost was in one switch.
- **Soft seats** (`lib/blender/upholstery.py`): the sofa is three seats of rounded cushions with piping, scaled to
  the room, and two armchairs stand by it (`"armchairs": false` leaves them out; the left one goes when a chart is
  set, since the presents stand there). The old sofa was never scaled with the room: its seat was 0.6 wide under
  a sitter 0.93 wide. A cushion the sitter touches is given 6 cm in `solids()`, since a body sinks into one.

`"ornaments"` stands things in the room. Each has `"on"` (`mantel`, `sideboard`, `table`, `rug`, `sofa` or
`armchair`), `"x"` and `"y"` in metres from the middle of that place, `"turn"` in degrees and `"height"`:

```json
"pictures": ["a.jpg", "b.jpg", "c.jpg", "side-left.jpg", "side-right.jpg"],
"ornaments": [{"clock": {"face": "dial.jpg", "hands": [10, 9]}, "x": -0.6},
              {"photo": "family.jpg", "on": "sideboard", "frame": "dark", "turn": -12},
              {"model": "toucan.glb", "x": 0.7, "height": 0.3, "turn": -90},
              {"pint": 0.5, "on": "table", "x": 0.3}, {"laptop": {"logo": "logo.png"}, "on": "table"}]
```

- Paths in `"pictures"` and `"ornaments"` are resolved against the spec's folder, and a missing file fails the
  check. Pictures four and five hang on the side walls.
- `"photo"` frames are `silver`, `gilt`, `dark` or `wood`. A photo of a photo carries the glare of the room it was
  taken in: ask for the original file.
- `"model"` is a GLB, scaled to `"height"`. One photo of an ornament makes a usable model in two minutes with an
  image to 3D service (Tripo was used here); turn it to its best side, since the back is guessed.
- `"pint"` is how full the glass is. The beer is the glass's own shape up to its level and only the empty part
  above is clear: a clear shell over black read as frosted white.
- `"laptop"` on the table turns to whoever sits on the sofa. `"screen"` is a picture or a clip; `"logo"` is a
  picture with a clear background for the lid, which the toolkit does not ship.
  Until 10 Dec it stood half a turn out, its screen to the fire: it was seen only in a shot from behind the sofa,
  where the lid's back and its logo faced the sitter. Look at a thing that has a front from the sitter's side.
- **Tall things on the table go in the middle of its depth.** A camera on the sitter looks across the table from
  the fire side, so a glass or an open lid at the sofa's edge stands in the bottom of that frame, cut off.
  Tilting up to lose them loses the hands and the pet; tilting down shows the lid's back, bright with the fire,
  over the shins. About 20 cm back from the sofa's edge, with the lid at `"open": 100`, they are in reach and
  under the frame. A mug is short enough to stay at the edge. Try places on stills of the film's own cameras
  (a spec of one short `fixed` shot a camera, lights on, through `check`: 30 s a try) before any long render.

### A sitting pet that is alive

`"alive"` on a `"model"` makes a sitting animal breathe, blink, glance about, flick an ear and move the end of its
tail (`lib/blender/creature.py`). The model stays one mesh from one photo: a few bones and two shape keys are
fitted to points you name on it. It does not walk or change pose; that needs a four-legged rig, which the toolkit
does not have.

```json
{"model": "cat.glb", "on": "sofa", "height": 0.42, "turn": -90,
 "alive": {"neck": [0.27, -0.15, 0.64], "head": [0.30, -0.15, 0.83],
           "eyes": [[0.408, -0.139, 0.808], [0.339, -0.043, 0.80]], "eye": 0.026,
           "ears": [[[0.30, -0.225, 0.89], [0.352, -0.253, 0.99]], [[0.215, -0.075, 0.9], [0.205, -0.036, 0.976]]],
           "chest": [0.2, -0.14, 0.45], "tail": [[-0.2, 0.15, 0.07], [-0.48, 0.31, 0.04]],
           "looks": [{"at": 3.0, "to": "sitter", "for": 3.0}]}}
```

- The points are in the model's own space once imported, in units of its height, from the middle of its footprint
  on the floor. Find them by rendering the model straight on in an orthographic view with a grid over it, reading
  the pixel of each eye and ear, and casting a ray from that pixel onto the mesh. Finding eyes by their colour in
  the texture found seven vertices and was no use.
- Every part is optional: leave out `"tail"` and nothing is made for it.
- `"looks"` turn the head `"to"` the `sitter`, the `fire` or a point `[x, y, z]` of the room, at a second of the
  film, and back after `"for"` seconds. The turn goes round the upright first and then up or down (18 degrees at
  most): the shortest turn rolled the head onto its side.
- The idle movement is short loops of different lengths, each repeated by a Cycles modifier on its curves, so it
  needs no frame range and never visibly restarts. The film's own looks are keyed on a second bone under the head.
- The blink moves the skin over the eye down to the lower lid, which drags the texture with it. On a tabby that
  reads as a closed eye; on a face with strong markings over the eye, check it close.

### A film in this room: one timeline, three specs

The greeting film (three minutes) is not a lecture. It is one list of shots and beats written out by a script
as three specs that differ only in which shots they render (the rest are `"built_only"`): the room, the room with
`"open"` for the two moves behind the sofa, and a small one of the sitter alone from the front for a circle over
the TV's slides. The TV plays one Remotion clip as long as the film, timed in the film's seconds, so a push that
lands on `"cam": "board"` cuts to that same clip full frame with no jump. `render --clips` gives a clip a shot,
so a fix renders one shot again, and ffmpeg joins them with the voice and the sounds from `events.json`.

- **Check time grows with the timeline.** A 177 s spec took 11 minutes to check, each of the three times. Get
  the framing right on a short spec of stills first. A second film in this room ran eleven minutes, and each
  spec built that whole timeline twice (the check, then the render's own build): about 45 minutes a spec before
  a frame was drawn. Put both builds in the estimate.
- **A lecture's camera rules do not fit.** Moves here fail "board off the frame" and "presenter off the frame"
  by design (an opening that starts behind the sofa, a push that leaves him behind). They were rendered with
  `--force`; read the rest of the report by eye.
- **A move's own path swings wide.** The default craning path arrives along the end camera's axis. `"path":
  "line"` on a move goes straight from one camera to the other, which is what a push into a TV wants.
- **Hold small words until the push arrives.** A line of 60 px type on the TV is unreadable while the camera is
  still in the room. The first, large line may show during the push; the rest wait for the frame it lands.
- **A light that is on from the start glows in a dark room.** Face pictures on the tree and the pictures over
  the sofa were bright in the dark opening until they joined a bank of lamps (`lamps.add(bank, material, dark)`).
- **An effect that arrives late must be absent early.** The frost's haze was on the window from the first frame,
  so the opening and the cut to the snow showed a white pane two minutes before the words were drawn. `"forms"`
  on the frost is the seconds it takes to form before its first line; until then the glass is clear. It was seen
  only by putting the new opening beside the approved one, so compare a re-render with the last cut that was liked.
  The other end is `"melts"`: the second the frost starts to go, over `"melt"` seconds, with its words gone half
  way through. Words left on the glass were still being read under the carol, so melt them in a shot that looks
  elsewhere and every later shot of the window needs drawing again (here the two carol shots and the ending).
- **`"built_only"` shots used to be drawn by `render --clips`.** With no `--shots` every shot was rendered, so
  the first of the three specs drew the TV's stretches for nothing (45 minutes) and the second began the whole
  film again without its front wall. `render` now leaves them out by itself; `--shots` still renders what it names.
- **Keep finished frames out of a restart.** `--shots X` clears and redraws X. To keep a shot whose frames are
  done when a render is stopped, encode its clip from `frames/X` with ffmpeg and render the others.
- **A cut that works is not the end of the check.** `qc.py --render` flagged a slide that sat still for 12 s
  under a talking circle; the circle moving does not make the picture move.
  The fix was to bring a card's phrases in on the words that say them and count each number up as it is said.
  The check still reports the stretch, because it reads any region that holds for a few seconds beside one that
  moves as a clip that ran out. Measure it instead: outside the circle the longest hold went from 12 s to 1.3 s.
- **Join clips by frame, not by length.** A clip starts on `round(start * fps)` of the film and ends on
  `round(end * fps)`. A join that cut each clip to its length in seconds rounded every shot up to a frame, and over
  36 shots the picture ran 0.36 s behind the sound, enough to see on a mouth. Count each shot's frames from the
  film's start (`-frames:v`), then compare where every shot begins in the joined file with the timeline.
- **A look at the camera goes to the lens of the shot it ends in.** A look given before a cut, and finished before
  it, aims at the old shot's camera, so the next close shot shows a profile. The film's last line was said that
  way for two cuts. End the look a frame inside the new shot.
- **Save every cut under a dated name.** `qc.py --render --fix` writes `<name>.loudnorm.mp4` beside its input, and
  a second run wrote over the only full-quality copy of an approved cut. The join now writes a dated file and
  copies it to the working name.
- **A mouth check needs a tight crop.** Movement in a box round the face follows gestures and head turns more than
  speech. A strip of the mouth alone at 10 or 30 frames a second, read against the voice's loudness in 50 ms
  steps, shows a word a few frames out.
- **A fitted seat is fitted.** A wider, softer sofa cushion failed "body 3 cm into the seat". The sofa is built
  round the fireside chair's own seat box.
- **`--skip-check` needs a check of that spec, and a stopped render throws it away.** The shot list a render
  reads is `checks.json` in its own out folder, so each of the three specs wants a `check` of its own before a
  render with `--skip-check`: a check of the room spec is no use to the other two. A render also deletes
  `checks.json` as it starts and writes it again at the end, so a render that is stopped has none, and the next
  one must check again. For a long unattended run, leave `--skip-check` off and pass `--force`: the check costs
  one more build and the run cannot stop on a missing file.
- **Time a film on its widest shot, not one close shot.** One close shot of the rich room drew at 3.5 s a frame;
  the whole film averaged about 5, with the wide shots of the carol the slowest, and each spec's check and build
  added half an hour. The estimate of the room spec was out by an hour and a half.
- **A clip from outside wants the film's range and tags before a join that copies.** Two supplied clips in the
  eleven minute film were full range (`yuvj420p`, BT.601 matrix) and the rendered shots are limited range,
  BT.709. Joined with `-c copy` the file changed range in the middle, and reading a frame by its number failed
  after the change. Nothing warns: in a test on FFmpeg 9.0.2 the same kind of join was written and seeked
  without an error, and `ffprobe` on the joined file's stream reported the first part's values only. So read
  each part before the join, or the joined file frame by frame (`-show_entries frame=pix_fmt,color_range`).
  Convert a supplied clip as it is cut in:
  `scale=W:H:in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p,`
  `setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709`, with the tags set to the ones
  the shots report. The `-color_primaries` and `-color_trc` output options left both tags unknown in that
  test; `setparams` set them.
- **Several films from one join.** A showing wanted three: one with gaps for a live speaker, one with a recorded
  clip in one gap, one with both. Cut the shots once and swap only the gap's part. Give the film with nothing in
  the gap its own mix, with that clip's sound at volume 0 through the same gain and limiter, so all three are
  the same length to the frame and one timings file serves them.
- **After a fix to one slide, prove that nothing else moved.** One slide of the clip the TV plays was corrected
  and the clip rendered again. Checksums of the old and new clip differ on every frame, since two encodes are
  never the same.
  PSNR for each frame (`ffmpeg -i old.mp4 -i new.mp4 -lavfi psnr=stats_file=psnr.log -f null -`) showed a
  difference only in the 57 seconds of the slide that changed. Then check the frame count and the edges of each
  gap again.
- **Replace a delivered file by copying to a temporary name, comparing, then renaming.** Somebody may be
  uploading the old one, and a rename on the same disk happens whole or not at all.
- **A point's aim wants `out` of 0 or more.** An aim behind the board's wall gave a camera that looked the wrong
  way.

Four more keys of its `"set"` put what a talk would show on a screen into the room itself. Each takes `"at"`, seconds into
the clip (left out: there from the first frame; `false`: not there yet, for a clip from before it appears):

| Key | What it builds |
|---|---|
| `"cards": {"items": [{"image" or "video", "title"}], "at": [..], "hold"}` | up to five cards on the mantel; each opens on its own second and its picture or clip plays inside |
| `"faces": {"people": [{"image", "label"}], "last": "you?", "at", "step", "rows": [3, 4, 5, 6]}` | a bauble on the tree for each face with a name tag, a row at a time, and a gold one with no face. `rows` (optional) says how many hang in each row, top first |
| `"chart": {"data": [["Jan", 60], ..], "accent": ["Mar"], "at", "step"}` | a stack of presents for each value in a row on the rug; an accent's are gold with the number on a tag |
| `"frost": {"lines": [..], "font", "at", "step", "size", "forms", "melts", "melt"}` | words in the frost on the alcove window, a line at a time; `"forms"` is the seconds the frost takes to form before the first line (unsaid, the window is frosted from the start); `"melts"` is the second it starts to go, over `"melt"` seconds (2; unsaid, it stays) |

Events for sound: `card_open`, `bauble_row`, `present_drop`, `frost_line`. What building it taught:

- **A room built on another overrides its places, not its machinery.** This room is a subclass that
  replaces the shell, the hearth, the windows, the furniture, the screen and the lights, and keeps the fireside's
  banks of lamps, the kindle and the light linking. The compiler lists rooms built on
  the fireside (`FIRESIDES`) for the keys they share.
- **A camera given in the board's measure counts x from the board's middle.** `{"hall": [x, out, z]}` with the
  room's own x put every first camera 1.55 m to the right: one was inside a wall, and its still was black.
- **A shot named after an object writes no still.** `mantel` again (see the lecture page). The test shots are `S1`
  to `S7`.
- **A card that opens sideways lies over the card beside it.** Five cards 42 cm apart, each 30 cm wide, each
  cover swinging 158 degrees to the left. They fold along the top now and the cover goes over the back.
- **A glazing bar goes through the middle of every line.** A sash with words to be drawn in its frost is built
  as one pane.
- **Baubles for faces hang from the widest the tree is near their height.** At the tree's own radius at that
  height the lower rows were inside the hem of the tier above. Rows are as wide as their baubles need (27 cm
  apart), fewer in the top rows.
- **Smooth alpha for frost.** The default draws alpha as a pattern of dots that changes on every frame;
  `surface_render_method = "BLENDED"` draws it smooth.
- **Light that is drawn is not a thing in the way.** An object a set marks `see_through` is passed through by the
  cameras' checks and still drawn (the first version's projector beam needed it).
- **Two parts of one prop can share a plane for a single frame.** A card's cover and its back were the same
  size and hinged on the same line, so their top faces lay in one plane on the frame the cover swung past
  upright, and the check failed the shot. The cover is a hair narrower and shorter than the back.
- **Test a list with one thing in it.** The rows of faces were laid out by taking baubles away from a full tree
  of sixteen; three faces left it taking from rows that had none to give, for ever, and a proof sat at full CPU
  for half an hour with an empty log. Rows are now filled from the top.
- **A `move` still has to hold the whole screen.** That rule is the lecture's (a move lands on the board). In a
  room where the props carry the talk a move to a card or the tree leaves the screen, so those are `fixed`
  shots for now.
- **Proof, on five bodies seated through a dark start, the switch and the four effects:** Mara, Orla and the
  clay cast pass. Conal and Nell stretch 4.1 at the switch press (limit 4.0), as they do in the fireside: the
  rig's seated reach, not this room. Orla's fingertip was 1 cm short of the fireside's switch here, so this
  room's is 3 cm nearer the chair. The fireside's own four proofs give the same results before and after.

**The faces on the tree are laid out for a camera straight ahead.** From 20 degrees to one side the far end of each row overlaps and
names are covered. Turn the set about the trunk towards the camera, bring it about 20 cm out so that no branch cuts a picture, and check
the last frame of the closest shot with every tag in it.

**Switch a card on and off with constant keys.** A picture shown by keying its scale from 0 to 1 and back shrinks through the whole
shot if the keys are eased. One still in the middle doesn't show it. Render the first and last frame of the shot too.
