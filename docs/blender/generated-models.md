# Generated heads and bodies

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

## A 3D head from one picture (TRELLIS, self-hosted, evaluation)

An image-to-3D model run on Modal as a spike (`projects/ireland-in-the-telling/characters/cessair/work/
trellis/trellis_spike.py`): one picture in, one textured GLB out. From a style frame's face it gave the
frame's own head (planes, heavy lids, the scar, loose strands), where a model generated from a character
sheet had given a round young doll.

- **Licence (read 2026-11): the stock export is for evaluation only.** TRELLIS's code and weights are MIT.
  Its `to_glb` bakes the texture with nvdiffrast (NVIDIA: research or evaluation, no monetary gain) and, in
  version 1, an Inria Gaussian renderer (no commercial use). A maintainer says the same in the repository's
  issue 41: the outputs before that step are MIT. For a published video, save the raw mesh and transfer colour
  yourself; that export is not built here. TRELLIS.2's default background remover (RMBG-2.0) is CC BY-NC and
  its DINOv3 encoder is gated: the Hugging Face account must accept its terms first.
- **The build that worked (version 1):** `nvidia/cuda:12.1.1-devel-ubuntu22.04`, Python 3.10, torch 2.4.0 and
  xformers 0.0.27.post2 from the cu121 index, `spconv-cu120`, kaolin 0.17.0 from NVIDIA's wheel page for torch
  2.4.0 cu121, utils3d at the commit in TRELLIS's `setup.sh`. Three things failed first: nvdiffrast's main
  branch compiles at install and needs torch in the build (pin `-b v0.3.3`, which compiles at first use);
  Modal's `add_python` names `clang++` as the compiler (set `CC=gcc`, `CXX=g++`); the two rasterisers need
  `pip install --no-build-isolation`. Set `SPCONV_ALGO=native` and `ATTN_BACKEND=xformers`.
- **Cost and time on an A10G:** 365 s for the first model (167 s of it loading 4 GB of weights into a volume),
  177 s for the second: about 5 to 11 cents each. The model itself is 19 to 80 s; the GLB bake is 75 s.
- **It makes what the picture shows.** A face glancing sideways with a worried mouth comes out glancing and
  worried, and the light is baked into the texture. Give it a neutral front view (an image edit of the same
  face) for a head to build on; check the edit did not change the eyes (ours came back wide open).
- **Give it several views when one side differs from the other.** From the front view alone, a scar on one
  cheek came out on both cheeks, at all three seeds tried. Front, both profiles and the back together
  (`--image a.png,b.png,c.png,d.png`) put it on one cheek, with calmer hair and a ponytail behind. Adding the
  two three-quarter views did not improve on that, and their sideways glance went into the eyes.
- **Cropping tighter does not help.** The tool already crops to the subject; a picture of the face alone
  gives a face with the top and sides of the head cut off.
- **The same inputs through Meshy (two Premium generations, 2026-11):** the front view gave a head with far
  more in it than TRELLIS's (strands, a braid, skin detail; 1.2 million faces) and the same doubled scar, in a
  rounder and more realistic style than the picture, with the eyes wider. The A-pose sheet gave a body whose
  head holds up in close-up, which TRELLIS's did not. `pose_mode` is refused on MCP for Blender Premium (own
  Meshy key only): give it a picture already in an A-pose.
- **Joining a head model to a body model for the fit** (`projects/ireland-in-the-telling/characters/cessair/
  work/v3/combine.py`): scale and move the bust onto the body's own head by matching the fronts of the two faces
  (nearest points, scale and shift only; the gap came to 6 mm), cut both, put the two base colours side by side
  in one image and halve the UVs. A flat cut under the chin showed as a step in the skin's shading and in the
  cloak. A stepped cut does not: the head keeps its own neck down to the collar inside a cylinder round the
  neck, and the body keeps all of its cloak. Deleting vertices leaves a crack, so each side keeps 4 mm past the
  line. The faces' skin matched in colour without a tint (measure it before adding one).
- **A cloak over the arms fails the fit's forearm check.** The cloak hangs on the sleeves in the generated
  body, so its vertices sit beside the forearm's (72 and 96 edges, limit 5) and it is dragged up like wings when
  the arms rise. Small gestures hold. For arms that move freely, make the body without the cloak and the cloak
  as its own piece.
  Done that way (an image edit took the cloak off the A-pose sheet, one more generation), the same fit passed
  with nothing failing and the arms went overhead cleanly.
