# Recover an edit without the render directories

Use the [HD range planner](hd-ranges.md) before rendering. Keep the local controller render results keyed by setup name. Once the shots have passed review, run this Python from the repository root with those results in `renders`. Use a new private destination with an existing parent directory.

```python
from pathlib import Path
from lib.unreal_studio.edit import pack, verify

cuts = [(0, "wide"), (92, "detail"), (100, "wide"), (150, "next")]
starts = {"wide": 0, "detail": 0, "next": 150}
folder = Path("scratch/story")
key = pack(folder, "hd", cuts, starts, 300, renders)
paths = verify(folder, key)
assert len(paths) == 300
```

Story frames start at zero and the stop is exclusive. The detail camera can use a render starting at PNG 0086. Story frame 92 comes from PNG 0092. Story frame 150 comes from PNG 0000 of the next setup. Omit titles when counting story frames. The original full-take check remains available for single-sequence edits.

Keep the digest returned by pack with the approved take journal. Move the folder and call verify with the new location and that same digest before encoding. Use only its ordered paths at 30 fps. Avoid globbing adjacent files. The manifest contains setup labels, story starts, cuts, local frame numbers and SHA-256 digests. It omits queue paths. Keep sound, titles, colour decisions and project sources separately. This covers draft and HD PNGs only.

Run `uv run python -m unittest discover -s tests/python -p test_unreal_edit.py` without an editor. The fixture removes the original queue, moves the package and checks pixels through a returning camera. Other cases swap two images, substitute a draft image, remove a frame, alter timing or interrupt packing with a missing source. A failed copy leaves no published package.

The digest protects a selection after packing. Check the original shots against the approved reference first. A valid PNG from a different camera can pass the initial size and timing checks. Do not modify the files between verification and encoding.

## Local HD recovery

A 25-entry edit used 14 setups and 900 selected PNGs. After moving the package to a new directory, all 900 images matched the earlier selection by digest. A clean assembly with the same title code, audio mix, fonts and encoder reproduced the entire 1,008-frame movie byte for byte. All 30 fps presentation timestamps matched and all three guide voice cues measured zero sample lag. This trial reused the same computer. A different encoder or font version can change the output.
