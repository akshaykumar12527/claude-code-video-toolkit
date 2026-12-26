# A painted world: 3D in front of painted plates (experimental)

Part of [Blender in the toolkit](../blender.md), which has the setup, the timings and the list of pages.

For a series whose look is a painting (a folklore channel's oil landscapes), the near world is 3D and the far
world is the painting: a deck, a shore or a doorway the camera moves through, against a painted sky and land.
First tried on "Ireland in the Telling" (the first sight of land from a boat:
`projects/ireland-in-the-telling/sets/first-sight/`, a project-level build script, not yet a set kind here).

- **One painting, cut into depth layers.** Paint the whole view once (Ideogram 4 from a JSON caption, with the
  horizon on a stated row and each landmass in its own box, apart from the others), then cut it: sky, far land,
  near land. Find the land by walking up from the horizon while each pixel is land (greener than the sky, or
  yellower, or darker than the brightest sky in its own column: pale far hills are only a few per cent darker
  than the haze behind them), so cloud above the land is never taken. Close notches in a near outline with a max
  then a min over the columns. Fill the sky behind the land from the sky round it (a pyramid fill). Below the
  horizon goes: the sea is 3D. Flatten the layers again for the single-plate version, so both show the same
  pixels.
- **Compress the depths, and line the layers up from the first camera position.** At true scale a headland 5 km
  away does not move while a boat goes 20 m. Hang each layer on a plane at a compressed depth (sky 3 km, far
  hills 420 m, headland 150 m), sized to span the same angle and with its horizon row on the eye's level, so
  frame 1 is the painting exactly, and the land shifts against the sky as the camera moves. Parallax comes from
  travel across the line of sight, not along it: with the boat going 16 m straight at a headland 220 m out, the
  headland moved 10 px in 1280 against the single plate, which nobody sees. A sideways drift of 1 m/s (a
  current) and the headland at 150 m made the shift plain and still gentle.
- **Plates are unlit and the view is Standard.** An emission shader on the picture and `view_transform =
  "Standard"` keep the painted colours as painted (AgX and a lit plane both change them). Take the world's and
  the sea's colours from the sky plate just above the horizon, so the 3D meets the painting.
- **The sea:** the Ocean modifier (it is in the macOS build) over about 800 m, a flat plane beyond it, and the
  sea's colour mixed toward the horizon colour by view distance (Camera Data), so it fades into the painted
  haze. A smooth sea mirrors the bright sky as a hard white patch with straight edges (screen-space reflections
  stop at the frame's edge): roughness 0.26 and `Specular IOR Level` 0.32 soften it. Turn the sun's
  `specular_factor` to 0: a soft sun (a wide `angle`) mirrored in a rough sea is a broad column with hard
  vertical edges, which no painting has; the sea still reflects the painted sky.
- **Mist as cards, not a volume:** banks of fractal noise stretched sideways, on planes at several depths, their
  alpha keyed down over the shot. They cost almost nothing, they parallax like the land, and the reveal is
  timed by their keys.
- **A standing eye sees little of a deck.** At 1.65 m with a 30 mm lens level on the horizon, the bottom of the
  frame meets the deck 6 m ahead. Use a longer deck, the camera further back, a 26 mm lens, and a move that
  starts tilted down on the deck and rises to the horizon as the mist thins.
- **A toolkit character on a set the spec does not know** (Cessair on the boat): build her with the rig's own
  classes (`ClayPerson(id, cast.resolve(entry, base))`, `place`, then the verbs on the scene's frames), as if
  the deck's top were the floor, then parent every object she made that has no parent to an empty on the boat
  at the deck's height, its parent inverse left as identity. Keep that empty in a collection: an object in none
  is not saved, and everything parented to it falls back to the world origin in the file (she stood a metre
  under the deck, at the water). Aim each look on its own frame in the deck's measure (the boat moves under
  her). A hand laid on a rail rides the chest, so a `lean` lifts it off: lay it again every few frames through
  the lean with `reach`. The hand on the rail and the eyeline are then measured from the bones on every frame
  (`cessair_shot.check`).
- **A face and what it looks at cannot both face a camera that sees both.** From behind her, looking at the
  coast she looks at, the best a camera gets is a lost profile (cheek, brow, the line of the nose): about 130
  degrees from her face's direction, whatever the lens. Plan a reverse shot for the expression, and check it
  there. For a look in which the eyes lead the head, that reverse is three-quarter front, from outboard: the
  thing she sees is then not in the shot at all, which suits the beat (her face first, then a cut to what she
  sees). Read it off the frames: here the eyes had come to rest 11 frames before the head moved.
- **A pointing arm reads from a lens it points across, not along.** With the target behind her, the arm that
  points at it points away from the lens and is a stub. Put the lens where the person she speaks to stands.
- **A hand on a rail she faces sits higher than on a rail beside her.** The wrist 3.8 cm above the rail put
  the fingers 3 cm into it when she turned to face it; at 7.8 cm they lie on top.
- **Blender 5 keyframes are in layered actions:** `action.fcurves` is gone; read them as `lib/blender/kit.fcurves`
  does (layers, strips, channelbags) to make keys linear.

## Lit 3D that reads as paint

The second half of the same test: the 3D in front of the plates (a character, a deck, the sea) painted like
the plates, toward a style frame the owner supplied. The modules are project-level
(`projects/ireland-in-the-telling/sets/look/painterly.py`, `sets/first-sight/style_shot.py`); what they taught:

- **Bands of light, as an emission.** A white diffuse surface with the material's own bump, read back as a
  colour (Shader to RGB, EEVEE only), its brightness mapped onto 0 to 1 and cut by a colour ramp into a few
  tones (violet-grey shadow, half tone, warm light), multiplied onto the surface's own colour and put on an
  emission, so nothing is lit twice. A stretched noise nudges the brightness before the ramp, which breaks
  the band edges like a brush. A material keeps its texture and its bump.
- **Set the light range by measuring it.** The ramp only shows bands where the light's values fall across
  it. Render one still with the mapped light on the emission in place of the colour and read its percentiles
  over each surface: a face sat between 0.03 and 0.33 of a range written by guess, and a sea inside a tenth of
  its range, so both came out one flat tone. Each kind of surface gets its own range.
- **A rim is thin and has a direction.** Layer Weight's facing, as it comes, is a sheen over everything seen
  at a slant: a deck seen along its length went chalk white and dark hair went brown. Raise it to a power
  (2 to 3), multiply it by how far the normal turns toward the rim light, and leave it off decks and floors.
- **Strokes sit in Generated coordinates on anything that bends.** Object coordinates swim through a
  character as the armature moves it; Generated stays on the skin. Things that do not bend take Object, with
  the stroke long along the grain.
- **A glossy layer added over the emission lights the whole surface,** since it has no Fresnel: 0.25 turned
  dark wet timber pale. 0.05 is a sheen.
- **The whole frame through the compositor's Kuwahara filter** (anisotropic, about 5 px at 720p) puts one
  brush over the 3D and the painting, and did more for "this is a painting" than any shader setting. In
  Blender 5 the compositor's tree is its own data-block: `scene.compositing_node_group =
  bpy.data.node_groups.new(name, "CompositorNodeTree")`, an output socket made with
  `tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")`, a `NodeGroupOutput`
  node, and the filter's settings are inputs (`Size`, `Type`, `Sharpness`), not properties.
- **A camera that follows a head is keyed on every frame.** A close camera keyed to the head's place every
  other frame is on the head at the keys and off it between them. In a walk the face sat one to two pixels off
  its path on alternate frames, which the owner saw as a shimmer on the face and which looked like a fault in
  the paint. With planes, grain and strokes each turned off the flicker measured the same; the head's place in
  the picture did not. The check: the head's place in the picture on each frame, four differences over 16, is
  the part that goes one way on one frame and back on the next (0.43 px a frame in the walk before, 0.04
  after).
- **No carved planes and no rim light round the eyes.** A carved plane's edge across a socket is a hard dark
  patch under an eye, and where it falls moves with any change to the mesh. The planes' share fades to nothing
  within 2 to 4.5 cm of each eye's mark. The crease at an eye's inner corner and the edge of the rig's painted
  eye patch take a rose rim as a pale shard that comes and goes as the head turns: the rim is masked there too.
- **A fitted face can be softened by shape after the fit.** Small smooth moves of the head's own vertices
  round the face's marks (a jaw 8% narrower at its corners, a nose drawn back 18% of its reach, lips 20%
  fuller, 2 mm on the cheeks) change how a face reads and the kept paint rides along. Leave the skin beside
  the eyes and the brow ridge alone: the rig's eye patches sit at the marks' depth, and skin drawn back beside
  them leaves the patches proud, with dark sockets and a pale edge. Run the face loop after it.
- **Eye patches keep their own shading.** A fitted character's eyes are flat planes in front of the face.
  Painted like the skin they fall into the shadow band whenever the plane faces away from the key (a violet
  patch round each eye); painted any fixed tone they show as a box across the eyes. Lit by the scene they
  follow the light and sit in the face, though the lids come down a little grey in a blink.
- **A generated model's texture is hundreds of small islands laid side by side,** so a texel's neighbours in
  the picture are not its neighbours on the body. Recolouring a costume by colour with a blur over the picture
  to mop up flecks bled each island into the next (grey patches across a maroon mantle). Give each texel to
  the mesh face that owns it (rasterise the UV triangles), let each face take the cloth most of its texels
  are, and let a face out of step with its neighbours on the mesh take theirs. Small patches of another class
  wholly inside a garment are flecks, or the brooch. A second material on the same body (the hands, from
  another model) has its own picture over the same UV square: only faces showing this picture own its texels.
  At 1024 px the texture is soft in a close-up; that is the model's, not the look's.
- **A plate along any direction, and at any size.** Put the plate's middle at a distance along a direction
  from the first camera position and turn the card by that direction less 90 degrees. Its eye-level row goes
  on the lens's level; a row is then `scale x eye height / (water row - eye-level row)` metres, and at scale 1
  the painting is seen as its painter saw it. A near shore painted from the beach filled the frame with
  trees: at 0.62 it is a coast further off, and the painted sea below eye level is behind the 3D sea anyway.
  A plate may be mirrored to put its land where the shot wants it. Check both of its edges against the frame
  through the whole move, and hang the same sky again, larger and further, for what shows past them. A lens
  turned right away from the plates needs a sky of its own: the plates hang along one direction, and the
  reverse shot's frame was the world's flat grey. A far card of the painting's cloud along that lens, fading to
  the haze at the horizon, with two mist banks in front, filled it.
- **A tile seam in a painted plate is a straight line, and a straight line reads as a wall.** When an image
  editor grows canopy over open ground in a plate tile by tile, use one tile taller than the patch so no seam
  crosses it. Look at every plate at full size before it goes in a shot: pale streaks of grass on a far
  headland read as terraces once they are small in frame.
- **The Ocean modifier's cost is its repeats, not the frame size.** A 40 m tile repeated 20 by 20 took 7 s a
  frame at 640x360 and at 960x540 alike; 8 by 8 (320 m, all a hazed sea shows) took 2.3 s at 1280x720.
- **A painted sea is banded light too, not a mirror:** the same bands on the waves, foam from the modifier's
  foam layer (an Attribute node) broken by a noise, and the haze taking it by about 120 m when mist lies on
  the water. A hard line where the sea met the mist cards went when the haze came that near.
- **Give a deck a hull.** A lens that sees over the rail sees the rail's shadow on the water as a ladder with
  no boat under it. A mast out of frame throws a long dark line across the sea: turn off its shadow.
- **"Shadow buffer full"** in the log means shadows go missing: `scene.eevee.shadow_pool_size = "1024"`.
- **A hand keyed onto something on frame 1 arrives on frame 2,** and keys laid before frame 1 do not hold
  (`place` keys the arms on 1). Start the shot on frame 3. The `relaxed` hand shape lifts the fingers off a
  rail; a grip that eases is a shape between `grip` and `hold`, with the wrist a few millimetres higher.
- **A generated head can be reshaped after the fit, if the marks go with it.** The fitted `.blend` holds one
  mesh and the face marks the rig reads (`model_body["face"]`: eyes, brows, mouth, chin). Write the change as
  one function of a point (a longer lower face, a straighter nose, cheekbones, ears), run the head's vertices
  and every mark through it, and the eyes and mouth stay on the face; anything placed by coordinates (a scar)
  goes through it too. A young, round generated face took a third more length below the eyes before it read
  as an adult's. Planes can be painted in as well: smooth each mesh face's normal over its neighbours, score
  it by which way it turns (front and up light, down and to the side dark), cut the score into three tones
  and multiply them onto the skin's texels. That is form, not a light, so it holds as the head turns. What
  this cannot change is what is painted: large eyes stay large.
- **Stage from the picture's anatomy, not its description.** Which hand is on the rail and which cheek the
  scar is on were read wrongly from the frame at first; the thumb's side and the ear that shows settle both.
  A close shot of someone by the rail cannot also hold a mast on the centreline unless the lens is wide and
  well aft: work the angles out from the lens before building.

## A parametric human (MPFB): a face that can act

A generated model's face is one painted surface, so its brows move millimetres. MPFB, the MakeHuman add-on for
Blender, is the other kind of character: a human on one fixed mesh, shaped by about 1,100 named sliders, with
face movements as shape keys. First tried on "Ireland in the Telling"
(`projects/ireland-in-the-telling/characters/cessair/work/mpfb/`, project-level scripts). It is not prompted:
nothing reads a picture or a sentence. An agent chooses the slider values, which is where a likeness is lost.

- **Licences (read 2026-11):** the code is GPLv3; the bundled assets and the system asset pack are CC0, and
  MPFB's licence claims nothing over what you make with it, so renders can be published and monetised. Some
  other packs are CC-BY (hair02, hair03, the dresses): they need a credit.
- **Headless:** install it once as an extension (`blender --command extension install mpfb -s -e`, or from the
  Extensions tab). In a script, turn it on with `bpy.ops.preferences.addon_enable(module=
  "bl_ext.blender_org.mpfb")` and then import `bl_ext.blender_org.mpfb.services.*`. `addon_utils.enable` alone
  fails, because its services read its preferences as they load. Do not reset to factory settings in the
  script: that drops the preference again.
- **A person:** `HumanService.create_human(macro_detail_dict=...)` takes gender (0 is a woman), age (0.5 is 25,
  1.0 is 90), muscle, weight, proportions, height and a race mix. Detail is
  `TargetService.load_target(body, path, weight=w, name=n)` for files named like `nose-greek-incr`,
  `chin-height-incr`, `l-eye-height2-decr`; `TargetService.target_full_path(name)` finds one.
- **It ships a bare body.** Skin, eyes, brows, lashes, teeth, tongue and hair are in the CC0 pack
  `makehuman_system_assets_cc0.zip` (280 MB). Unzip it into `LocationService.get_user_data()`, which is all the
  add-on's own pack loader does. Then `HumanService.set_character_skin(mhmat, body, skin_type="MAKESKIN")` (a
  Principled skin, which a painted look can read) and `HumanService.add_mhclo_asset(mhclo, body,
  asset_type="Eyes")` for each part.