- **Without a cloak the join has to sort the head model by colour.** The bust brings its own collar and cloak,
  and the body its own ponytail. Give each vertex the nearest of a few colours sampled from known places (skin
  from the cheeks, hair from the crown, cloth from the chest) and keep only the bust's skin and hair, and none
  of the body's hair. Hair and a dark cloak were 0.02 apart in colour, so hair below the cut is kept only
  where the ponytail can be. Weld the mesh (`remove_doubles`) before dropping small islands: the importer
  splits it along the texture's seams, and unwelded, every chart of the texture counted as an island and half
  the face went. Keep the neck's seam above the dress's neckline.
- **The neck's seam, so it survives the fit's reduction** (`work/v4/combine.py`). Each side keeping 8 mm past
  the line left two skins in one place, 7% apart in colour, and reduced they showed through each other as a
  ragged line with dark flecks. What holds: shape the head's neck onto the body's over 3 cm (each vertex to the
  nearest point of the body, all the way at the cut, not at all 3 cm up); cut both with a plane
  (`bmesh.ops.bisect_plane`, a clean edge where deleting vertices leaves a saw); let the head run 4 mm under
  the body's edge and 0.6 mm inside it; multiply the head's skin toward the body's colour at the cut (draw
  the neck's triangles into the texture by height to know which texels); fill the holes left where the bust's
  collar was taken out, each new face taking the texture at its own corners. The bust's collar stands higher
  behind the ears than in front (its skin ended 1.31 m up in front, 1.35 at the sides, 1.41 at the nape), so
  a level cut left the nape with no skin from either model: measure where the head's skin ends by angle round
  the neck and let the cut climb to the nape. A cut that is a height for each place across the neck is still
  one `bisect_plane`: lower every vertex by the cut's rise where it stands, cut level, raise them again. Put
  lower, nearer the neckline, the cut ran through the shade of the bust's collar: stay above it.
- **A long skirt needs `"skirt": <hem height>` in the fit.** The fit parts legs that touch, and the weights
  come from a body with two legs, so a dress to the ankle got a slit up the front and the back. With the hem
  given, the cloth above it shares the two legs' weights across its width and is not cut.
