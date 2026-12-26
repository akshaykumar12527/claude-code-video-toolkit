# A lecture: a presenter at a board (experimental)

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

`templates/lecture` is a presenter rendered in Blender standing at a chalkboard Remotion draws: the board, the
chalk and the windows the camera goes into are `lib/lecture`, and the presenter is one transparent clip a segment
from `tools/lecture.py`. A lecture is its script, `lecture.json` (per segment: a heading, what is chalked on which
words, the windows, the acting) and the timeline the tool writes from the audio; the template's README is the
walkthrough. It was lifted out of a nine-minute sprint review and made generic in one session; what that took:

- **The hall is sized by its presenter**, as a desk is by whoever sits at it. A fitted model's height over a
  lecturer's (1.75 m) scales the board, the table and the lights (the clay cast, which the hall was built round,
  keeps it as built). In the first lecture the author's body, 2.25 m as fitted, stood in an unscaled hall and hid
  15% of the board from the board camera; Mara, 1.65 m, hid 5%. Scaled, they hide 7.8% and 6.0%, and `check`
  fails a clip over 10% (`board` in `checks.json`: `share`, the `box_px` the presenter ever reaches, `head_px`,
  `outside_window` for a hand that leaves the clip's window). Place things by the board, not in metres:
  `"cam": "board"` frames the board edge to edge, `{"board": [u, v]}` is a board pixel for a target, and a cast
  member's `"at": {"board": [u, out]}` stands them in front of column u, `out` metres from the wall in the hall's
  measure. The same numbers then stage any body.
- **Joins inside a move, not on a stance.** The first lecture's fourteen clips each began and ended in the same
  neutral stance, looking at the lens, so every join read as a reset. Now the turn to the next heading starts in the
  old clip and the new clip starts inside it: both clips key the same beat at the same frames of the film (each
  spec's `clock` is the film's), and the held part of a turn depends only on its target, so both poses agree.
  A character's stance is keyed on a spec's first frame, so a move cannot start before it: a clip that starts
  mid-move has a lead-in shot (`pre`) that is built and not rendered (`render --shots`). `tools/lecture.py check`
  compares every body vertex and the face at each join: 0.2 to 1.2 mm on two bodies. When the next segment opens in a window, the
  carried move is a gesture to the hall (a turn would show the inset a profile), and a gesture says nothing of the
  head: the first lecture to do this left each clip's head where its own earlier beats put it, 72 mm apart. Both
  clips now look at the lens as well, twice (a look aims from where the head is, which the neck moves), the second
  landing on the join's frame, and the join measures 0.0 mm.
- **A free hand turns no further than its cuff takes.** See the next section.

## The board is something a set declares

The lecture format was built in the lecture hall, and the board was the hall's: the compiler asked "is this a
`lecture_hall`" in 28 places before it would take `"cam": "board"`, a `{"board": [u, v]}` place, a `{"hall": [x,
out, z]}` point, a walk to the door or the switch, or lights that start off. A second room for the same format (a
sitting room with an easel, a screen with a projector) needs every one of those, so the question is now "does
this set have a board", and the answer is data. `lib/blender/boards.py` (plain Python, no Blender) holds what each
set with a board says of itself, in its own measure, metres for a presenter of its `stature`:

| It declares | The hall's | Read by |
|---|---|---|
| `centre`, `size`, `facing` | the middle of a 4 by 2.25 m board at (-0.3, 2.95, 1.675), facing 0 (toward -Y) | every place named by the board, the board's own geometry, the share of it a presenter hides |
| `camera.distance` | 12 m, so the lens that frames the board edge to edge is 108 mm | `"cam": "board"`, a `move` that lands on it, `tools/lecture.py` (`staging.lens` is the board's own unless a lecture gives one) |
| `door`, `switch` | in the board's wall, beside the board; the switch beside the door, a step along | `{"door": out}` and `{"switch": ..}` walks, the press, "is the walker in the room yet" |
| `props`, `dark`, `sized` | a cup and chalk; it can start dark; a fitted presenter's height scales it | `carry` and `put_down`, `"lights": "off"`, the scale |
| `look` | slate green and a wooden trim | the board's own colours when no picture is on it; a palette's `board` and `trim` replace them |

`boards.stage(kind, set, scale, door)` turns a declaration into a placed `Stage`: a `Board` (its `floor`,
`point`, `camera`, `px`, `measure`), the door's place and the switch's. The compiler makes the stage before
anything is built (the cast is placed by it), hands it to the set's builder (`LectureHall` takes `stage=`), and
the camera solver and the board check read the same object. `hall.hang_board` builds a board from a `Board` at
any facing, for the next set to use. What it took, and what to keep to:

- **The hall declares what it built, to the last bit.** The proof of a change like this is that nothing moves, so
  the declaration is written so the sums come out the same: a wall's far face is given, not worked out from its
  thickness (2.95 + 0.1 is not 3.05 in floating point), an offset is added to a point in the order the old code
  added it, and a board facing 0 has a normal of exactly (0, -1). A test compares the stage's numbers with the old
  expressions with `assertEqual`, at three scales. Then the films, each built by the old code and the new:
  nine hall films (the clay cast in the lit opening, the dark one, at the board and in a plain room; Mara and
  the author's body at the board and through the dark opening) and the lecture template's four clips gave the
  same `checks.json`, `events.json` and written specs, and the template's 14 Remotion stills were the same
  files byte for byte.
- **A still from EEVEE is not the same file twice.** The old code rendered against itself differs by one level
  in 255 on up to 0.02% of a still's pixels, with the same checks. So measure that first, and call a change
  proven when the checks and events are the same and the stills are inside it (they were: one level, 0.01%).
- **A place read back from Blender is not the number that went in.** The switch's spot on the floor is worked
  out from the plate's own `location`, which Blender holds in 32 bits, so the same sum from the declaration's 64
  would not give the same digits. It stays a question the built room answers (`switch_floor`, `switch_point`);
  the declaration says where the plate goes.
- **An error names the set and the sets that have a board.** `"cam": "board"` in a kitchen says `needs a set with
  a board, and a kitchen has none (a board is in lecture_hall)`. `boards.names()` writes the list, so a second
  set appears in every message the day it is declared. `"hall": {}` (rows, windows, ceiling lights) is still the
  hall's own dressing, and says so.
- **`{"hall": [x, out, z]}` is any board set's measure.** The key keeps the first set's name: x from the board's
  middle, `out` from its wall, z up, all times the scale.
- **Nothing of the hall in the board's colours.** In Blender the board's two colours come with its declaration.
  In Remotion every colour of the drawn board and what sits on it (slate, frame, tray, panes, the inset, the
  stand-in card) is `board.look` in `lib/lecture/defaults.json`, a chalkboard's by default, and a lecture's own
  `"board": {"look": {...}}` replaces any of them: a brand's navy field is a change of data, checked by a still
  (`npm run board`). The frame in board pixels is `board.px` there and `PX` in `boards.py`; a test holds the two
  together. A lecture names its room with `"set": {"kind": ...}` in lecture.json (the hall unless it says), and
  whatever else that set takes (a `palette`) goes to every clip.
- **To add a set with a board:** an entry in `boards.DECLARED`, a builder in `compile.BOARD_ROOMS` that takes the
  hall's arguments and `stage=` and answers the hall's methods (`stage`, `board_point`, `board_floor`,
  `board_camera`, `board_px`, `door_floor`, `switch_floor`, `switch_point`, `hall_point`, `lights`, `prop`,
  `screen_points`, `board_face`), and its name in `SET_KINDS`. What else of a spec's `"set"` the room takes is
  the class's `SET_KEYS` (the fireside's `"dress"`), passed to its constructor by name.

### A second room: the fireside

`fireside` (`lib/blender/fireside.py`, experimental) is the second set with a board, and the first to ask the
two things the hall never did: a door in another wall than the board's, and a board that is on no wall. The
room itself is in [sets.md](sets.md). What the board and the opening took:

- **A board on a stand has its own plane for a wall.** Its declaration puts the board's middle at y = 0 with
  nothing behind it, and "out from the wall" is out from that plane: the presenter's mark, the camera and
  `{"hall": [x, out, z]}` need nothing else. A walk can pass behind such a board, where a wall would have
  stopped it, so the room gives the contact check a solid box behind the board, drawn by no camera.
- **A door in another wall is a wall the declaration gives.** `"door": {"wall": {"at", "facing", "thick"}, "s",
  "hinge"}`: a point of the wall, the way it faces (the fireside's right wall faces -X, which is -90), where the
  door's middle is along it, and which way along it the hinges are. `boards.stage` makes a `Wall` of it, scaled
  with the room, and `door_floor`, `in_room`, `switch_floor` and `switch_point` are sums on that wall, so the
  stage answers them before anything is built. The room builds the doorway in the wall's own frame (an empty
  at the wall, turned to face as it does: x along the wall, y out behind it), which is the frame the desk
  room's door was always built in, so the leaf, the handles, the latch and the swing are the same code's numbers.
- **Facings follow the wall.** Behind a door in a wall that faces -90, a cast member starts with `"facing": -90`;
  side-on at the switch with the right shoulder to that wall is 90 less again, -180. The hall's -90 at the
  switch was the same rule on a wall that faces 0.
- **A fixed camera takes the room's measure too.** `"cam"` and `"aim"` of a `fixed` shot may be `{"hall": [x,
  out, z]}`, as a move's framings are: a review still of a room sized by its presenter cannot be given in metres.
- **The dark is the fire's and the window's.** The room's own lights reach only the room (light linking), as
  the hall's do, so the presenter is lit the same in the room shot and in a clip with no room. Two lights never
  go out and are built in both: a warm one at the mouth of the hearth and a cold one at the window. They are
  all that shows the presenter until the lamps come on, and they are steady: the fire's light that wanders is a
  second light, on the room alone.
- **Open on black and let the fire find the room** (`"kindle"`, seconds). The picture's exposure comes up from
  twelve stops under. The flames are far the brightest thing in a dark room, so they show first, then the
  hearth, then the walls and the window: one key on the view, and nothing in the room is animated for it. Give
  the beats that follow the same seconds again, so the door opens on a room already seen. The first cut opened on the
  dark room itself, and the note on it was to start fully black and let the fire introduce the scene.
- **The corridor's light is a lamp over the doorway, not a sheet standing in it.** The hall's sheet of light in
  the door frame, copied here, lit the whole small room 15 levels brighter as the door opened and went out in
  one frame as the presenter stepped in front of it: one jump, so not flicker, and no check saw it. A fresh
  viewer did. A spot above head height throws the doorway down across the floor, and whoever stands in it
  shades only their own shadow. Keep it small: a soft one speckled the floor.
- **Let the lamps come on before the walk.** With the walk, the camera's push and the lamps all starting inside
  one second, the lamps were lost. The walk now sets off after `lamp_on`.
- **The lights beat is the room's own.** One press, then the strings of fairy lights from the bottom of the tree
  up (`gap` apart), the star, then the lamps with the presenter's key, fill and top. Each is a bank of
  `kit.Lamps` and an event (`light_ripple`, `star_on`, `lamp_on`), so the chimes climb with the strings. A clip
  with no room has the same banks, empty, so its presenter's lights come on on the same frame.
- **A room written in real metres is sized by the clay cast too.** The hall was built round the clay cast, which
  stands 2.6 m with its hair, so a clay presenter keeps it as built and only a fitted one scales it. The fireside
  is written for 1.75 m, and a clay presenter in it at scale 1 had its head over the top of the board camera's
  frame. Its declaration says `"sized": "all"`: whoever presents, their height over 1.75 m is the room's scale.
- **What a character wears is the character.** The camera's landing asks that nothing but the presenter is in
  front of the board. The clay cast's hoodie strings were not on its list of its own objects, which no camera
  12 m off had ever caught; from 8 m they were "0% of the board behind presenter_string" on 13 frames. The
  hood, the strings and a shirt's collar are on the list now (`visible_objects`).
- **Where to stand at a door is the body's.** `{"door": -0.3}` puts Conal's hand on the handle and leaves Orla's
  1 cm short of it (the error says so, and by how much): she starts at -0.26. A tool that writes the opening
  for any presenter has to find that number, not carry one.
- **Stamping the snow off is a verb** (`stamp`): each foot comes up and down flat on its own spot, the weight
  going to the other first. It is done at the switch, before the press: a stop inside the door would have been
  a third walk with a bend in it.

### Seated by the fire

A greeting is told from an armchair, not from the board's side: lecture.json `"opening": {"entry": "seated"}`
(times under `opening.seated` in `lib/lecture/defaults.json`) and `staging.seated`, which the opening sets.

- **No door: the room's switch moves to the chair.** A fireside with a `"chair"` and no `"door"` puts a
  fairy-light switch on a small table at the sitter's right hand, and a `lights` beat with `"by"` presses it
  from the chair (`touch_miss` under 2 cm). Its first place, 0.78 m out, was 7 cm past Conal's seated reach;
  0.55 m out, on the table's chair side and toward the knee, reaches it for all four fitted bodies.
- **The lecture's chair is an armchair in this room.** `Fireside._chair` builds one where the hall puts its
  wooden chair (a thigh's length behind the mark, at the sitter's knee height), with arms wide of the hips.
- **Seated from the first frame, not sat down.** `"posture": "sit"` with `"at": {"board": ...}` puts the
  presenter in the chair behind that spot, hands on the lap (`rest_on_lap`). A `sit_down` in the black would
  do the same on screen, and on Conal it stretched the skin 4.7 times at the hip (the rig, with or without the
  hat), so the clips start seated. Without `rest_on_lap` the hands hovered where a desk's keys would be.
- **The press is small in the wide.** In a 22 mm wide from the back of the room the press on the switch reads
  as a dark figure moving. The seated opening starts 3.5 m out at 18 mm, low (1.15 m): the fire, the board, the
  sitter and the whole tree to its star in one frame, the sitter big enough to read the press.
- **Seated is near the skin check's limit on a fitted body.** The proof (the seated opening on Conal, Mara,
  Nell, Orla and the clay cast) passes on Mara, Orla and the clay cast. Nell measures 4.05 to 4.08 just sitting
  with her hands on her lap (the belly over the thighs and the arm on them; limit 4.0), and Conal goes from 3.77
  to 4.08 on the frame of the press (the forearm). `sit_down` ends in the same pose, so it is the rig's seated
  limit, not the opening's: rig work in `lib/blender`, with the full sip's sleeve.
- **The chair a presenter sits in is theirs.** The landing check counts anything between the camera and the
  board; the armchair's back over the sitter's shoulders read as "4% of the board is behind chair_back". In a
  room with a board, a seated presenter's chair counts with them.
- **Seated, nobody turns to the board.** A standing presenter turns the whole body to a heading or a `show`.
  Seated, only the neck can: the head went to full profile, and on a fitted body the neck's skin tore at the
  collar (4.37 on the skin check on every clip with a turn, 3.68 at rest and under 4.0 through every gesture).
  So with `staging.seated` the tool writes no `present`: a heading chalks itself, a `show` becomes a gesture to
  the room (`specs` says which), and no join is crossed by a turn. The fail in the session before this, read as
  "the seated pose itself", was the turn.
- **A seated presenter needs a wider window.** Their gestures reach further left of the body than a standing
  one's. `staging.window` of `[0.54, 0, 1, 0.7]` holds Conal with a Santa hat on; the default cut a hand off on
  11 frames of one clip, and `check` said so.
- **The room shots of another room carry no `"hall"`.** The key dresses a lecture hall and the compiler refuses
  it anywhere else. `tools/lecture.py` wrote it into every room shot and closer shot, so the first fireside
  lecture made through the tool failed on its opening. A test now builds a fireside lecture's specs.
- **An ending is two closes that meet in a cut.** A closeup for the goodbye with `"out": "clip"` and a close of
  `"type": "move"` with `"in": "clip"` on the next segment share a frame, so the board camera never shows
  between them. The move takes `"camera": {"from", "to", "start", "arrive"}`, each end `{"cam", "aim", "lens"}`
  in the room's measure. A move is checked for the whole board on every frame, so its closest framing still
  has to hold the board: from 2.5 m out at 20 mm to the opening's 3.5 m at 18 mm worked. Both edges are refused
  where a heading goes up, since a standing presenter is mid-turn there.
- **A song is a segment.** Its audio file is the song, its `.txt` the lyrics, and `captions.py` aligns them, so
  the mouth follows the singing as it follows speech. Give the lecture `"fade_out"` (seconds) and a short
  `rules.tail`, and the picture and the fire's bed go to black under the last line. Dropping the song is
  dropping the segment.
- **Caption a song from its unaccompanied vocal, and read the timings.** On the finished mix of a 32 second
  carol the aligner placed the second verse's first line 3.6 s late and packed the last eleven words into the
  final half second; `qc.py --project` reported only "caption ends after the audio". From the vocal alone six
  of eight lines landed, and the last two were set by hand against a loudness trace. Copy the vocal in as the
  segment's mp3, caption it, then put the mix back. The mouth is baked into the clip, so check this before
  the long render: a new captions file means the song's clip renders again.
- **Level the voice before the film is built, with one gain a file.** A cloned voice came back near -33 LUFS
  and the song at -14. A gain to -16 for speech and -18 for the song changes no length, so no frame moves. The
  room's bed and opening sounds in `sounds.json` were set against quieter narration and needed raising too.
- **A shot's id must not be an object's name.** A shot called `hearth` gave its camera the name `hearth.001`
  (the room has a `hearth`), and its still was never written, with no error. Name shots `E1`, `F2` or the like.

### What changes on purpose: regions not read

The flicker check reads still points and fails a point that jumps for a frame and comes back. A fire, fairy
lights that twinkle and falling snow are meant to change on every frame, for the whole film, so frames not read
(`light_changes`, the hall's answer for lights coming on) cannot excuse them. A set lists boxes of itself
instead (`not_read`: a name, and two corners in the scene's metres), `cameras.still_points` takes no point
inside one, and the report says which were left out (`render_checks.json` `not_read_regions`). Everything
outside the boxes is read as ever.

- **Make the change smooth first, then draw the box small.** The firelight wanders on keys four to seven frames
  apart with smooth curves, the twinkle is a slow change of the bulbs' colour, and neither light casts a shadow
  (alone on a pale wall with its light at five times, the fire's worst jump was 0.64 levels and the tree's 0.04).
  Read with no boxes at all, a five second clip of the room going from dark to lit at 960 by 540 had one object
  over the limit of 4 levels: the night behind the snow (12 levels on three frames, a flake crossing a point).
  The walls by the fire and the tree changed smoothly. So the boxes are tight (0.8 m round the flames, 0.15 m
  round the tree, the window), and a third of the picture is not thrown away to excuse a fire.
- **Light that comes on is still frames.** The ripple, the star and the lamps are `Lamps.changes` like the hall's
  banks: six changes in the test, one frame either side left out.

## Opening on the hall

`"opening": {}` in lecture.json makes the lecture start on the whole hall: a fade from black, the door opens, the
presenter walks to their mark, and the camera comes down the hall and lands on the board camera's framing as the
walk ends, then cuts to the board. What it took:

- **A hall worth seeing wide** is the set's `"hall": {}`: deeper (17 m in the hall's measure), rows of desks and
  benches on a rake, a ceiling with lights, windows down one side, slatted panels on the other, all scaled by the
  presenter like the board. Its own lights reach only the hall (light linking: EEVEE honours it in Blender 5.3;
  not yet tried on 4.2 LTS), so the presenter is lit as in every clip.
- **The board camera stands 12 m out**, in the hall's measure (a 108 mm lens framing a 4 m board), so the hall is
  deep enough to hold it, with an aisle down the middle in line with the board. With a 2 m aisle the end panels of
  the front rows showed at the foot of the landed frame (0.6% of the board); at 2.6 m nothing does. The landing
  check casts a grid of rays at the board from the lens on every landed frame and fails on anything but the
  presenter in front of it.
- **A move from one framing to another** (`"type": "move"`) eases out, comes down before it comes in, and arrives
  along the end framing's axis, so the last of it is straight in. Ending on the board camera itself, and not on a
  shorter lens at the same framing, keeps the presenter the size the board clips draw them: a 50 mm lens at the
  same framing makes a presenter a metre off the wall 12% bigger. So the lens does much of the framing change
  (26 to 108 mm) and the move gives the parallax: the rows rising past as it comes down.
- **The cut is a match by construction.** The room shot's spec is the first clip's own (cast, beats, clock), with
  the hall drawn; the first clip keeps the walk in as its lead-in, built and not rendered (`"built_only": true`).
  `tools/lecture.py check` measures the join like any other: 0.0 mm.
- **The arrival is keyed to the walk** (`"start"` and `"arrive"`: `"walk"`). One curved walk from behind the door
  to the mark: a stop inside the door and a second walk into an 80-degree bend took a foot 22 mm past its reach.
- **The later clips start placed on the mark**, so the walk in has to end in a placed stance. Two things did
  not: a walk ends with the knees soft (the hips 12 mm under a placed stance), and the arms came out of the walk
  and the door at another turn of the wrist (the fingers 7 cm off on Mara, 1 cm on the author's body). The opening
  ends with `settle` (they stand up straight and the arms hang as a placed stance's do) and puts the door hand
  back to `loose`; the join after the first clip went from 75 mm to 0.7 mm. (Standing every walk up straight on
  its last step did it too, and changed the clay cast's walk: `settle` keeps it to the specs that ask.)
- The opening walks at Jasmina's stride, 0.8 of a leg, which fitted bodies take cleanly; the clay cast's arms miss
  that swing by 4 to 7 cm (`ik_max_error_m`), so a clay presenter walks at the default 0.5.
- The window panes fought their frames (flicker) in a hall at the clay cast's scale and not at the author's: a
  pane now runs on under its frame, inside its depth.
- The lecture's hidden table (only there for the close) stood on the walk's path, and the body went 3 cm into
  it: with an opening and no close, the clips have no table (`"table": false`).
- With the hall lit from the start (`"lights": "on"` in the opening), the latch clicks on black, before the
  picture: the handle goes down behind the shut door (`open_door`'s `latch`) and the event is keyed on it; the
  door swings once the hall has been still for a second.

### The hall in the dark

The opening's default since 2026-11-17: the hall fades in dark, lit by its windows; the door opens onto the
presenter in silhouette; they step in, press the switch beside the door, and the ceiling lights come on in three
banks from the board back, each with a fluorescent stutter; then the walk to the mark, the camera coming down
the hall as before. 9 s to the cut. In a spec it is the set's `"lights": "off"` and a `lights` beat
(the `blender` skill has the options). What it took:

- **Lights that change are events.** `kit.Lamps` holds a set's lights (their energy) and glowing materials
  (their strength) in banks; a `lights` beat keys each bank off, through its stutter, to full, as steps (a tube is
  on or off). Each bank's start and hold are events (`lamp_stutter`, `lamp_on`) and the switch is one
  (`switch`), so sounds go on those frames. The hall is split into banks only when it starts dark, so a hall lit
  from the start builds as it did, and the lecture writes the same specs as before with `"lights": "on"`.
- **The dark has to read.** The window light (light-linked to the hall) stays on; the presenter's own lights come
  on with the front bank, more than three seconds before the cut, so the match cut is unchanged. A picture on
  the board glows by itself, so in the dark it is held at 6% (`hall.board_dark`). A check's still is taken once
  the lights hold: on a frame mid-stutter the hall measured 0.06 against the 0.08 floor.
- **Where to stand to press it.** On the door's line the switch was 11 to 16 cm out of reach on every body; a
  fixed spot in front of it put the shoulder 18 cm from it, and the arm could not fold back onto it. A press
  reads with the arm as straight as a point, and arm length against height differs from body to body, so
  `{"switch": "reach"}` is worked out from the walker's own arm: side-on to the wall, a step toward the door
  from the switch (so from the back of the hall they stand in front of the bright doorway, in silhouette).
- **A press is a point that arrives**, not a handle. With the door's grip the hand turned on the forearm and
  stretched the cuff 4.6 to 7.2 times; as a point (`touch`), the cuff stayed at 2.6 to 3.5 on all four bodies.
  The pointing index sits about 14 degrees off the hand's own line, so the hand aims along the line from the
  shoulder and the wrist is moved by what the fingertip missed: aimed from the wrist, each correction turned
  the hand again and the tip stayed 7 cm off.
- **Two walks, not one.** In at the door with one bend to the switch, then a walk to the mark. The stop works
  where it failed before because the second walk's bend is small: arriving at heading -80 left a 72-degree turn
  on the spot in about a second, and a hand brushed the body on Mara and Nell; at -50 all four pass. The second
  walk sets off after the pressing hand is home (0.6 s after the press). The step in is the stroll stride taken
  slowly (1.7 s, five steps on three bodies, seven on the tallest): in 1.2 s it was seven steps 0.15 s apart, a
  shuffle, and a longer stride swung a hand into the body in the bend (3 to 8 cm on three bodies). The camera sets off with the last walk
  (`"start": "last_walk"`), so it holds the whole hall as its lights come on.
- **The doorway.** The corridor light is six times brighter in a dark hall, and a warm panel in the opening
  (`hall.spill`) comes up as the door opens, so the floor inside the door catches the light. At 250 W it
  blew out the open leaf and lit the presenter's front in the doorway by bounce; 120 keeps the silhouette.
- **The shadow pool.** A row of fill lights to a bank, each with its own shadows, ran EEVEE's shadow pool out
  at its 512 MB default: as the camera moved, shadows on the floor and the wall by the door popped between two
  states, 20 to 40 levels from frame to frame (the far still points caught it; it was seen first as noise from
  the bright doorway, and switching the bounce light to ambient occlusion did not clear it on the second body).
  A drawn hall that starts dark sets the pool to 1024 MB, which clears both bodies.
- **Finding a flicker's cause.** Re-render only the flagged frames from the render's own `scene.blend` with one
  setting changed at a time (`blender -b out/<shot>/scene.blend --python ...`, a few minutes each) and read the
  same still points: guessing pointed the wrong way once here. A level that flips between two fixed values
  (113, 90, 113) is a shadow popping (the shadow pool); a level that wanders is noise (EEVEE's screen-space
  bounce light: ray tracing off steadies it). Frames in Blender count from 1 and in a video from 0: Blender's
  frame 133 is the video's frame 132.
- **A place worked out while the set is built** reads an object's `.location`: its world matrix is not updated
  until the view layer is, and a spot taken from it put the walk at the room's middle, 1.9 m off.
- **Orla's hand** was 2 cm short of the handle from the lit opening's start (0.33 m behind the door); the dark
  opening starts them at 0.30.

## Closer shots and a line over the walk in

A lecture filmed by one camera for four minutes reads as a slide deck with a figure in the corner. A segment's
`"closes"` cut to a second camera on the presenter (`closeup` or `medium`) from one phrase to another, and
`"opening": {"voice": ...}` says a line over the walk in. What it took on "Introducing Blender support":

- **A second camera, not a bigger crop.** Zooming the flat frame 2x on the presenter (the board camera is a 108 mm
  lens 12 m out, so a crop is geometrically right) left them at the frame's right edge against half a frame of
  empty board, and soft. A `closeup` 15 degrees round shows the board's edge, the wall and the door's side going
  back behind them: it reads as another shot, and it is the 30 degrees a cut wants between two sizes.
- **The close is the clip's own spec seen by another camera.** `tools/lecture.py specs` copies the segment's
  spec (cast, beats, clock), draws the hall, and gives it three shots: the clip's frames before the close and
  after it as `"built_only"`, and the close between them. So the body is in the same pose either side of the cut
  by construction, as at the opening's match cut, and only the close's own frames render (48 to 193 frames each
  here, 3 to 4 s a frame at 1920x1080 on an Apple M4, 31 minutes for six).
- **They are on the new lens as it cuts in.** A look into the lens is aimed at the camera of the shot the look
  *ends* in. Started on the cut, the head whipped round in the close's first three frames with the eyes shut for
  the blink a turn carries. The turn now starts 0.35 s before the cut, in the frames that are not rendered, and
  ends on the close's first frame.
- **No looks out at the hall in a close.** The clip's look round (every 6.5 s) held the face off the lens through
  half of a five-second close-up. The close's spec leaves out a look at the hall that would be held as it cuts in
  or would start in it; the wide clip keeps its own.
- **The board behind them is the board then.** `tools/lecture.py boards` renders one Remotion still a close (the
  `BoardAt` composition: chalk and panes, no presenter) for that shot's hall to hang on its wall.
- **Where a close cannot go** is refused by `timeline`, with the reason: while the camera is in a window (the
  presenter is the inset there), while the heading goes up (they are turned to the board), past the segment's
  last word (the turn to the next heading), under 1.5 s, or within 2 s of another. Do not put one on a line about
  the presenter being a transparent clip in front of a drawn board: the close is neither.
- **Look at the hands before framing them.** A ten-second spec that holds each hand shape in turn, with stills
  of both hands from four sides, showed this presenter's `open`, `loose` and `relaxed` holding up and `fist`,
  `grip` and `point` rough at the knuckles (the hands are from a second model). So the closes are head and
  shoulders, and the one `medium` is on an open-handed shrug.
- **The first words in the first second.** The opening is nine seconds of hall, door, lights and walk before
  anyone speaks. `"voice": {"id": "00_hook", "at": 0.7}` plays a line over it (the presenter says it on the way
  in, mouth and all, since the room shot and the first clip share their beats), and the first segment was
  reworded so it does not say it twice.
- **Voice one segment again without rendering the rest.** Every clip's `clock` is its place in the film (the
  breathing is in phase with it), so a segment that changes length moves every later clip and they all render
  again. Give the changed segment a `"gap_after"` that puts the next segment back on its old start (old next
  start, less this one's start and new length): `timeline` then prints the same frames for the rest, their specs
  are unchanged, and only the changed clip, the room shot and the closes render.

## The cuff on gestures and points

A fitted model's cuff is one band of skin shared by the forearm and the hand, so any turn of the hand on the
forearm lands in it. A point at the board behind the presenter turned the hand 150 to 180 degrees on the forearm
(its palm kept "to the body's middle") and stretched the cuff 5.5 to 6.7 times on all four bodies, past the check's
4; the gestures took the author's body to 4.8. Measured at rest, by the check's own measure, stretch rises
smoothly with the turn, and each body takes a different amount before it reaches 3: about 68 degrees each way on
the author's, 85 on Mara's and Orla's, 100 on Nell's. So the rig measures that range on each hand of each body
(`twist_range`, once a build) and a hand whose roll is a choice (a gesture, a point) keeps inside it: the way the
fingers point is kept and the palm rolls back toward the forearm's own. A hand that has to sit on a thing (a
handle, a mug, the keys) is left alone. On the lecture screen test (`tests/fixtures/blender-fitted/screen-lecture.json`,
two points at the board, every gesture and a dust) the four bodies went from 5.5 to 6.7 times to 3.2 to 3.9, and
up close the point reads better: the index along the line, where the old one turned its knuckles to the camera.
`skin` in `checks.json` has `wrist_twist` (the range, each hand) and `twist_held` (how often a turn was held back).
A sip is not a free hand, and still stretches a sleeve 4.7 to 7.5 times ([characters.md](characters.md)).

**The inside of the cuff.** With the turn held, the first lecture still showed a fault on every open palm: the
far side of the cuff opened toward the camera and showed a light, ragged band round the wrist. The stretch read
3.73, inside the limit, because it was not stretch. Rendered with the sleeve's back faces painted red, the band was
the inside of the sleeve: a generated model's clothes are one sheet of surface, and its inside was drawn lit, in
the cloth's own colour, so the opening read as a torn hole. Two other fixes were tried and dropped. Dual
quaternion skinning changed nothing. A cuff bone that follows the hand's bend but not its turn (the sleeve's hand
weight moved onto it) smoothed the rim a little, and on a point opened a black gap over the wrist. The fix is
in the shading: `line_cloth` draws every face of a fitted model's clothes seen from behind at 0.45 of its colour
(`LINING`), so the inside of a cuff, a collar or a hem reads as the shade inside a real one. The grafted hands are
left as they are. At 0.12 the dark-green cuff was right, but an orange one showed a black notch at the wrist that
read as a hole. It is done after the head is built, since the face finds the model's paint by its link into Base
Color. `skin.lined` in `checks.json` lists each material and whether it is lined. Proof: the four walk-ins and
lecture screen tests give the same checks as before on all four bodies, and the clay cast is unchanged. What it
does not change: the sleeve rim still takes 40 to 85% of the hand's weight past the wrist and 10 to 16% up the
forearm, so it turns with the palm, and on a point the skin between hand and sleeve folds. The weights are the
next piece of rig work.
