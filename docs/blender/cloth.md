# Cloth: a cloak and a long skirt

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

## A cloak as its own piece of cloth

A generated body that wears a cloak fails the fit ([characters.md](characters.md)), and a generated cloak is a thick shell. So the cloak
is a thin sheet modelled round the fitted character and simulated: Blender's cloth, pinned at the neck,
colliding with her body, in a wind, baked for each shot. First built on "Ireland in the Telling"
(`projects/ireland-in-the-telling/sets/look/cloak.py` and `cloak_sim.py`, project-level; the loop that proved
it is `characters/cessair/work/v4/cloak/loop.sh`). A 5 s shot of 7,650 cloth vertices simulates in about two
minutes, and the same body and settings reuse the cache.

- **Simulate in a second Blender, from a recording of the body.** The shot's script copies the body as a light
  collision mesh (Decimate keeps the vertex groups, so the copy still follows the armature), records its
  vertices on every frame into a file, and starts a second Blender that knows nothing of the rig: the body there
  is a Mesh Cache (a PC2 file is a 32 byte header and float32 positions), and so is the pinned edge. The result
  comes back as one more PC2 file on a plain mesh, so nothing is simulated at render time and the lead-in before
  frame 1 can be as long as it needs, on the simulation's own frame numbers.
- **The pattern is a cone, and the body grows into it.** A cone hung from a loop round the neck is its own flat
  pattern, so nothing starts stretched; how steeply it falls sets how much cloth there is (55 degrees below
  level gave a cape with a few folds). A cone that steep starts inside the shoulders. Rather than model a
  draped shape, shrink the body toward its own axis for the first second (to 0.4, the head left alone) and let
  it grow back: it pushes the cloth out and the drape is the simulation's.
- **From standing to the first frame, through the rig's own poses.** The rig puts a hand on a rail in one frame.
  Give the cloth a second for it, and read the poses in between from the rig at parts of a frame
  (`scene.frame_set(1, subframe=0.4)`). A straight line between the two recorded poses squashes an arm that
  turns, and the cloth fell inside it.
- **Keep the pinned edge outside the collision margin.** Smoothing a loop draws it inward. With the edge 12 mm
  off the body and the margins adding up to 14 mm (the body's outer thickness and the cloth's own distance),
  the cloth beside the pins was pushed at on every step, never came to rest and crept up toward her neck.
  Smooth the loop, put each point back outside, and repeat; then keep the gap larger than the two margins.
- **The chest carries the edge as one stiff piece.** Each pin riding its own triangle stretched the edge to
  three times its length when the head turned: the skin of the nape twists with the neck, and the edge's
  vertices are 5 mm apart. Fit one turn and move to the chest's vertices on each frame (Kabsch) and give it
  to the whole edge.
- **Leave the head and the fingers out of the collision mesh.** A bun that sweeps over the nape as she looks
  round catches the cloth by its pinned edge and drags it, and cloth hanging by a hand is caught between the
  fingers and stays caught (edges at five times their length). The palm and the neck's base stay in.
- **A fast arm needs more steps, not more damping.** Pointing takes her arm from her side to shoulder height
  in six frames. At 10 steps a frame the cloth tunnelled into the arm and was pushed out as a spike that grew
  for a second; at 30 (collision quality 8) it lies along the arm and falls back. Air damping, lower friction
  and an impulse clamp did not help.
- **Wind strength is in the thousands** for cloth of this weight (mass 0.5 a vertex): 60 did nothing, 1,800 to
  2,500 is a breeze that moves the hem, 15,000 lifts the whole cape. Key the strength on every frame for gusts.
  An empty made with `bpy.data.objects.new` has no `field`: add the wind with `bpy.ops.object.effector_add`.
  On a boat, simulate in the deck's frame and give the wind there.
- **Measure "inside the body" by counting crossings, not by the nearest normal.** A strand of hair or a fold
  in a sleeve is a sheet facing anywhere, and the nearest triangle's normal called hundreds of points inside
  that were not. A point is inside when rays in two directions each cross the mesh an odd number of times.
  The other checks are the stretch of every edge against the pattern and the fastest point in a frame.
