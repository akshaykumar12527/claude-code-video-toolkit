---
description: Compare YouTube thumbnails with the title at phone size, starting from local footage
---

# Thumbnail

Read [the evidence and test plan](../../docs/thumbnails.md). Start locally. Reviewing
frames needs no API key. Keep briefs, media and channel results in ignored project
storage. Running this command does not authorise publishing or changing a live video.

## Find the promise

Use the named project or video. If ambiguous, list candidates and ask which one.
Read the actual title and opening from the cut, publish metadata, script or scene config.
Write down who would choose this video, where they would see it and what they should
expect in the first few seconds. Check that the cut delivers. Preserve any existing
thumbnail as a control. For a Short, identify a strong frame **in the cut** and record
its timestamp for cover selection. Check the first second separately for feed viewers.

## Make alternatives

Inspect the render with `uv run tools/contact_sheet.py PATH_TO_VIDEO` and check source
stills for clean frames. Look at earlier episodes. Propose two or three distinct pictures
paired with titles, each with a reason someone might watch. Examples include the result
up close, the moment before something goes wrong, or a comparison with the original.
Include a text-free option where possible. If a viewer needs a label, use a short
phrase that adds information. Respect a supplied phrase and check it in context.

Work under the project's `thumbnail/` directory. From that directory, for example:

```bash
ffmpeg -n -ss 00:00:08.500 -i ../out/video.mp4 -frames:v 1 \
  -vf 'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720' result.png
```

Adjust the crop to the subject. Check fingers, expressions, screen detail and anything
the viewer needs to discover. Keep the answer to a puzzle out of the label. Record
source paths, timestamps, crop and text settings. Use brand fonts and colours where
they help. Use a genuine logo only if appropriate. Run proposed copy through
`uv run tools/copy_lint.py --text "PHRASE"` from the repository root.

## Compare and decide

Build the [local comparison sheet](../../docs/thumbnails.md#local-comparison-sheet).
Inspect it at actual pixels. Check each title after truncation, badge overlap, spelling,
contrast, and whether adjacent episodes look interchangeable. Ask a target viewer what
they expect to see. Recommend one pair and explain the tradeoff. For an experiment on
the image, keep the title fixed. Changing both tests the pair.

Keep candidates separate until selected. For a selected landscape thumbnail, check
1280x720 and at most 2 MB as toolkit export targets. Use JPEG if needed. Preserve
existing files and confirm replacement before overwriting. Copy the selection to
`out/thumbnail.png` or `out/thumbnail.jpg`. If the project uses `project.json`, merge
only the selected path into `publish.thumbnail`, preserve other fields and append a
session entry with source, choices, date and cost. Keep a generated caption if used.
Report the file, size, paired title, review sheet, recommendation and actual cost.
Leave publishing and live tests for explicit approval.

## Optional generated artwork

Use this route if the video lacks a usable picture or the user requests illustration.
Explain what it would add, check the price and get approval for the total, retries
and any external asset transfer first. If the key is missing, keep the local route.
Read the Ideogram skill, prompting guide and thumbnail example. Save a structured
JSON caption in the project. Give the subject room, limit the palette and specify
exact text as a text element with a bounding box. Keep the lower right clear.

```bash
uv run tools/ideogram4.py --json projects/NAME/thumbnail/caption.json \
  --resolution 1280x720 --speed QUALITY \
  --output projects/NAME/thumbnail/illustration.png --json-out
```

Check success, invented details, spelling and stray text. For models requiring
multiples of 32 use 2560x1440 and downscale. Review alongside local candidates.