- **What moves the face:** the pack `faceunits01.zip` (CC0) adds the 52 ARKit movements (`browInnerUp`,
  `eyeSquintLeft`, `jawOpen`, `mouthSmileLeft`) as targets, loaded the same way. Worried was `browInnerUp` 1.6
  with a squint and a frown; raise `slider_max` to go past 1. The add-on's own older units
  (`data/targets/expression/units/<race>/`) work too, but `mouth-part-later` bared the teeth.
  `target_full_path` returns the first race folder it finds for those, so build their paths yourself.
- **Brows, lashes and teeth do not follow the face by themselves.** They are separate meshes, each vertex
  riding three body vertices (the part's `.mhclo`). `FaceService.interpolate_targets` copies shapes across only
  for its own ARKit and viseme key names; for any other key name, do the same sum with `Mhclo().verts`.
- **A painted look:** brows and lashes are cards of soft painted hairs with alpha. A shader that ignores
  alpha turns each into a black block: leave them out of the look, multiply the brow's alpha up to make it
  solid, and multiply its colour down to darken it. Planes can be put in the skin with a node (the object-space
  normal against one direction, cut into three tones), since the mesh is smooth and its UVs are one layout.
- **Its head on a fitted body** works as a still: scale the MPFB head so its eyes are as far apart as the
  fitted model's face marks, put eye on eye, mask the fitted model's head off above the neck, and keep the MPFB
  body's vertices above the neck line. The costume stays the generated model's.
- **Fitting the sliders to a 3D head by measurement** is the way to a likeness, and nearest points are not
  enough. Every slider is a fixed move of the same mesh, so the face is a base plus a weighted sum, and the
  weights can be solved by least squares against a target head. Paired by nearest surface point, a nose's tip
  met the side of the other nose and the fit flattened it; a made head has no eye sockets (its eyes are paint
  on a swelling), so eye sliders fitted to it bulged the lids. Leave the eyes and the hairline out, trust a
  pair only when the two surfaces are close and face the same way, and pair named landmarks first.
