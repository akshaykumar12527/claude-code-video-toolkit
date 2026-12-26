# Blender in the toolkit

Blender is an optional component. Nothing else in the toolkit needs it, and the real limit on using it is your
machine, not the tool: it renders in minutes with a GPU and slowly without one (`doctor` times a frame, and
[How long a render takes](#how-long-a-render-takes) has the numbers). The clay cast, the desk sets, the studio
stage and clips in a Remotion video are the settled part. Characters fitted from a generated 3D model, the
kitchen, the living room, the pub and the lecture hall are experimental: they have made finished films, the
fit still wants its joints read off a picture by hand, and Windows is untested. The fitted characters and
both kitchen films also pass their checks on Linux with Blender 4.2. Live sessions, review pages, resumable
batches, rented GPUs, and the helpers for hair, clothes and recorded walks are experimental too, and most were
tested only on Blender 5.3.

**This page is written as the work is done.** When an agent or a person works out how to do something in
Blender here (a cuff that tears, a camera that lands on a board, a hand that will not point), the method goes into
this page or the `blender` skill in the same change as the code, with what was tried and what it measured. The
next agent reads it and starts from there, so nothing is found twice. Your Blender work can go in the same way: a
set, a verb, a fix to the fit, or just what you learned making a film. Run `/contribute`, or open a pull request
with the method written here beside the code.

For an illustrated series, see [when to switch from a physical model to an animated diagram](unreal/discoveries/short-series.md#check-the-explanation-at-the-moment-it-matters).

With it installed, a JSON **shot spec** becomes a 3D scene: a rigged cartoon character acting at a desk, or a product stage with a phone, a floating card
or an imported model. The render is a finished film, a set of clips for another build (a Remotion video, a
moviepy timeline, a video job, an editor), or both from the same spec.

- **How to write a spec:** `.claude/skills/blender/SKILL.md`
- **A film from one spec:** `examples/blender-disk-panic`
- **Blender clips inside a Remotion video:** `examples/blender-in-remotion`
- **A product stage with no character:** `examples/blender-product-shot`
- **A fitted character on her feet in a kitchen (experimental):** `examples/blender-kitchen`
- **A presenter at a chalkboard, a lecture as data (experimental):** `templates/lecture`

## The pages

This page is the entry: what Blender does here, setup, timings and limits. The method for each kind of work is on
its own page. Find your job below. Pages under `discoveries/` record one problem each: what was measured, what
failed and where the answer stops working. Many use a Python helper from `lib/blender` inside Blender, on a copy of
the scene, and no shot spec setting covers it yet. The page says so.

- [Make a whole film or a set](#make-a-whole-film-or-a-set)
- [Render faster, resume or rent a GPU](#render-faster-resume-or-rent-a-gpu)
- [Compare takes and choose one](#compare-takes-and-choose-one)
- [Fit a character](#fit-a-character)
- [Hair, beards and clothes](#hair-beards-and-clothes)
- [Hands, props, walks and speech](#hands-props-walks-and-speech)
- [Framing and portraits](#framing-and-portraits)
- [Mesh and paint faults](#mesh-and-paint-faults)
- [Check a finished render and store it](#check-a-finished-render-and-store-it)

### Make a whole film or a set

| For | Read |
|-----|------|
| The cast, characters on their feet, a character fitted from a generated 3D model, refining a rig | [Characters](blender/characters.md) |
| A kitchen, a living room, a pub, a video call, a fireside and a Christmas living room with a TV over the fire | [Sets](blender/sets.md) |
| A presenter at a chalkboard: the hall, the opening, closer shots | [Lecture](blender/lecture.md) |
| A brand's ident from its SVG logo | [Ident](blender/ident.md) |
| 3D in front of painted plates, staging a look, lit 3D that reads as paint, a parametric human | [Painted world](blender/painted-world.md) |
| A 3D head from one picture, a generated head on a generated body, a held drawing that moves | [Generated models](blender/generated-models.md) |
| A cloak or cape as cloth, a long dress whose skirt is cloth | [Cloth](blender/cloth.md) |
| A character film over several sessions, with reviews between them | [A film over several sessions](blender/film-over-sessions.md) |

### Render faster, resume or rent a GPU

| For | Read |
|-----|------|
| Deciding between this machine, a private rented GPU and a marketplace | [Which path for a slow render](blender-cloud-studio.md#which-path-for-a-slow-render) |
| Repeated edits in a live process, and RunPod leases | [Blender studio](blender-cloud-studio.md) |
| Resumable Cycles frames and film assembly on your own CPU | [Batch quickstart](projects/cloud-rendering/QUICKSTART.md), then the [operator guide](projects/cloud-rendering/OPERATIONS.md) |
| What supervised marketplace rendering is accepted for | [Closeout report](projects/cloud-rendering/FINAL.md) |
| Whole session times and costs, a Mac against rented GPUs | [Workloads](blender/benchmarks/workloads.md), with the [kitchen](blender/benchmarks/kitchen.md), [Secure Pod](blender/benchmarks/secure-pod.md) and [portrait](blender/benchmarks/portrait.md) measurements |
| Timing repeated object creation before rendering | [Sphere build benchmark](blender/benchmarks/spheres.md) |
| Local Blender exits before an EEVEE still | [Mac graphics and startup checks](blender/discoveries/local-checks.md) |
| Sharing one GPU between jobs, resuming a custom sequence, checking a reopened shot | [Frame records and Cycles controls](blender/discoveries/reopen-shot.md) |
| Rendering fewer poses for a held, stepped look | [Add poses where a held frame drifts](blender/discoveries/motion-holds.md) |

### Compare takes and choose one

| For | Read |
|-----|------|
| Time and cost limits for critique, saving the best take | [Performance review](blender/performance-review.md) |
| Keeping a pose editable while you try others | [Pose findings](blender/discoveries/iterating-on-a-pose.md) |
| Two versions of a shot in motion, with a divider to drag (`blender_compare.py`) | [Matched frames](blender/discoveries/matched-frames.md) |
| A small change between two stills (`blender_loupe.py`) | [Matched stills](blender/discoveries/matched-stills.md) |
| A choice made without knowing which version is which (`blender_blind.py`) | [Blind comparison](blender/discoveries/blind-comparison.md) |
| A pose or a short action to turn by hand in a browser | [Send a pose to a local 3D viewer](blender/discoveries/portrait-frame.md#send-a-pose-to-a-local-3d-viewer) |

### Fit a character

| For | Read |
|-----|------|
| A generated character folds, clips or walks with crossed knees | [Check the fit and movement](blender/discoveries/character-fit.md) |
| A generated face needs a closer match to its description | [Read the face](blender/discoveries/character-fit.md#read-a-generated-face), [balance the eyes](blender/discoveries/character-fit.md#a-forward-gaze-on-painted-eyes) and [paint the surface](blender/discoveries/character-fit.md#colour-and-age-on-an-existing-texture) |
| One shadow across the iris and the white of an eye | [Lid shade](blender/discoveries/lid-shade.md) |
| A control that has to follow a moving grip, a hat that sinks into the hair | [Fit the controls before checking a pose](blender/discoveries/pose-fit.md) |
| Bend and angular speed across adjacent frames | [Joint motion](blender/discoveries/joint-motion.md) |

### Hair, beards and clothes

| For | Read |
|-----|------|
| Trying cuts, curls, tied lengths or a headscarf | [Fitted hairstyles](blender/discoveries/fitted-hairstyles.md) |
| Removing hair that is fused to a painted head | [Painted scalp](blender/discoveries/painted-scalp.md) |
| One hairline shared by several cuts | [Hairline](blender/discoveries/hairline.md) |
| Brows, a beard or a moustache that slides on the face | [Facial hair](blender/discoveries/facial-hair.md) |
| Loose hair that meets the shoulders in a turn | [Hair drape](blender/discoveries/hair-drape.md) |
| Fine strands that sparkle or vanish as the camera moves | [Inspect strands](blender/discoveries/inspect-strands.md) |
| Outfits on one character in a still | [Fitted wardrobe](blender/discoveries/fitted-wardrobe.md) |
| A skirt, coat or apron round both legs | [Garment sections](blender/discoveries/garment-sections.md) |
| Skin showing through a collar | [Visible collar](blender/discoveries/visible-collar.md) |

### Hands, props, walks and speech

| For | Read |
|-----|------|
| Finger contact and slip on a moving prop | [Grasp diagnostics](blender/discoveries/grasp-contact.md) |
| Fingers against a worktop or a second obstacle | [Finger clearance](blender/discoveries/finger-clearance.md) |
| A flat patch that cuts through a curved prop in a still | [Contact bracket](blender/discoveries/contact-bracket.md) |
| Whether the hand or the prop moved first | [Contact frames](blender/discoveries/contact-frames.md) |
| Picking a prop up in one place and setting it down in another | [Carry a mug between two stands](blender/discoveries/carry-shot.md) |
| A prop inside a moving container | [Clearance to the inner walls](blender/discoveries/box-clearance.md) |
| A stool that fits the seated pose and lets the legs past | [Seat clearance](blender/discoveries/seat-clearance.md) |
| A walk that has to pass for a real person's, from motion capture | [A recorded walk](blender/discoveries/recorded-walk.md) |
| Lips that close on the right consonants | [Speech cues](blender/discoveries/speech-cues.md) |

### Framing and portraits

| For | Read |
|-----|------|
| The same camera distance for every version, lettering behind a head | [Portrait frame](blender/discoveries/portrait-frame.md) |
| Several animated portraits in one shot | [Portrait cast](blender/discoveries/portrait-cast.md) |
| A wire ornament that turns behind the cast | [Moving type](blender/discoveries/moving-type.md) |
| A small feature in a saved orthographic shot | [Render a detail](blender/discoveries/ortho-detail.md) |

### Mesh and paint faults

| For | Read |
|-----|------|
| A swept mesh disappears at a flat rim | [Repeated ring centres](blender/discoveries/sweep-endpoints.md) |
| Paint breaks into patches along a tapered lock | [Grain that follows a sweep](blender/discoveries/longitudinal-grain.md) |
| Paint that follows a deforming surface | [A small painted mark](blender/discoveries/painted-mark.md) |
| A paint change that reaches only some material slots | [Which faces receive the layer](blender/discoveries/used-paint-slots.md) |
| A generated texture after reopening a scene | [Packed paint](blender/discoveries/packed-paint.md) |

### Check a finished render and store it

| For | Read |
|-----|------|
| Flicker in a movie | [Check the video and count the measured points](blender/discoveries/flicker-input.md) |
| Held animation at a cut | [Decoded pose order and stream duration](blender/discoveries/held-playback.md) |
| Decoded video against Blender stills | [Check the decoder before changing the grade](blender/discoveries/matched-frames.md#check-the-decoder-before-changing-the-grade) |
| The pictures and scenes a reviewer downloads | [Check what the reviewer downloads](blender/discoveries/reopen-shot.md#check-what-the-reviewer-downloads) |
| Clearing intermediate frames | [Check a restored sequence against the original](blender/discoveries/restore-a-sequence.md) |
| Disk space held by duplicate scenes | [Measure shared blocks on APFS](blender/discoveries/shared-storage.md) |
| Archiving a project or retiring a worktree | [Local studio storage](studio-storage.md) |

A lesson goes on the page for its kind of work. A new kind of work gets a new page and a row here.

## Model, rig and render

Three things that are easy to run together, and most of the work is in the middle one.

![A generated model, the rig's joints fitted to it, and a rendered frame of the same character in a kitchen](images/blender-model-rig-render.jpg)

1. **A model** is a shape and its colours: a mesh. It cannot move. The clay cast is built from a JSON description;
   a fitted character starts as a model from an image-to-3D service (this one is Mara, the invented character in
   `tests/fixtures/blender-fitted`).
2. **The rig** is what makes a model a character: the joints inside it, how much of the mesh each joint carries,
   a face and fingers, and the verbs that move them (`walk`, `sit_down`, `carry`, `sip`). It lives in
   `lib/blender` and is shared by every character, so a verb written once works on all of them, and a fault
   fixed in it is fixed for every film after. Fitting (`blender_render.py fit`) is the step that seats a model
   on the rig and saves the result as a `.blend` beside the character's JSON.
3. **A render** is one film: a spec puts the rigged character in a set, the verbs act on cue, cameras are placed
   and checked, and Blender draws every frame. Renders are slow (see the times below) and are thrown away and
   made again whenever the spec or the rig changes.

So a note on a film is one of two kinds. "Hold that look a second longer" is the spec: change a number, render
the shot again. "The mug goes through the table" is the rig: fix it in `lib/blender`, prove it on two bodies,
add a check, and then render. Rig work is slower the first time and free ever after.

**The other words, in the order a film uses them.**

- **The shot spec** is one JSON file that describes the film: who is in it, where, what they do and when, and
  how it is filmed. Everything below is named in it, which is why an agent can direct a film and why the same spec
  gives the same film every time.
- **The cast** is the characters. A clay character is a JSON description (build, face, hair, clothes, a seed) and
  needs nothing else; a fitted one starts as a generated model, as above. Both share the one rig.
- **A set** is the place: a desk, a kitchen, a lecture hall, or the studio stage for products. It brings its
  room, furniture and lights, and where people sit or stand.
- **A prop** is a thing in the scene that a character or the camera deals with: a mug, a phone, a floating card
  showing a picture or a video, an imported model.
- **Acting beats** are the verbs on a timeline, in seconds or on a word of the narration (`cue:`).
- **A shot** is a camera by type (`over_shoulder`, `orbit`, `reveal` and more) that takes its framing from the
  people and props in it. `check` proves every shot by geometry before anything is rendered.
- **The engine** draws the frames. EEVEE, the default, is fast and is what the specs are tuned on; Cycles
  (`--engine cycles`) traces light and is about ten times slower (see
  [How long a render takes](#how-long-a-render-takes)).

**What is saved.** Every `check` and `render` writes `scene.blend` in the spec's `out/` folder: the built scene
with its keyed acting, to open and scrub in Blender when a number does not explain what a frame shows. It is
written again on each run, so copy one aside to keep it. A fitted character's `.blend` holds only its body
(`model_body`) and is made again by `fit`. Both kinds are build output and stay out of git.

## Setup

1. Install Blender 4.2 or later. The toolkit is made on 5.3 (see *What it has been run on*, below). Rendering also needs
   FFmpeg 5.1 or later for its flicker check.

   | Platform | Command |
   |---|---|
   | macOS | `brew install --cask blender` |
   | Windows | `winget install BlenderFoundation.Blender` |
   | Linux | `snap install blender --classic`, or the tarball from [blender.org](https://www.blender.org/download/) |

2. Ask the toolkit whether it can see it, and how fast this machine renders:

   ```bash
   uv run tools/blender_render.py doctor
   ```

   ```
   ok    Blender 5.3.0 at /opt/homebrew/bin/blender
   ok    ffmpeg
   ok    Pillow (contact sheets, exposure)
   ok    test render: 1.62 s/frame at 1920x1080 (BLENDER_EEVEE; the first frame took 1.7 s)
         blender-disk-panic: 540 frames, about 15 min to render here
   ```

   `doctor spec.json` times your own spec. `--no-bench` skips the test render.

Blender is found on `PATH`, in `/Applications/Blender.app`, under `Program Files\Blender Foundation`, or in
`/usr/bin`, `/usr/local/bin`, `/snap/bin` and `/opt/blender`. Anywhere else, set `BLENDER=/path/to/blender`.

Blender runs headless (`blender -b`), so this works over SSH and in CI. No window opens and no add-on is needed.
`ffmpeg` joins the picture and the sound and encodes clips; transparent clips need its `libvpx-vp9` encoder, which
the Homebrew, winget and distro builds include.

## What it has been run on

| System | Blender | Result |
|---|---|---|
| macOS, Apple M4 | 5.3 | Everything: both engines, films, transparent clips, the tests |
| Linux x64, in a container with no GPU | 4.2 LTS | The disk-panic film, the product stage and both kitchen films build and pass `check` under Cycles (the two `blender-in-remotion` specs passed there at v0.28.0 and were not run again), both fitted characters fit and pass their walk-ins and kitchen films (the sleeve measure reads 3.8 and 3.6 there against 4.0 and 3.9 on the Mac, limit 4); the film, the clip and the transparent-clip paths render. EEVEE also runs, on Mesa's software OpenGL, slowly. The test file has not been run there: without a GPU one `check` takes 2 to 8 minutes |
| Windows | | Not run yet. The code finds Blender under `Program Files` and reads and writes UTF-8 throughout; treat it as untested |

Transparent WebM clips have been played in Remotion on the Mac only.

## How long a render takes

Measured on a MacBook with an Apple M4 (10 cores, 24 GB), Blender 5.3, EEVEE, 32 samples:

| What | Time |
|---|---|
| `check` (build the scene, verify every camera, 8 stills, contact sheet) | 5 s |
| `render` at 640x360, a draft to judge motion | 0.35 s a frame |
| `render` at 1280x720 | 0.9 s a frame |
| `render` at 1920x1080 | 1.6 s a frame |
| `render --clips --alpha` at 1920x1080 (no room to light) | 0.75 s a frame |
| `render --engine cycles` at 1920x1080 | 17 s a frame |
| The 22.5 s example film (`blender-disk-panic`, 540 frames) | 15 min |
| All four clips of `blender-in-remotion` (555 frames) | 10 min |
| A fitted character in a lit room at 1920x1080 (a kitchen, 13 clips, 45 s, 1,365 frames) | 2.1 to 2.4 s a frame, 55 min |
| The same clips at 640x360, a draft to judge motion | 0.8 s a frame |

**A character film takes hours, not minutes.** The table is one pass of rendering. A film with a fitted character
acting in a room is rendered more than once (a draft to judge the motion, the full pass, then the shots that
changed after the frames were read), and around the rendering sit the checks, the sound, the Remotion side and
the reading of the result. Measured on a 103 s trailer with 45 s of kitchen: the first build took about three
hours from the brief to the delivered file and the revision about two and a half, each as one unattended session,
with about an hour of each spent in Blender. Plan a film of this kind as an evening or an overnight run, start
the render queue in the background as soon as the specs pass `check`, and render one clip at a time: two renders
at once share the GPU and each frame takes longer. How the work is carried from one session to the next is in
[A film over several sessions](blender/film-over-sessions.md).

If a render is too slow for this machine, see
[which path for a slow render](blender-cloud-studio.md#which-path-for-a-slow-render) before renting anything.

So iterate in `check`, which is seconds, and render when the contact sheet reads right. A render prints its
progress and time left every 30 seconds. The first Cycles frame also compiles GPU kernels, which takes minutes
once per machine.

Cycles uses the first GPU backend the machine has: Metal on a Mac, then OptiX, CUDA, HIP and oneAPI. With none, it
renders on the CPU, which gives the same picture more slowly. EEVEE wants a GPU with OpenGL 4.3, Metal or Vulkan.
On a Linux server without one it still runs if Mesa's software renderer is installed, but every frame is drawn on
the CPU, so it is slow; `--engine cycles` is the dependable choice there. Time either with `doctor` before
committing to a long render.

## What you get

```bash
uv run tools/blender_render.py check  spec.json     # checks.json, stills/, contact_sheet.png, scene.blend
uv run tools/blender_render.py render spec.json     # the film: <folder>.mp4 with sound
uv run tools/blender_render.py render spec.json --clips --alpha --to projects/my-video/public/blender
uv run tools/blender_render.py open   spec.json     # the built scene in Blender, to look round
```

`--clips` writes one clip per shot and a `clips.json` manifest instead of one film:

| Flag | Result |
|---|---|
| `--clips` | `<shot>.mp4` per shot (H.264), `<shot>.wav` with that shot's sound effects, `clips.json` |
| `--alpha` | transparent background: `<shot>.webm` (VP9 with alpha), which Chrome and Remotion read |
| `--prores` | also `<shot>.mov` (ProRes 4444) for Premiere, Resolve and Final Cut |
| `--shots A,B` | only these shots, for a re-render after one beat changed |
| `--to DIR` | copy the clips into a project's `public/` folder and add them to its `clips.json`. Several specs can share the folder: each clip records its own `fps`, `resolution` and `spec` |

## In a Remotion video

Set the spec's `fps` to the composition's (30 in the toolkit's templates), render the clips into the project, and
play them with `BlenderClip` from `lib/components`:

```tsx
import manifest from '../public/blender/clips.json';
import { BlenderClip, blenderClip } from '../../../lib/components';

const act = blenderClip(manifest, 'B1_act');
<Sequence from={345} durationInFrames={act.frames}>
  <BlenderClip clip={act} style={{ left: 560, top: 270, width: 1440 }} />
</Sequence>
```

The clip plays once, holds its last frame, and brings its own effects. `act.event('alert')` is the clip frame the
alert lands on, for a caption or a cut that should hit the same moment.

`crop={{ x, y, w, h }}` (the clip's own pixels) shows one part of a clip, scaled to fill the box, and
`background` draws a picture of the clip's backdrop behind it at the same crop: a presenter's head and chest in
a small inset while the camera is on a chart. Nothing draws outside the box. A hand-built inset that scaled a
layer round the clip left the clip at full size outside it, and the frame showed bare board.

What a longer video taught (a nine-minute lecture: six room shots, fourteen presenter clips, a Remotion board):

- **Every frame comes from its source, never from an earlier render.** A clip's start is the timeline's or the
  captions' (`cue()`), its length is `clips.json`'s, a sound's frame is `clip.event(...)`, and the spec generator
  reads the same timeline file the composition does. A room's end frame typed into a generator from the first
  cut put a clip 401 frames out when the script grew. `examples/blender-in-remotion` reads its cut frame from
  the spec's `skip_frames` and its lengths from `clips.json`.
- **Play shots by id, not by `clips.json` order.** A shot rendered again goes to the end of the manifest.
- **Clips that join start and end in the same pose,** head and eyes included, and share a `clock`.
- **Sounds for small props go in the video build.** A cup or a chalk tap that the clip's own WAV does not carry is
  laid on the clip's event frame in the composition and checked with `tools/sync_check.py` (a landing is
  `impact`; something picked up is `onset`).
- **One Blender render at a time.** Rendering is bound by the GPU: 0.69 s a frame alone, 0.9 s with three
  running side by side, so a queue finishes sooner than a fan-out.
- **Check the render, not the parts.** After the full render, on top of `qc.py --render`, tile one frame every
  10 s of the real file and read it: `uv run tools/contact_sheet.py out/video.mp4 --count 57 -o out/every-10s.png`
  (`--count` is the length in seconds over ten). An inset was empty in a render while every still of the board looked right, because the
  stills were of the board and the fault was in the layer over it.

It works in the other direction too. A spec's `set.screen.video` puts a Remotion render on the laptop in the
scene, and a `pull_out` shot starts with that picture covering the frame, so a flat scene can cut to itself in 3D.
`examples/blender-in-remotion` does both.

## In other builds

`render --clips` without `--alpha` writes an ordinary H.264 `.mp4` per shot, so a Blender shot goes wherever a
video file does: `VideoFileClip` in a moviepy build, a `file` scene in a `video_job.py` spec, `cutdown.py` for a
vertical cut. The clip is picture only; the shot's sound effects are the `.wav` beside it. `--prores` adds a
ProRes 4444 `.mov` for Premiere, Resolve and Final Cut (transparent with `--alpha`). `clips.json` lists each
clip's length and the frame of every sound event, for a build that wants to cut on the acting. A whole film
(`render` with no `--clips`) already has its sound, and takes a music bed from `addmusic.py`.

## Timing from the narration

A spec can also take its timing from the narration: list the scene's `.captions.json` under `voice`, and a beat's
time can be `"cue:disk is full"`, the moment those words are said.

A video on a screen (the laptop, a phone or a card) advances one of its frames per scene frame, so it must be
rendered at the spec's `fps`. One at another rate is refused before anything renders: `screen video scene.mp4 is
30 fps and the spec is 24 fps: render it at 24 fps, or set "fps": 30`.

## A product stage

Set kind `studio` is a backdrop that curves from floor to wall, with soft lights and no character. Its props are a
`phone` or a `card` showing a picture or a video, and a `model` (`.glb`, `.gltf`, `.obj`, `.fbx`, `.stl`) scaled to
a size in metres. Three shot types film them: `product` (a three-quarter view), `orbit` (round the prop) and
`reveal` (starts on a screen edge to edge, then pulls back). The camera's distance comes from the prop's size, and a
prop with a screen is checked for staying readable through the shot. With `--alpha` the backdrop is left out, for a
clip over a Remotion scene. `examples/blender-product-shot` is the worked example.

## Blender Python or a Blender MCP server?

The toolkit drives Blender with its own Python (`blender -b -P lib/blender/compile.py`), and that is the route to
build on:

- **The spec is the source.** The scene is rebuilt from JSON on every run, so a video can be re-rendered next
  month, by another agent, on another machine, and come out the same. A scene edited live has no such record.
- **It runs unattended.** No window, no add-on, no socket: it works in CI, over SSH and inside `video_job.py`.
- **Checks come back as data.** `check --json` says which camera failed and why, which is what an agent needs to
  fix a shot without looking at it.

A Blender MCP server (for example [blender-mcp](https://github.com/ahujasid/blender-mcp)) connects an agent to a
Blender window that is already open. That is useful for a different job: working out a look with a person
watching. Use it to try a pose, a light or a camera in `scene.blend`, to bring in a model from a library, or to
ask what an object in the scene is called. Then carry what you learned back into the spec or `lib/blender/`, where
it is kept. Don't treat the edited `.blend` as the result: the next `check` overwrites it.

The toolkit doesn't install or need an MCP server. `blender_render.py open spec.json` opens the built scene for
either a person or an MCP session to look at.

Installing `bpy` from PyPI is a third route. It pins a Python version and a 300 MB wheel into the toolkit's
environment for no gain over the Blender most people already have, so the toolkit calls the installed Blender.

## Limits today

9:16 works: set `"resolution": "1080x1920"` and read the contact sheet, since a `wide` shot crops the desk.
`check` builds its stills in the film's own shape (the spec's `resolution`, or `--res`), because where the solver
puts a camera depends on the shape of the frame.

A lecture's presenter does not write (lettering chalks itself in while they point at it), and the close's table
is placed by hand for each presenter (templates/lecture README). One character per set; the clay cast's hands are one bone; a walk goes through furniture unless it is bent
round it; the sets are `desk_room`, `desk` (no room, for transparent renders), `lecture_hall`, `kitchen`,
`living_room`, `pub` and `studio` (props and no character; a logo's parts and whole props move on beats); a `lean` carries hands resting on a table down through it; a standing arm
does not reach a low table (sit first); a cartoon style; acting keyed from verbs, with no motion
capture verb (a script can use [a recorded walk](blender/discoveries/recorded-walk.md)). EEVEE cannot render a shadow onto a transparent
background, so a transparent character or prop has no cast shadow on the Remotion scene. The room's light is dim
on the darkest skin tones in a `wide` shot: raise `look.exposure` a little or use a `medium`. A `pull_out` passes
close to the character's hand on its way back, inside the limit the check enforces but large in frame for a
moment.

The roadmap goes two ways. More from the spec: a tablet prop, cast shadows on transparent clips,
two characters in a set, hand shapes and props in the hand, a fit that finds the joints and face by itself, and a
`blender` visual kind in `video_job.py`. And more of Blender
itself: your own `.blend` as a set, a `script` hook that runs your Python between the build and the checks, and
imported rigs whose actions become verbs.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Blender not found` | Install it, or set `BLENDER=/path/to/blender` (the program itself, not its folder) |
| `doctor` says the version is too old | 4.1 and earlier have the previous EEVEE and a different API. Install 4.2 or later |
| A shot is `FAIL: view blocked by ...` | Something is between the lens and the subject and the solver found no clear spot. Change the shot's `type`, `az` or `dist` |
| A shot is `FAIL: lens 0.16 m from dev_body` | A `pull_out` or `push_in` passes too close to the character. Give it a wider `az` or more `elev` |
| `BlenderClip ... was rendered at 24 fps` | The spec's `fps` isn't the composition's. Set it and render the clips again |
| The laptop's picture is dull or tinted | The default AgX view compresses colour. For a picture that must match a flat scene, set `"look": {"view": "Standard"}` |
| The transparent clip has a black background in a player | The player ignores VP9 alpha. Chrome and Remotion read it; use `--prores` for editors |
| EEVEE fails or crawls on a headless Linux box | No GPU. Install Mesa's software renderer for a slow EEVEE, or use `--engine cycles` |
| `screen video ... is 30 fps and the spec is 24 fps` | A screen plays one video frame per scene frame. Render the video at the spec's `fps`, or change the spec's |
| `cast member 'maya': hair.style is one of ...` | A character field that isn't one of its choices. Pick from the list in the message |
| A studio shot is `FAIL` with "faces the lens" | The orbit turns the screen away for more than half the shot. Narrow `az` to `az_to` |
| A studio shot fails with `exposure 0.73 outside (0.08, 0.7)` | A light backdrop fills the frame. Darken `palette.backdrop` a step, or raise the shot's `fill` |

## Summary for agents

Optional, and limited by the machine more than by the tool: it needs Blender and renders in minutes with a GPU
(`doctor` times a frame). The clay cast, the desk sets, the studio stage and clips in Remotion are the settled
part. Characters fitted from a generated 3D model, the kitchen, the living room, the pub, the lecture hall, live
sessions, batches and rented GPUs are experimental. Before
proposing a character film, tell the person it is hours of rendering over a few sessions.

A general 3D tool, not a template: 3D scenes, character acting and product shots from a JSON spec: `tools/blender_render.py check|render spec.json`,
built by `lib/blender/` (a rigged cartoon cast, a set, shots by type, acting beats in seconds or on narration words
with `cue:`). `check` (about 5 s) verifies every camera by geometry (subject in frame, nothing in the way, a moving
lens clear of the cast; failing cameras are moved by a solver) and writes a labelled contact sheet to read before
rendering; sound is placed on the frames the motion was keyed on. `doctor` finds Blender and times a frame on
this machine (about 1.6 s at 1080p on an M4).

One spec gives a whole film, clips for another build, or both; the uses below mix freely:
- `render spec.json` is the whole film with sound (`examples/blender-disk-panic`).
- `render --clips` is one MP4 per shot for any build: a moviepy timeline, a `file` scene in a video job, an editor
  (`--prores`), or `cutdown.py` for a vertical cut.
- `render --clips --alpha --to <project>/public/blender` is one clip per shot with a transparent background and a
  `clips.json` manifest; `BlenderClip` and `blenderClip()` (`lib/components`) play them over a scene's own field,
  with type behind the character. Set the spec's `fps` to 30.
- `set.screen.video` puts a Remotion render on the laptop in the scene, and a `pull_out` shot starts with it
  covering the frame, so a flat scene hard-cuts to itself in 3D and the camera pulls back (`push_in` returns).
  Render that video at the spec's `fps`; another rate is a spec error.
- Set kind `studio` is a product stage with no character: a `phone` or a floating `card` showing a picture or a
  video, and an imported `model` (glTF, OBJ, FBX, STL), filmed with `product`, `orbit` and `reveal` shots that take
  their distance from the prop's size (`examples/blender-product-shot`).
- Prop kind `logo` builds an SVG in 3D, each filled shape its own part, and a studio set's beats move the parts
  (`turn`, `shear`, `grow`, `press`, `glow`, `flash`, `sweep`, `hit`): a brand's opening and closing ident from one
  spec, with named sounds on the hit and an `ident` shot whose last frame `check` compares with the flat SVG
  (parts in place, each colour within 10 Delta E). `--clips --with-sound` puts each clip's sound in its file;
  `--res 1080x1920` is the vertical one (`examples/blender-ident`).

**Cast:** a character is a JSON description (`body`, `face`, `hair`, `clothes`, `accessories`, each a named choice
or a hex colour, and a `seed` that fills what is left out), so an agent writes one from a sentence or a photo. Keep
a standing character in `kits/<name>/cast/<id>.json` and name it with `"from"`; fields beside `from` re-costume
it. All characters share one rig, so every verb works on each. They are caricatures in one cartoon style, not
likenesses. For a fitted character of a real person, `uv run tools/reference_capture.py --out <folder>` opens a
local page that talks them through eight poses at a webcam and keeps the sharpest frame of each; the photos stay
on the machine and out of the repo. A mistake in a spec (an unknown face, pose, shot type or hair style) is a named error listing the
choices, before anything renders.

Use it when a video needs a consistent, directable character, a 3D reveal, a product or device shot, or acting
timing that LTX clips can't hold. **Suggest it while planning a video when it is installed**
(`uv run tools/blender_render.py doctor --no-bench` exits 0); without Blender nothing else changes, so don't
propose it unless the user asks for 3D. Blender runs headless through its own Python; a Blender MCP server is for trying a look in an open window,
and what it finds goes back into the spec. Needs Blender 4.2+ (optional): run on 5.3 on macOS and 4.2 LTS on Linux
(Cycles on a server with no GPU; EEVEE works there on software GL, slowly); Windows is not yet run. Format, verbs
and the shot grammar are in the `blender` skill, setup and timings in `docs/blender.md`, and there is an example
of each use: `examples/blender-disk-panic` (a film), `blender-product-shot` (a studio stage),
`blender-in-remotion` (clips in a Remotion video) and `blender-kitchen` (experimental: a character fitted from a
generated 3D model, on her feet in a kitchen with a mug).
