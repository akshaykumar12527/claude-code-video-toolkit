# Compare two takes without the labels

A neck test tells you whether a braid passes through the collar. An
observer can tell you which of two edges looks pasted on. Keep those
answers separate. A preference between two pictures can still leave
you with two poor pictures.

## Make the sheets

The [local comparison tool](../../../tools/blender_blind.py) takes a
JSON list of pairs. For example, put this in `scratch/pairs.json`.

```json
[
  {
    "id": "First subject, hairline",
    "first":  ["one/front.png", "one/side.png"],
    "second": ["two/front.png", "two/side.png"],
    "crop": [80, 40, 560, 520]
  }
]
```

Files are relative to the list. Use a short unique ID. Keep the two
treatments in the same order throughout the list. Match the pose,
[framing](portrait-frame.md), lens, lighting, colour and seed. Supply
one to three corresponding views of the same size, as opaque sRGB PNGs.
The optional crop gives left, top, right and bottom pixel coordinates.
The right and bottom edges are excluded. The same rectangle applies to
every input in the pair. The sheet keeps the original sampling. Check
the inputs for labels, badges and other clues in the picture itself.

```bash
uv run tools/blender_blind.py make scratch/pairs.json scratch/round
```

The command creates a new directory. It shuffles the pairs, draws sides
independently for each and keeps every view of one treatment in the same
column. The fresh PNGs omit the source filenames and metadata. The
pictures themselves remain as sensitive as the inputs.

## Record the observation first

Show the reviewer **only** the `review` subdirectory. Keep the source,
`key.json` and your own assessment out of sight. Choose a reviewer who
has yet to see the work. Ask about one feature at a time. For example,
which hairline looks worse where the curls meet the temple? Ask for the
view and one visible reason. A tie is a valid result.

Fill a copy of `review/votes.json`. Keep the picture and ticket fields.
Set `worse` to `A`, `B` or `tie`, `confidence` to `low`, `medium` or
`high`, and `cue` to the observation. Save all answers before decoding
them. The ticket catches an answer copied from a previous round. The
image hash catches a sheet changed after the draw. Treat the key and
the local directory as trusted.

```bash
uv run tools/blender_blind.py score scratch/round --votes scratch/answers.json
```

Without `--votes` the command reads the template in place. If the worse
side was A, the preference goes to the treatment in B. Keep ties in the
total. Look at the reasons for the result on each subject. Repeated
angles or frames can help show the fault but count as one judgement.

A broad crop in a hair comparison made it easy to see the crown.
Closer crops showed whether small brows actually met the skin. With an
identical beard in two takes, a vote on the brows says nothing about
the beard. Check the [moving result](matched-frames.md) and ask the
owner before treating a look as accepted.

Run `uv run python -m unittest discover -s tests/python -p test_blender_blind.py -v`.