- **A skirt hangs from the hips: `"skirt_hang": 0.65` in the fit.** Weighted to the legs alone, a skirt is two
  trouser legs joined. Standing with the feet under the hips, the halves of a skirt that was generated on a wide
  stance (ankles 22 cm out) folded over each other down the front, a dark wedge with a pale sliver at the hem
  (32% of the front's cloth across the middle), and on a stride the hem went as fast as the shin and rose 19 cm,
  showing its underside. `skirt_hang` moves that share of each leg's weight on the cloth to the hips: at 0.65
  the wedge is gone (1%), the hem rises 6 cm and moves at 0.57 of the feet's speed, and the boots step out from
  under it. At 1.0 it is a stiff bell. The cloth is found by the clothes' own colour (a fold's shade and the
  hem's dark underside count), so a boot's top under the hem stays on its leg; near the hem the faces that
  join the two are cut, or they stretch 5 times standing still. It is for standing and walking: seated, a
  skirt that hangs from the hips falls through the seat, so fit a second file without it for a seated shot.
- **A thick sleeve bends like a hose: `"elbow_band": 0.035` in the fit.** The weights come from a thin
  stand-in body, and its blend between upper arm and forearm runs 11 to 14 cm along a sleeve 6 cm thick. A
  point bends the elbow 46 degrees, and spread over that length the arm reads as one curve with no elbow in
  it. `elbow_band` keeps the two bones' total on each vertex and splits it by where the vertex lies across
  the plane that halves the elbow's angle, over that many metres and nowhere else. At 0.06 the check passed
  and the wide view looked the same as before; at 0.035 the under side of the sleeve has a corner that reads
  from across the room, with one crease inside the bend. Measure it by putting each vertex where each bone
  alone would carry it: the length of arm that is more than 4 mm from both is the bend (0.11 m before, 0.01 m
  after, on one character; 0.14 m on another whose sleeves are as thick). Look first at whether the elbow
  joint is in the middle of the sleeve (slice the arm and compare each slice's middle with the joint): a
  joint at the tube's edge also bends as a hose, and no weights mend that. The shoulder end keeps its share
  of the spine, so the arm still leaves the body in a curve: that part is the dress, not the elbow.
- **An arm modelled against the body: `"armpit_blend": 0.08` in the fit.** A stocky figure's thick bare arm,
  or a wide sleeve, in an A-pose runs into the side of the chest for 10 cm and more under the armpit with no
  surface between them. The weights then go from all arm to all body across one 3 mm edge, and when the arm
  comes down to the side that edge is 13 times its length: the face loop fails with "the skin stretches 4.7x"
  on a model whose face is fine. Find where a stretch is before mending the part the loop is named after
  (list the longest edges against their rest length, with each end's groups). Cutting arm from body would
  open the model along the join. `armpit_blend` spreads the change over the skin round the join instead,
  from that many metres under the shoulder joint down to 7 cm above the elbow (lower, it widened the
  elbow's own blend from 0.035 m to 0.11 m and the elbow check failed).
- **A bare arm's wrist can be given: `"hands": {"wrist": 0.145}`.** With no cuff, the fit cuts a hand off at
  the arm's narrowest slice, 9 to 30 cm up from the fingertips. On an arm that wears a ring or a bracelet at
  the wrist, or thins toward the elbow, the narrowest slice is not the wrist: one figure's arms were cut 6 cm
  apart, the hands came out 25 and 31 cm long, and the fit scaled the better one 1.24 times to match. The
  number is measured along the arm from the middle of the fingertips to the cut, not from the longest finger:
  the fit's own "cm from cuff to fingertip" reads about 11 cm more. Take it from the arm the fit cut well
  (fit once without it and read the log). A cut through a bracelet pulls the arm's end across to whatever
  is nearest, a spike to the belt on that figure.
- **A hanging arm clears the hand in every shape it takes, not only relaxed.** The rig tips a fitted arm out
  at the shoulder until the hand is 12 mm off the hip. Measured with the relaxed hand alone, a grip and a
  fist curled 1.5 to 2 cm into a skirt that hangs wide of the hip, and the hands loop failed ("left hand
  3 cm inside the body") on a body whose hands were right in every shape. The clearance is now measured
  with the relaxed hand, the hold, the grip and the fist together (`HANG_SHAPES`): one long-skirted figure's
  arms hang 1 to 1.5 degrees wider, a trousered one's 0.4. When a hand reads as inside the body, compare the
  hand's own vertices with the body's beside them before blaming the probe.
- **The hang is measured with the hand as it will hang, against the body's faces.** Two things were wrong
  with the clearance on a broad man in a belted tunic, whose grip read "4 cm inside the body". The hand was
  put in line with the forearm, but a generated hand leaves its arm at an angle (10 to 24 degrees) and the
  rig keeps that angle: with the arm tipped 12 degrees out, his fingertips hung 2 cm nearer the leg than the
  measure thought. The hand is now carried as the forearm carries it: along the forearm, and about it by the
  plane the elbow bends in. Turning it by the forearm's direction alone was right for him and 5 degrees too
  wide for a slim woman, so prove a change like this on two bodies. And a hung skirt or a long tunic is a
  few long faces with vertices 3 to 6 cm apart: against vertices alone a fingertip passes between them. The
  body is now its vertices and points 8 mm apart on every face wider than that. His arms hang 1 degree
  wider and hers 1.7 (10.2 degrees, 12 allowed), each with the relaxed hand 12 to 25 mm off the cloth.
- **How deep a hand is in the body is measured to the surface.** The contact check asked which side of the
  surface a fingertip was on, then took the depth from the nearest vertex. Under a long face of cloth the
  nearest vertex was 3.2 cm away from a fingertip 2 mm under the surface, and the check said 4.4 cm. For a
  probe that is inside, the depth is now taken to points on the faces as well.
- **A check written on one body carries that body's sizes.** Three of the screen test's checks failed on a
  second character for what he is, not for a fault. A limit on the fingertips' spread in metres (0.065, set
  on a hand 7.4 cm across the knuckles) fails four thick fingers side by side on a hand 12.6 cm across:
  judge a bigger hand by its finger bones (fingertips no more than 1.15 times as far apart as the knuckles,
  and no wider together than the knuckles). A sleeve check that finds the cuff by the forearm's colour finds
  skin on a bare arm and measures a cuff that is not there: when the forearm is the hand's own colour, say
  so and skip it. And the elbow's measure (how far each vertex is from where either arm bone alone would
  carry it) also counts skin that shares the chest's weight under `armpit_blend`: 9 cm of "hose" on an
  elbow that is 2 cm. Count only vertices the two arm bones carry between them, and give the rest as the
  shoulder's blend.
- **Painted brows can be slimmed after the fit.** A kept face keeps the model's brows, and a generator
  paints them as slabs, 10 to 14 mm thick and near black. All in the texture: read the skin round each brow
  mark into a picture from the front out of the texels themselves (each texel put where it is on the face,
  the brow ridge's underside included: it faces down, and left out it stays as a dark sliver under the new
  brow), flood the dark from the mark, end the brow where its upper edge jumps (past that the dark is hair),
  draw a new band inside the old one, paint skin where the old one was from the skin above and below, and
  write the changed texels back. At 0.55 of the thickness, taken more from below than above, with the tail
  thinned and the black mixed most of the way to a dark brown, a heavy scowl became a brow. It has to run
  after every fit, as a painted mark does.
- **A mark the generator will not place (a scar on one cheek) is painted after the fit.** Cast rays at the
  face from the front along the mark's line, turn each hit into a texel through the face's UVs, and darken
  those (`work/v4/face/after_fit.py`). The same script sets her resting face: the generated head rested with
  its mouth turned down and its brows drawn in, and a third of the rig's own smile plus a 3 mm lift of the
  inner brows, put into the mesh at rest, made it neutral. Whatever the rig reads from the fit (the line
  where the lips meet, the brows' places) has to go through the same change.
- **A mark on the wrong cheek is moved in the texture, and it is in the mesh too.** A head made from views
  that drew a scar on the left cheek has it there in paint, and a kept face keeps it. What moved it, with no
  image model: unroll both cheeks round the head as two pictures (rays in toward a vertical axis through the
  head, angle across and height up, the right cheek mirrored so the two lie over each other; a ray that hits
  hair goes on to the skin under it); find the mark as thin cells darker than the skin round them and absent
  from the other cheek; fill them from the skin on both sides of each line; draw the wanted mark on the other
  cheek along points placed from the face's own marks (eye, mouth, half width), in the old mark's own colour;
  then write only the changed cells back, texel by texel through each face's UVs, so untouched skin keeps
  every texel and there is no patch with an edge. A front projection would do for a mark near the nose; a
  cheek turns away from the front, and unrolled the widths stay true. Two things the first result hid. In
  flat light the cheek was clean, and in the scene's light the old lines were still there, pale: the
  generator had cut the scar into the surface as well, a groove under each line. Smoothing the vertices
  under the old lines toward their neighbours took it out, with two cautions: the mesh is split along the
  texture's seams, so vertices at one place have to move as one point (unwelded, one vertex went 11 mm and
  dented the mouth's corner), and nothing should move more than a groove is deep (2 mm here). And a copied
  patch was the wrong idea from the start: the model's mark was two crossed lines 6 cm long where the
  picture has one hooked cut, so the mark is drawn, not copied. Check it as the share of each cheek that is
  thin dark line, one cheek against the other (a clean cheek still has half a percent, the crease under the
  eye): 0.011 to 0.043 before, 0.022 to 0.006 after. The script runs after every fit, since a fit starts from
  the model.
- **Head and body are separate models.** A full-body A-pose sheet gave a clean body (12,000 faces, arms clear
  of the cloak) with a face of a few smeared texels: the head is about a tenth of the picture.
- **Making the views with an image edit model:** Qwen-Image-Edit turned a front bust to either profile and to
  the back at the first try, but would not turn it to a three-quarter on the unmarked side (it stayed frontal,
  or blurred). What worked: mirror the good three-quarter (`ffmpeg -vf hflip`), then one edit, "remove the scar
  from her cheek, change nothing else". For the full body, describe the A-pose in numbers (arms 40 degrees
  below level, away from the body, feet under the hips) and take a few seeds: one of two came out right. Name
  the files by what faces the camera (`profile-rightcheek.png`), not by the direction of the turn.
- **Output:** about 1.1 million faces raw, 55,000 after `simplify=0.95`, one 2048 px texture in scattered
  islands, the bust in a unit cube (scale it yourself). The face is one painted surface: it cannot act.

## A generated head on a generated body, and a held drawing that moves

A head made from four views is the face; a body made from one picture has a poor one. Joining the two and
fitting the result gives a character that stands, blinks and holds a pose. What a cast of three taught
(`projects/ireland-in-the-telling/characters/cast/rig/`: `prep.py`, `combine.py`, `build.sh`):

- **Turn, stand and reduce first.** A model from an API may face +x and stand anywhere: turn it to face -y, put
  its feet on the floor, centre it on its head (not its arms) and scale the body to the character's height. A
  two-million-face bust goes through the seam-safe `reduce` to 150,000 before anything loops over its vertices.
- **Give the head's scale and place by hand, from landmarks.** Matching the bust's face to the body's own face
  with scale left free ran away (0.32 for a true 0.45): a long narrow face on a rounder one has a better fit
  small. Read the eye line, the mouth and the chin off gridded front stills of both, take the scale from
  heights (crown to eye, eye to chin), and set the move so the chin sits on the body's chin and the neck over
  its neck. A bust's neck can stand 5 cm in front of the body's: the neck's axis is measured, not assumed.
- **Colour alone does not tell skin from cloth.** Shaded skin under a chin is nearer a tan tunic, an orange
  cape or dark hair than it is to a lit forehead. Sample skin on the neck itself, leave out a class that only
  exists below the cut (a tunic), and call everything within the neck's own radius skin up to the chin.
- **Do not cap the body's open neck.** On a body of 40,000 faces the cut neck is a short loop, and a hole
  filler closes it with a lid painted from all over the texture, in stripes. The head's neck goes inside it.
- **Keep the head's own colours.** Matching the head's skin to the body's changes the face that was chosen (one
  head was lightened by 20 to 45% a channel). Grade only the head's neck toward the body's skin at the seam.
- **Hair worn up, a ponytail and a beard need telling apart**: what hangs below the cut is kept behind the
  neck for a ponytail, in front for a beard, and not at all for a bun, or a hood of hair's colour comes too.
  The body's own hair below the cut is taken off behind (a bun) or in front (a beard), not both: shaded neck
  skin and a brown hood read as hair.
- **A ragged neck is counted in open edge.** One join left 0.84 m of edges round the neck that ended in
  nothing, with a liner or the dark inside showing between them as a band of patches; mended, 0.04 m. Four
  things closed it, each a setting of the join (`combine.py`, all off unless given):
  - the line raised to where the head still has skin all round (`"rise"`, from the front too: a bust's collar
    starts higher at the sides), and everything inside the neck's cylinder under the chin counted as skin
    (`"neck_is_skin"` at the cylinder's own radius: shade under a jaw is nearer a dark cloak in colour, and
    dropped it left teeth along the line);
  - the hole the body's own ponytail leaves on its nape closed in the dress's colour, as a high back
    (`"body_fill": "dress"`). That hole runs into the neck's open top, so the fill is cut into triangles and
    each is the dress behind the neck and skin elsewhere; filled as one face it was a stripe from all over
    the texture;
  - a bust's collar classed as hair and left as a dark fan under the ears snipped by class (`"snip"` takes a
    seventh item, a class's name, and only that class goes: the neck's skin in the same box stays);
  - the ponytail below the bust's flat base (`"tail_paint"`): the faces that close it have corners in
    different patches of the texture and draw whatever lies between (pink, teal). No texel of such a face is
    its own, so each is drawn from one texel, the darkest of its corners; painting texels cannot reach them.
  - no lid across either neck (`"open_neck"`, and the body's fill takes its faces across the neck's top out
    again). A hole filler closes the head's cut neck and the body's open top as it closes any hole, each
    with a flat lid at the line. Where the head's neck is narrower than the body's opening the lid's rim
    shows round the join as a level shelf: in plain light it passes for skin, and a rim light picks it out
    as pink patches (12 and 9 cm2 faces on one neck). Open, the two edges lie tucked one inside the other.
    So count open edge with nothing behind it (a point 4 mm past the edge that is still within 3 mm of the
    mesh is a tucked edge): 0.19 m before, 0.07 m after, where the plain count says 0.84 and 0.78.
  The gain that grades the head's neck to the body's is read in front, under the chin's painted shade: right
  there (1.3 to 1.6) and far too much at the sides, which came out as pale patches. `"grade": [r, g, b]`
  sets it by hand (1.1, 1.18, 1.18 here). Read by sector round the neck it was no better: each sector's own
  shade is in its reading.
  What did work is `"seam_blend"`: the two skins' colours read at each angle round the line and the head graded
  to the body's there, in place of one gain. Three things made the first sector reading useless, and each is
  worth knowing for any reading taken off two generated models. A neck has too few vertices in a band 8 mm
  tall (one sector of 36 had skin on both sides, read from vertices). Points taken on every face near the line
  also read the hole filler's faces and whatever lies inside the neck, so the front read pale where the eye
  sees shade. Rays cast in toward the neck's axis read what a viewer sees, and showed the cause of the line:
  the head was painted with the chin's shade on one side of the front only (0.43 at 30 degrees one way and
  0.61 the other, against a body at 0.55 all round), so no single gain could be right. Three more, on the
  painting: give each texel its gain from its face's corners, not one gain a face (a body's faces are
  centimetres long); measure the bleed past a face's edge in texels along each edge, since a share of the
  face's size is many texels on a large face and none on a sliver; and give a texel between two patches to
  the face it is nearest. `"share"` is how much of the step the head makes up. At 0.5 both sides move, and a
  body with a 2048 texture in many small patches showed every patch's edge as a faint crack, so the head
  takes all of it here (1.0). Teeth along the line were not a colour at all: they were gaps in the body's
  edge with the dress's inside showing through. `"under": 0.014` runs the head's neck 14 mm down behind the
  body's edge (4 mm before) and `"tucked"` gives that hidden part the colour the two meet in, so a gap shows
  skin. In front the ring to ring step went from 0.099 to 0.087 and the open edge from 0.067 m to 0.035 m; a
  faint level line is left, which is the body's edge standing 0.6 mm proud, not a colour.