- **Debug with stills of the simulation itself, lead-in included,** at a third of the cloth's resolution
  (35 s a run, four runs side by side). Every fault above showed in which frames it began: with the body
  still, when the head turned, when the arm rose.
- **A cloak that slides off a shoulder: look at what is under its first rows.** One body's cloak hung from one
  shoulder as a scarf on every run, with cloth 67 mm inside the body. Three causes, found in the simulation's
  own stills (the first frame of the lead-in showed the cone already crossed over itself):
  - the loop round the neck was put off the body along the nearest triangle's normal, and over a nape closed
    with flat fill faces and a collar's ragged edge each point took another way out. Keep it off the body
    straight out from the neck's axis, take the largest radius within 15 degrees either side and smooth that,
    and let the cone fall straight out from the axis (`"radial_off": true`);
  - the collision mesh left out every triangle more than 0.15 the head's, and on that body the base of the
    neck (5 cm of it, where the cloak's first rows lie) is 0.6 the head's: the cloth fell in beside the neck.
    0.8 keeps the neck's base and still leaves out the hair (`"head_weight"`);
  - the body's margin and the cloth's added up to 20 mm against a pinned edge 18 mm off the body (the rule
    above, broken in a spec copied from another body).
  With those it sat, and still opened and slid back over two seconds with nothing holding the fronts: the
  front edges are held together for 3 columns by 8 rows under the brooch (`"front_pin"`) and the friction is
  12, not 3.
- **Close the collision copy of the body, not the body.** A fitted character's neck is two open edges tucked
  together, its cuffs and hem are open too, and cloth that finds a gap goes in. `cloak.sample` fills every
  open loop of the light copy it records (never drawn): cloth inside the body went from 4% of a 12 s run's
  frames to none.
- **A coarse sheet needs its own weight.** Mass is per vertex, so 72 columns at 2.4 cm with the fine sheet's
  0.5 and a bending of 3 is a quarter of the cloth's weight on the same stiffness: a parasol that climbed to
  her throat in five seconds. Mass 2.0 and bending 1.0 hung.
- **A turn and a walk threw it, and what held it was sewing the front, not more pins.** Standing, a look over
  the shoulder and a point held. From the first steps of a walk that begins with a turn, a hip-length cape
  with no wind was slung over one shoulder and stayed there on two runs of three. In the order tried:
  - held on top of both shoulders too (`"shoulder_pin": [4, 3]`, a patch 4 columns either side of each
    shoulder's line and 3 rows down, riding the chest with the top edge): it no longer left the shoulders,
    and the arm that rose to point threw its half of the cloth up over her head as a wing;
  - air damping 12 for 4: no wing, and the cloth then stayed bunched high for the rest of the run;
  - friction 4 for 12 with air damping 9: the half the arm lifted slid back over the shoulder and stayed
    behind the arm when it came down, as an open cape does;
  - the two front edges sewn to each other for 24 rows of 38 (`"sewn"`), with the lower friction: the arm
    lifts the cloth, it falls back where it was, and it stays on both shoulders through the walk and the
    turns. Hem rise 0.16 m against a limit of 0.2, cloth 38 mm into the body at the deepest (60), three runs
    of three, and the three were the same file byte for byte on a quiet machine.
  Friction 12 was there to do the pins' job: once the cloth is held, high friction keeps every fold where the
  arm left it.
- **An arm out at shoulder height makes a sail of an open cloak, so stage the point.** Before the fronts were
  sewn, one pointing shot took seven tries. With the arm rising inside the shot the cloth went over the
  shoulders and stayed, or 11 cm through the body. With the arm straight out to the side, a wind of 600 or more
  put the whole cloak behind her (a cloak that hangs takes 1,800 to 2,500 for a breeze, above). What held: the
  chest turned so the arm goes out 60 degrees forward of her side, the arm already up when the shot opens (it
  rises during the simulation's lead-in), the fronts pinned, a wind of 300 and air damping 8. Sewn fronts have
  since held a point that rises in shot, in a run with no wind.
- **One cloth cache a shot, not a render.** The draft, the 16:9 and the 9:16 are the same acting, so hang the
  vertical lens from the same staging and keep the cache by shot.
- **The cheap test is the one to tune on.** Standing, two seconds, no wind, 72 columns at 2.4 cm a row: 30 to
  45 s for the simulation alone with stills of the lead-in, a minute with a render. At 150 columns the same
  failure took 25 minutes to show.
- **In a painted look, wool takes almost no rim.** The rim that picks out a cheek runs along every fold of a
  cloak and turns it to satin: 0.10 against 0.55 on the skin.
- **A wrap that reaches the forearms is short, and a short cloak needs holding down and pulling down.** The
  long wrap (0.82 m) stood 0.50 m off her on a one-second turn and stayed out. At 0.64 m its edge ends between
  elbow and wrist and it no longer flies, but the arm that rose to point carried it up and it stayed bunched
  at the neck (hem up 0.27 m). Held 16 cm down each shoulder (`"shoulder_pin": [5, 8]`) it stayed (0.11).
  Blender holds a cloth's air damping to 10, so `"air"` above that changes nothing: two specs at 14 and 28
  gave the same file. What brings a short cloak back down is `"gravity"` (the cloth's share of the scene's
  gravity): at 3 the hem is up 0.06 m at most and back where it began at the end.
- **Measure a cloak's swing off the body, not off its middle.** The cloth's distance from the chest's middle
  reads an arm held out as a swing. The 98th percentile of each cloth vertex's distance to the nearest body
  vertex reads 0.12 m for a wrap that hangs and 0.3 and more for one that flies. A low number can also mean
  the cloth is bunched at the neck: read it beside the hem's rise.
- **A second body takes the same spec with its loop moved.** A broad man's wrap was the woman's with the neck
  loop at his neck's height and place, a wider loop, 3.5 cm off the body where hers rides 2 (his top edge sat
  46 mm inside his shoulders at 2), and more length for the shoulders' width. It hung at the first try.
- **Open:** no collar (the cloth cannot fold over itself at the nape under the bun), no self-collision (off: at
  5 mm between columns it reads as stretch), and the dress's neckline shows inside the cloak's.

## Folds that stay when the figure stops

23 December 2026, Blender 5.3. A long cloak cut as a smooth cone had 4.8 m of hem and still hung like a board: a flat
panel down the back, worst once the figure stood still. Eight versions on the same recorded walk:

| Cut | Bending stiffness | Seen from behind |
|-----|-------------------|------------------|
| Smooth cone | 4 | A flat back, sagging to one side by the end |
| Smooth cone | 0.4 | Softer, still flat |
| 11 to 15 gathers, 3.5 to 6.5 cm deep | 0.8 to 1.5 | Good folds while walking, washed out at rest |
| 11 gathers, 8.5 cm deep | 5 | Better at rest, with a stiff flap at one side |
| 13 gathers, 7.5 cm deep | 12 | Folds and a rolling hem, walking and at rest |

- **Cut the folds into the rest shape.** Push the cone out and in round the neck by a cosine before simulating: nothing
  for the first 6 cm below the collar, full depth 20 cm further down, spacing a little uneven. Fade it out over the last
  14% before each front edge, or the edge breaks into points.
- **Try stiffer cloth with them, not softer.** The set that worked was deep gathers with a bending of 12. A likely
  reason is that the cloth is bent back toward its rest shape, which now has the folds in it. That was not tested alone.
- **What this does not separate.** Depth, number, stiffness and a lighter wind changed together between rows, on one
  body and one walk. The last row had no frame with more than 0.5% of the cloth inside the body.
- **Judge it standing, bent by its bones.** The first pick looked right in the raw simulation and flat once it was
  converted for the engine.

## Sending a cloak to a game engine

`lib/blender/skin_cloth.py` turns a finished simulation into a mesh carried by bones and reports the error in
millimetres. [A cloaked walker](../unreal/discoveries/cloaked-walker.md) has the bone counts that held the folds and
what still went wrong in Unreal. For an arm that reaches out, turn the opening of the cloak toward that shoulder
before simulating.

## A generated figure in a long dress: the skirt as cloth

A generator's rig weights a skirt to the legs, so it walks like trousers, and weights long hair to whichever
bone is nearest (on one model, the upper arms). What worked on a rigged, walking figure from an image-to-3D
service:

- **Read the walk as a table of poses** (every pose bone on every frame of the loop), drop the action, and set
  the pose yourself each frame. Softening is then arithmetic: scale each bone's turn about its mean over the
  loop (legs and arms to a half, the hips' rise and fall to a third) and the walk glides. It also sidesteps
  the action and slot API, which differs between Blender versions.
- **Cut the model's skirt away and hang a clean cone of cloth** from the waist to the floor. Delete every face
  that touches a cut vertex: a face left with one vertex below the cut stretches into a spike. Keep the loose
  vertices so a point cache still fits, and park them inside the body so they do not widen a camera fitted to
  the mesh.
- **Pin the top rows to one bone.** Copying mixed weights from the nearest body vertices pulled the ring out of
  shape (edges 3 to 5 times their rest length); one bone gave 1.6.
- **Move the figure, not the air.** Parent the rig and the cloth to an empty that travels at walking speed over
  a still floor and record the cloth relative to the empty: air damping and the floor's friction make it
  trail, with no wind to tune. The walk itself stays on the spot.
- **Legs as plain cylinders** on the leg bones and an ellipsoid on the hips are enough to collide with. Fewer
  columns of cloth (72 round the waist, not 128) give fewer, larger folds; many fine gathers draw as dashes in
  an outline pass.
- **A cloth loop does not repeat exactly.** Run four cycles, keep the fifth, and ease its last third toward the
  first frame of the sixth.
- **Hair on a shell sways; it cannot fly.** Give dark-coloured vertices above the waist to the head and chest,
  easing back to their own weights within 3 cm of skin or cloth (a curl joined to a sleeve tears otherwise).
  Then lay a grid of points through the hair (sectors round the head, levels down its length), each on a spring
  to where the head carries it, stiff at the roots and slack at the ends, in the air she walks through, and
  move each vertex by the grid's offset. Ends that trail 4 to 7% of her height hold their shape. Slacker
  springs (ends 10 to 28% out) turn the shell into a rubber slab with the curls smeared.
- **The hair that flies is new geometry:** about twenty short tapered curls (7 to 14% of her height, a helix
  5% long a turn) rooted on the shell's outer surface, each a chain that keeps its length, on springs to its
  rest shape. Long locks on slack springs (up to 24%, ends 20 to 40% from rest) stream out straight like
  tentacles; short, curly and stiff reads as stray curls. Thirty points a chain: sixteen made a curl angular.
  With these the hair's outline changes about 13% between drawings, against 5% for the shell alone.
- **Longer strands work when they rest swept back.** Forty-odd finer locks of 10 to 24%, rooted on the back
  half of the head only and resting pointed behind her, read as strands that flow, where the same lengths
  resting straight down read as tentacles. A lock rooted nearer the face than about 100 degrees from straight
  ahead can fly across it.
- **A marching walk is in the arms.** Legs under a long dress are hidden, so the arms carry the walk. A
  reviewer called arms at 45% of the generated swing "strutty ... like she's marching". Arms at 20%, their
  swing smoothed over a few frames, the forearms a few frames behind the upper arms, the spine at 50% and the
  hips' bob at 12% gave a relaxed walk.
- **A feature of a generated face can be moved without a bone.** To soften a pointed nose, find the tip (the
  foremost skin vertex on the face's centre line), measure how far it stands in front of the cheeks beside
  it, and draw back that share of every vertex's reach, fading over the nose's width and height. Edit the
  mesh before the rig poses it.
- **A drawn look that redraws every frame twinkles.** When strokes are placed afresh on each drawing (random
  picks over the picture), dark clumps jump about: on hair a reviewer saw "Christmas lights". Render one more
  pass with the mesh's undeformed coordinates as colour (the Generated texture coordinate, scaled to scene
  units), divide it into cells, and seed one stroke a cell at the pixel nearest a fixed point in the cell,
  with the stroke's angle, length and pressure taken from the cell's number. Strokes then ride the surface
  and change only as the shade under them does. Let a stroke fade in as its patch darkens, not switch on.
- **Dark hair should not take the most graphite.** Count a dark colour as no darker than a mid one, read the
  shade broadly where the colour is dark (the mass, not each strand of a normal map), and leave "darker than
  its surroundings" detail for pale grounds. End shading strokes at the edge between two colours and near
  painted features.
- **Outlines inside a mass of hair are the worst of the twinkle.** A line renderer finds an edge on every curl,
  in short dashes that come and go from one drawing to the next: on one figure the outline pass changed 22% a
  drawing inside the hair after the strokes had been fixed to the surface. Leave the outline out of the inside
  of a dark mass (keep its outer edge and its edge against skin and cloth) and draw the strands with more of
  the surface-fixed strokes, pressed a little harder. Measure twinkle as a patch going dark and light again:
  blur each drawing by a few pixels and take the second difference over three drawings, well inside the hair.
  A plain difference between drawings counts real movement too. Here it fell from 8 to 10% to 2.4%.
- **Colour on a drawn look is a wash under the graphite,** made from the colour pass already rendered, so it
  needs no new render. Keep the model's hue and strength and move only its lightness (in Lab: lightness L
  becomes about 44 + 0.55 L, chroma times 0.92), so the darkest cloth is still paler than graphite and the
  strokes show on it. Taking each colour "at its lightest" (dividing by its largest channel) swings the hue
  warm as it lightens: a maroon mantle washed brick red and deerskin orange, both far paler than the model, and
  dark hair pink. Coloured strokes alone barely show, since colour appears only where there are strokes.
- **Find painted detail by its share of the surroundings, not by a difference.** "Darker than its surroundings
  by 0.05" finds an iris on pale skin and misses it on brown skin, where the same eye is a smaller difference:
  two of three heads drew blank blue patches for eyes. Use (surroundings - pixel) / surroundings. Round what
  is found, lay the wash with a finer blur (1.2 px against 4), or an iris is a blue smudge.
- **Grey and fair hair speckle** for two reasons: every strand is darker than the one beside it, so it counts
  as painted detail, and the line renderer dashes every ridge. Call a patch hair when fine dark lines (even faint
  ones: fair hair's strands differ by a few percent) cover more than about 4% of a 14 px blur of it, and there leave both out and let the surface-fixed strokes draw
  the strands, as for dark hair. An eye fills a patch with fine lines too: it is known by its white, a patch
  (not a line: open it with a 5 px ellipse) much paler than what is round it. Two things that did not tell
  hair from an eye: ridges in the light pass (the unlit side has none, and wrinkles and cast shadows count)
  and ridges in the facing pass (modelled eyelids are as ridged as hair).
- **The drawn look on a whole shot** needs four things beyond a lone model. Build the shot with no look of
  its own on the materials, and read each material's colour by copying it and feeding whatever drives Base
  Color into an emission (a fitted character's skin is a mix of nodes, not one texture). Hide everything
  that is not drawn, remove the shot's lights and add the drawing's own sun from the upper left of the page
  as the camera stands on the first frame. Turn the compositor off, or the shot's filter is laid over every
  pass. Include curves: a set's rail and ropes are curves, and a hand rests on nothing without them. Flat
  helper planes (a fitted character's eye patches) need leaving out of the outline pass, or their edges draw
  as a box round each eye. What is left out is paper, which suits an illustration: the figure and the deck,
  no sea. Sixty drawings at 1280x720 (four passes each, the outline pass the slowest) took under 6 minutes.
- **Pictures for a four-view head:** a close head made from a small full figure comes out soft at an image
  editor's fast setting (8 steps); 24 steps with blur in the negative prompt is sharp. Name the hairstyle in
  every view and forbid the ones the editor drifts to (a bun became a plait with rings twice). When one
  profile will not match, mirror the good one and paint what differs afterwards.
- Force the hair with gusts at whole-number multiples of the stride and it settles into a loop by itself.
- For a figure 1 unit tall, scale gravity by 1/1.65 so cloth falls at the pace it would on a person.
