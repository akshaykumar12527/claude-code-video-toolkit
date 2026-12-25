# Releasing, with a Short for every release

How a version of this toolkit is cut, and how the 30 to 45 second video that goes out with it is made. The
second half works for any project with a git history: `tools/release_short.py` reads commits, not this repo.

## The release

1. **Read what shipped.** `git log vPREV..main --no-merges --format=%s`. Each first line becomes a bullet on the
   release page, so a line that reads oddly there is fixed in the Highlights, not by rewriting history.
   Compare the list with `Unreleased` in the changelog too: before v0.33.0 it held three entries for 393 commits.
2. **Check the agent skill.** Read `skills/video-toolkit/SKILL.md` against that list: anything an agent outside
   Claude Code now needs (a new tool, a changed default) is added before the release, not after.
3. **The release pull request** touches these four files, and a doc or skill line only when the release itself needs one:
   - `_internal/CHANGELOG.md`: `## Unreleased` becomes `## YYYY-MM-DD (vX.Y.Z)`, with a new empty `Unreleased`
     above it
   - `_internal/toolkit-registry.json`: `version`
   - `pyproject.toml`: `version`
   - `uv.lock`: the toolkit's own package entry (`uv lock` after the edit)

   Its title is `Release vX.Y.Z: <one line of what is in it>`.
4. **The Short** (below) is made while that pull request is open, so its link is ready for the notes.
5. **Merge, then tag the merge commit:** `git tag -a vX.Y.Z -m "vX.Y.Z: a summary in one line" <merge commit>` and
   `git push origin vX.Y.Z`. `.github/workflows/release.yml` publishes the release at once, with a body that is
   the list of commit first lines.
6. **Highlights, with the Short's link in them, every release.** `release_short.py` drafts them as
   `highlights.md` beside the script (`--short-url` fills the link in once the Short is uploaded). Edit the
   draft, then `gh release edit vX.Y.Z --notes-file notes.md`, where the notes are the Highlights, the
   Contributors section and then the generated list under "All commits". Highlights lead with anything a user has
   to do (a breaking change, a security fix), link the Short, and name who made each thing. Run them through
   `tools/copy_lint.py` first.
7. **Link the Short** from the README, set its Related video in YouTube Studio (the API cannot), and write the
   date of its stats check where the project keeps its status.

## The release Short

One vertical video: what is new, shown working, and the people who made it. It costs an hour when the pictures
exist, and finding them is the work. The form is `templates/howto` with one chapter, so the project's only
video is `Short-1`.

### 1. Draft

```bash
uv run tools/release_short.py --from vPREV --version X.Y --team your-github-name --out projects/release-X-Y
```

It prints the headline candidates in order, the contributors with what each made, and the commands the commit
subjects name. In the folder: `release.json`, a narration draft with its word count (`SCRIPT.md`), a thank-you
for the description and a Contributors section for the notes (`credits.md`), and each contributor's avatar.
With `gh` signed in it reads pull requests for GitHub names; without, it reads git alone.