- **A short thick neck under a beard: read both models round the neck before choosing the line.** One stocky
  bearded man's join left 0.54 m of open edge and no neck to speak of. Rays cast in toward the neck's axis
  every 20 degrees and every centimetre of height, printing the radius of the first hit and whether it is
  skin, hair or cloth, on the body and on the head, showed all of it at once. Five causes, each a setting:
  - the neck's cylinder (`"nr"`) was narrower than the neck (0.09 m against skin at 0.092 to 0.105), so at the
    sides both models ended on the cut's own height with nothing tucked behind. The cylinder has to hold the
    widest skin of both necks;
  - the line was level, and the head has no skin at the nape below its hairline (a bust's hood starts
    there) while the body has 5 cm of it. The line (`"rise"`) follows where both have skin at each angle:
    low in front behind the beard, up 4 to 6 cm at the sides, 9 cm at the nape;
  - the body's collar stands 2 cm up the nape, above the cut. Raising the cut for it takes the same 2 cm off
    the head's jaw and beard in front. `"body_cut_behind": 0.025` keeps the body that much higher behind the
    neck's axis only;
  - the rule that takes the body's own hair off below the cut took 126 vertices of lit collar and shaded
    skin, which are nearer grey hair in colour: that was the torn collar. A body with short hair has none
    to take (`"body_hair_below": -0.03`), and `"body_neck_is_skin"` counts everything the body has inside the
    cylinder above the cut as skin, as `"neck_is_skin"` does for the head. The join prints how many
    vertices went as hair and at what heights: read that count before the picture;
  - the allowance that keeps a beard below the cut (`"beard": 0.1`) also kept a strip of the bust's shoulder
    that is hair's colour, as a skin and grey smear across the collar. Set it to the beard's own length
    (0.05 here).
  Open edge 0.54 m to 0.09 m. A level cut by a plane (`"level_cut"`) is wrong for a beard: it ends in a ruled
  line, where the ragged end that deleting vertices leaves reads as hair.
  A sleeve of skin inside the join and a band where the rim light is kept off it are placed for one
  character's neck. On another whose join is 8 cm higher they sat inside the chest, and the rim lit the
  join pink. Give each character its join's heights, middle and reach.