**A person picks the headline.** The order is a first sort (a feature before a fix, a contributor's work before
the team's). `--headline 312` drafts again with pull request 312 first.

People who reported a bug or proposed the idea are not in the commits. Add them to the credits by hand from the
changelog.

### 2. Capture

Every item needs a picture of the thing working. In order of preference:

- **The feature's own output:** the clip, image or file a real run made. Run it on something finished and
  recognisable (a published video, a real thumbnail), not on a test pattern.
- **A terminal session** replaying the run: the command and what it printed, copied from the capture file
  (`templates/howto` README, "A session scene is a copy of a real run"). Run the command with short file names
  so it reads on a phone, and leave a home path out of what is shown.
- **Before and after** as one clip: a few seconds of each, with the change on the narration's word
  (`sync: { at: cue('one word'), clip: 3 }`). Give a still a slow push in, or the render check reports a hold.

Save each command line and its output to `capture/NN-name.txt` and list in `facts.json` which file every
picture and number came from. An item with no picture is left to the notes: a Short that describes is the
thing this format exists to avoid.

### 3. Build

```bash
# copy templates/howto to projects/release-X-Y (cp -r, or Copy-Item -Recurse on Windows), then npm install
```

- **`src/episode.ts`:** one chapter whose `ask` is the cover ("what's new in X.Y?"), three or four scenes, and
  `shortCover: 18` so the first scene starts inside the first second. `series: 'Release'` and
  `number: 'X.Y'` put "Release X.Y" over the closing ident.
- **Scenes that suit it:** `watch` for an output, `session` for the run (`size: 46` sets a few lines large),
  and `credits` for the people: a round picture, the name, a handle and one line each, landing on the
  narration's names. Four people at most; the rest are named in the description.
- **Narration:** 75 to 95 words. Rewrite the draft for the ear, one thought a line, lint it, voice three takes
  and pick (`templates/howto` README). Say first names; a voice model guesses at a surname, and the full name is
  on screen.
- **Length:** a cover, four scenes and an ident come to about 45 seconds at 90 words. Cut an item before
  speeding the voice.

### 4. Check

- `scripts/stills.py`, or a still late in each scene, before the render: every cue is looked up when its scene
  draws.
- `qc.py --render out/short.mp4 --fix` after it: holds, the opening, loudness to -14 LUFS.
- Frames every two or three seconds of the finished file, read against the narration: does each picture show
  what is being said, is every name spelled as its owner spells it, is anything private on screen.
- An independent read: give another agent the contact sheet, the script and the diff of each feature, and ask
  whether the video claims anything the code does not do.

### 5. Publish

Upload it private (`youtube_upload.py`, or `/publish`), watch it there, then schedule it for the tag
(`youtube_upload.py --video-id ID --publish-at TIME`). The description is the thank-you from `credits.md` with
each pull request named, and the link to the release notes. A week and two days later (analytics lag two days),
`youtube_stats.py --video ID --since DATE --github` says whether the feed tested it and whether links carried
it; judge the format over three releases, since one Short proves nothing.

### When to skip it

A release of fixes with nothing to show gets notes and no Short. The test is step 2: if no item has a picture,
there is no video.

### What the first one taught

- **Open on the result, with its own sound.** The first cut opened on a title card and a narrator; a reviewer
  shown it cold found no reason to stay in the first second. The second opens on the clip the feature made,
  heard (its sound is the scene's first narration file), and the narrator names the project in the next line.
- **Keep words out of the app's own furniture.** A Shorts player draws its title and channel over the bottom
  fifth and its buttons down the right edge. Footnotes at the foot of the frame were under them, so what they
  said (which pull requests, where a clip came from) moved to the description.
- **A clip with burned subtitles and a Short with burned subtitles make two blocks.** Leave the Short's own cues
  out while the clip speaks (delete them from the subtitle file and say so in `facts.json`).
- **Name people as their profile does.** A name from a commit's author field may not be on the profile, where
  only the handle is public; show the handle always, and ask before a real name or a photo goes on screen.
- **Say what a reporter reported, not what the fix covered.** One endpoint reported and twelve closed is one
  endpoint in the credit.
- **A terminal held for more than about eight seconds reads as a stop**, to a viewer and to `qc.py --render`.
  Give a command one line of narration, and put the other lines over a picture that moves.

## Burning the Short's subtitles with the toolkit's own cut-down tool

`templates/howto` burns word-lit captions into a Short. A release Short can leave them out
(`shortCaptions: false` in the episode) and take its subtitles and a corner mark from `tools/cutdown.py`
instead, which is how the first one, for 0.32, showed its own headline feature:

```bash
npx remotion render src/index.ts Short-1 out/short-master.mp4
uv run tools/publish_kit.py --project projects/release-X-Y --video projects/release-X-Y/out/short-master.mp4 --no-chapters
uv run tools/cutdown.py -i short-master.mp4 --subtitles video.srt --logo mark.png --logo-window 12-42
```

The mark's window is in the finished video's seconds: start it on the word that names it and end it before the
closing ident, which shows the mark itself. A 9:16 source passes through at its own size (the tool says it is
already portrait).