- **A low-face body's hands tear when fingers are cut into them.** A 37,000-face body has a hand of a few large
  triangles: found by colour its edge is ragged, and at every tolerance tried the back of the hand came away in
  shards. Its hands as modelled (open, relaxed) on one bone are right for a held pose. Ask for more faces if
  the fingers have to act.
- **Mantles that are part of the body fail the forearm check, and that is the truth**: such a character stands
  and turns its head, and does not lift its arms.
- **A bright or pale iris is not "the dark shape beside the white".** A bright blue iris read as its pupil
  (1.7 mm for 18), and a blink came down in blue. The fit now counts what is clearly bluer than it is red as
  iris and never as white (`facepaint.measure_eye`). A pale grey iris with almost no blue in it is still read as
  its pupil: the blink is clean, the iris does not slide in a glance. With a heavy painted lash line it is worse:
  the lash's outer wing is then the thickest dark shape beside white and is read as the iris, and the lid's edge
  is cut round it, so a blink comes down ragged with a notch in it. Colour cannot tell such an iris from the
  white (0.61 against 0.55 to 0.80), so say where it is: `"iris": [[x, z, radius], [x, z, radius]]` in the fit's
  face, on the model as `eyes` are (character's right, then left). Read the numbers off the eye patch the fit
  samples (0.8 of `eye_size` wide and 0.75 of it tall either side of each eye, 0.2 mm a sample).
- **Two faces that differ by how wide the eyes are come out alike on a kept painted face**, which cannot widen
  them. `hopeful` and `worried` both used the worried brow, and the skin over the eyes moved 0.0 mm between
  them. A kept face now reads `FACES_PAINT` (`lib/blender/character.py`): hope lifts the whole brow (`"hope"`
  in `BROWS`) with a wider closed smile, worry lets the lid down a little. The clay cast and faces with the
  rig's own eyes are unchanged. Two settings in the fit's face go with it, both off by default: `"brow_tilt"`
  (0.6: how far a kept brow's skin tilts with the control; 0.9 sloped heavy level brows in worry and took
  `brow_squeeze` from 0.72 to 0.59, where under 0.5 fails) and `"iris_in"` (0.85: how far the iris slides
  toward the nose at a full glance, in its own radii; on an almond eye whose iris sits near the inner corner
  0.55 keeps 0.59 of it in the opening where 0.85 kept 0.48).
- **After a point the arm is down again.** `point` left the arm's pose as "point" when it brought the arm
  back, and arms swing in a walk only when they are down: a walk after a point carried both arms stiff (0.00 m
  of swing on a screen test, 0.36 m once mended).
- **A head that turns on square shoulders reads as a puppet.** `look_at` gave the whole turn to the neck and
  the eyes. It now takes `chest=` (or the character's `look_chest`, 0 unless its description gives one, so
  nothing existing moves; a character's own share is used only while it stands with its arms down, since a
  chest that turns under a hand held on a table, a glass or a board drags the hand off it). Turning it on for
  every fitted model was tried and taken back: a seated figure's hand jumped 6.6 cm off a pint, and one fitted
  body's skin stretched 4.2 times at the waist under any chest turn, so prove it on a body before giving it one:
  that share of the turn is the chest's, keyed two frames behind the head, and the neck and eyes share the
  rest; a look back to the front brings the chest back. 0.25 on a look 63 degrees aside turned the shoulders
  15 degrees of the head's 50 (a share of 0.29; a fifth to a third is a person). The chest is one bone from
  the pelvis, so the hips come round with it: keep the share under a third on a standing figure.
- **The jagged lower lip of a kept face's open mouth was the face coming through the mouth.** The dark behind
  kept lips is a sheet 1 mm off the face that follows the jaw's field point by point, and the face's own
  triangles stretch in straight lines across the same strip, so 7% of the sheet's points were behind the face
  (0.8 mm at most) and each showed as a tooth of a saw along the lip. With the jaw down the sheet now stands
  off further toward its foot (`KEPT_PROUD` in `lib/blender/face.py`, 6 mm on a head 0.42 m wide at full
  open, the teeth 0.6 of that so they stay in front of it). To see a mouth open, set the head's `jaw` and the
  mouth's `open` on a saved scene and render it from 0.2 m: at a screen test's distance it is 20 pixels.
- **A ponytail on a generated head is a handle until it has a bone.** The hair is one shell on the neck's
  bone. `ClayPerson.sway_hair(f0, f1)` (new `lib/blender/hair.py`), called after everything else is keyed,
  finds the tail (hair's colour, behind the neck, below where the hair first narrows to under 0.7 of the
  skull's width), gives it a bone at the tie with the weight ramped in over 5 cm, and keys that bone as a
  damped spring trailing the head: no simulation, no cache, a second for 290 frames. Two things found on the
  way: the narrowest hair behind a head is the tail's own tip, not the tie; and a spring damped against the
  room drags the tail back in any steady walk (5 cm on an 11 cm tail), so damp it against the speed of where
  a rigid tail would be and only a start, a stop or a turn swings it (2 to 3 cm). It returns None on a body
  with no tail. Loose strands beside a face are not swayed.
- **The face loop passing is not a look at the face.** It checks that the mouth travels and the eyes are the
  painted size. A lid in the socket's shade, a ragged lid and a band of teeth all pass. Look at every tile of
  `faces.jpg`, the blink and the grin enlarged, before calling a face done.
- **The drawn look on a scene built by the toolkit:** reset the scene's look, exposure and gamma before the
  passes. With them a white figure in the outline pass came out grey, and the draw step took the grey as line
  everywhere: dark blotches across a face. And a fitted character's eye patches are read for colour only: lit
  by their own flat normals they are a shade darker than the skin under them, and drew as a hatched box
  between brow and eye. Hide them in the light pass and the surface-coordinate pass.

**A held drawing with small loops** (`sets/first-sight/hold_shot.py`, `hold_clip.py`). A full-acting shot
through the drawn look read as a filtered render: everything moved, so every stroke rode a body turning in true
perspective. What reads as a drawing that moves is the opposite: one pose, and two or three small things that
move.

- **A loop that closes exactly is two shapes of the mesh,** a sine and a cosine of one wave, keyed with
  cos(wt) and sin(wt): they add up to a wave that travels, and a whole number of cycles in the loop makes the
  last frame lead into the first with no easing. A cloak's hem: simulate the cloth once in a light wind, keep
  the last frame as the mesh, and run the wave along its normals over the lower part. Loose strands of hair:
  the dark vertices that hang below the mass of the hair, swaying from their roots, the tips most.
- **Make the cloth's wave outward only.** Move the held cloth out by the wave's own height first, so the
  inward half of the wave comes back to where the cloth hung. A wave both ways put a cloak inside a sleeve for a
  quarter of the loop.
- **Hold the picture by the passes, not by eye.** Draw every frame, then keep the first drawing wherever the
  passes (colour, light, surface coordinates) are the same as on the first frame, and use the new drawing only
  where they differ, the patch grown by a few pixels and feathered. Outside the loops the clip does not change
  by one grey level; 8% of the sheet was ever redrawn.
- **The camera moves on the finished sheet,** on every frame, while the drawings change on twos: a window that
  starts on the whole sheet and closes on the face. Draw the sheet 1.5 times the clip's width so the close end
  is not enlarged.
- **Compose for the paper.** What is not drawn is paper, so leave out what would only be a dark mass (a hull's
  side from over the water) and give the gaze empty sheet to look into.
- **A wave too small is flicker.** A 1.6 cm wave on the hem changed the picture less from drawing to drawing
  than the strokes' own flicker did. Measure both: the mean change between drawings (the move) and the second
  difference over three (the flicker), in each patch that moves, and the change across the loop's join.
- A drawing at 1920x1080 with a character, a cloak and a deck took 12 s (four passes and the draw).

**Terrain for a map in the same look** (`sets/map/`: `dem_fetch.py`, `terrain_prep.py`, `base_map.py`).
Copernicus DEM tiles are free from its public bucket with no account (carry its credit line). A grid of
heights becomes one mesh under an orthographic camera fitted to the map's window, so lines drawn in 2D (coast,
rivers, a route, names) land on it. Raise heights about 12 times: an island 1 km high and 450 km long does not
shade at its true height. From above, "light from the upper left of the page" is a different turn of the sun
than for a figure seen from the front (the page's top is +y, not +z). The look shades lightly on purpose, and
ranges 10 to 30 px across drew as a few strokes: carry the relief in the wash as well (the ground a shade
deeper on slopes turned from the light). Take the coast from the elevation model, not from a coarser outline,
or the two disagree along every bay.

What a second session on the map found (lakes, rivers, places, and the close end of a zoom):

- **Natural Earth is too thin for one island.** At 1:10m it had Ireland's six biggest lakes at 20 to 70 points
  each, and of the rivers only the Shannon, Suir and Barrow. OpenStreetMap through the public Overpass API has
  every named river as a waterway relation and every named lake as a polygon (credit "© OpenStreetMap
  contributors", ODbL). Ask by name, not by area: Overpass cannot filter by size, and a whole island's water is
  far too much. Names are not unique (two Loughs Derg, four Blackwaters, two Loughs Gill): pick by id. A lake's
  `name` can be bilingual ("Lough Corrib - Loch Coirib"); match `name:en` too.
- **Keep every Overpass answer on disk.** The public servers answered 502 or timed out on about half the calls
  in one evening. Retry against a second server, check the answer is JSON before saving it (a busy server sends
  a page), and never fetch twice.
- **An elevation model has no lakes.** A lake's surface is above the sea, so the model's land includes it: cut
  lakes from the land with their own outlines, flatten their light (no hatching), and keep tree marks off them.
- **Water draws in its own pencil, after the look.** Rivers laid in the outline pass came out as a pale bleed the
  width of a hill's hatching. Drawn after the look as strokes in a slate colour (the routes and places are
  drawn the same way in the title colour), they read as water.
- **Names over a drawn surface need a halo.** Dark text on hatched forest did not read; paper showing round each
  word (the text dilated, blurred and laid as paper at about 60%) does, and is what a map engraver does.
- **Layers by episode.** Keep the forest as a mask of its own (land, less lakes there by that episode, less
  cleared ground) and save it beside the still, so a later episode can clear plains and burst lakes without
  touching the land.
- **At 30 m the model and the mapped coast agree.** Copernicus GLO-30 (same bucket, `COG_10` in the name) put
  Bantry Bay's shore within 1 px of OpenStreetMap's coastline at the median and 2 px at the 95th percentile,
  at 29 m a px. A hillshade worked out from the heights in numpy, under the same sun, is enough for one still;
  Blender is for when strokes must ride the ground through a camera move.
- **A zoom over held sheets.** A drawn sheet holds up between about 0.6 and 1.6 times its own scale, so each
  carries a step of about 2.6 times: four sheets for a 17.6 times zoom (a whole island to one bay). Tree marks
  and hatching must be seeded in map coordinates shared across the sheets, or the forest boils at each
  dissolve.
