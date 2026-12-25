# Haul long video

A 16:9 YouTube try-on haul: the presenter sits facing the camera with a lapel mic and talks through each outfit, and a vertical
try-on clip per outfit is cut in as B-roll. Editing is split between ffmpeg (the cutting, the B-roll, all baked)
and the Edits app (assembly, titles, hook music, review, export). Start it with `/haul`.

## Folder per video

`~/Movies/Haul_<Name>/` (Edits imports only from `~/Movies`):

| Folder | Holds |
|---|---|
| `source/` | the original clips and screenshots, MOVED here from Downloads before anything else |
| `work/` | `haul.json`, cleaned audio, transcripts, phrase report, logs. Durable: never use the scratchpad |
| `tryons/` | `<key>_<i>.mp4`, 1080x1920 SDR 30 fps |
| `aroll/` | clean section cuts `<section>_clean_vN.mp4` + `.map.json` |
| `broll/` | finished sections `<section>_vN.mp4` and their `spec_*.json` |
| `price/` | cropped original screenshots and `pricevary.png` |
| `hook/` | hook pieces |
| `final/` | Edits export and the H.264 final |

## haul.json

```json
{
  "name": "...", "root": "~/Movies/Haul_<Name>", "main": "~/Movies/Haul_<Name>/source/IMG_xxxx.MOV",
  "prompt": "<marketplace> <product> haul review. <words the presenter uses>",
  "outfits": [{"key": "o1", "label": "Purple Anarkali", "tryons": ["<root>/source/IMG_a.MOV"],
               "price": 870, "size": "L", "screenshot": "<root>/source/IMG_p.PNG", "screenshot_crop": "1170:1400:0:300"}],
  "sections": {"intro": {"keep": [45.3, 66.2]}, "o1": {"keep": [160.4, 454], "cut": [[186.2, 214.4]]}, "outro": {...}}
}
```

`keep` is the section's span in the talk (source seconds); `cut` removes long interruptions inside it (phone,
food, a break). Fine trimming is done by phrase, below.

## Pipeline

Scripts are in `scripts/`. Run them from that folder with the toolkit's env:
`uv run --project <toolkit> python <script> <root>/work/haul.json ...` (`--extra whisper` for Whisper ones).
Run heavy jobs one at a time, under `nice`: parallel jobs hung the Mac.

0. **Move the inputs** from `~/Downloads` into `source/` (move, not copy: the disk is tight) before any job
   reads them. Moving files a running job has open breaks it.
1. **Look at the footage.** A contact sheet per clip: which is the talk (long, mono lapel audio, 16:9) and which
   are try-ons (vertical, rotation -90). Map try-ons to outfits.
2. **`prep.py`**: audio extract and clean (highpass, afftdn, EQ, de-ess, compressor, dynaudnorm, limiter), a 16 kHz
   copy, try-ons to SDR 1080x1920. HLG try-ons go through `avconvert` first (plain ffmpeg washes colours out).
3. **`transcribe.py`**: Whisper large-v3-turbo, Hindi, about 0.4x real time on CPU. Read `work/transcript.txt` and
   write the section map into `haul.json`: intro (the "welcome back to my channel" greeting), each outfit
   in the order the presenter shows them, outro. Note the interruptions as `cut`. Read prices and sizes from what the presenter says
   and confirm them against the screenshots and with the user (a spoken price can be wrong).
4. **`phrases.py <sections>`**: phrases = speech runs split by >= 0.5 s of quiet, each transcribed. Read
   `work/ph_report.json` and choose drops **by hand**:
   - drop repeats (the earlier or worse take), restarts, fillers, garbled noise, and any sentence with someone else
     talking or a loud noise in it (the whole sentence, so what is left reads naturally);
   - **never** drop suit detailing: neck, yoke, embroidery, border, sleeves, lace, lining, fabric, pant, dupatta,
     fit, size advice, price, verdict. When unsure, keep. Never trim to hit a length.
5. **`ivs.py <section> '[drops]'`** then **`build_aroll.py '<intervals>' aroll/<section>_clean_v1.mp4`**: cuts only
   between whole phrases with 0.32 s of pause kept each side, a 0.167 s dissolve and audio crossfade at every cut,
   -16 LUFS.
6. **`verify.py <section> <cut> --tx`**: flags removed stretches that held speech-level audio, re-transcribes the
   cut. Read it start to end; every sentence must follow on. Rebuild with a new version number if not.
7. **Price screenshots**: `pricecard.py <key>` crops out the status bar and the delivery address and adds nothing
   else. Labels drawn on the screenshot were rejected; the separate "*Price may vary" line is fine.
8. **`broll.py spec.json`** per outfit, using a frame sheet of the try-on to match moments to what the presenter says:
   - reveal 3-up (4 s) right after the presenter introduces the outfit, about 3 to 20 s in;
   - price card when the presenter says the price (7 s);
   - 3 side-by-side panels of 10 to 11 s (dupatta talk shows the dupatta swirl, back talk the back view, front or
     neck talk a front pose). Skip the first 2 s and last 3 s of a try-on and blurry close-ups. Never overlay a
     panel on the presenter's shot: the presenter holds the fabric up to camera.
   **Use overlays, never baked try-ons**: they are easy to replace and edit. `broll.py` is only for
   the spec format now. Run `overlays.py <root> <keys>` to cut each try-on with 5 s spare on both sides, then in Edits:
   the clean `aroll/` cut on the main track, split at each panel, with those pieces at x 0.3698 (the presenter's shot moves left);
   panels `addOverlay` x 0.8417 scale 1; the reveal is three overlays at x 0.1667, 0.5, 0.8333, scale 1.0536, 4 s;
   price card and "*Price may vary" are photo overlays, 7 s. Add each clip 5 s early, then trim 5 s off both ends.
   Keep three shared overlay tracks, and put the outfit titles on tracks above them or the reveal hides them.
   Finish a whole outfit before the user watches it: a half-built one looks like the reveal was removed.
9. **Hook (about 25 to 30 s), sent to the user first for approval.**
   - 0 to 4 s: `grid_open.py`, every try-on appearing in a grid. Blurred-background flashes were rejected.
   - **Clean try-on moments only**, in the hook and in every outfit B-roll: the presenter poses, twirls,
     spreads the skirt or shows the front. Never a window with dupatta-adjusting, walking in or out, a back turn
     mid-move, a close-up, looking down, or anyone else in frame. Pick from a 1 fps sheet of the try-on
     (`ffmpeg -vf "fps=1,scale=96:-2,tile=20x10"`), then check the chosen window at 2 fps before using it.
   - Then 3 or 4 lines from the talk with `hookline.py` (each -16 LUFS): a strong claim ("aankhein band karke le
     sakte hain"), a problem or surprise ("size galat aaya"), the question ("worth buying hai ya nahi"), and the presenter
     lifting the pile. A try-on inset may sit on a line, short (3.5 s), not the same move repeated.
   - Music under the hook only, royalty-free from Edits (licensed songs can be claimed on YouTube): "Beautiful",
     Giulio Cercato, volume 0.35, ducked to 0.04 under the presenter's voice, fade out 1 s.
   - Text: title "N <Product> Sets" (preset Big News, 64 px white, y 0.74); one yellow subline per line (preset Short
     Pop, #FFE14D, 44 to 52 px, y 0.87): "₹632 se shuru 😍", "Worth buying ya nahi? 🤔".
10. **Assemble in Edits.** `newProject`, `setAspectRatio 16:9`. Order: hook, the presenter's intro (never jump from the hook to
    outfit 1), outfits, outro. `addMedia` inserts at the playhead: `seek` first, `pause` after, fix order with
    `reorderClip`. Swap a new version in with `replaceElementMedia` (`refuseIfRemoving: true`) and extend with
    `applyEdits` if it grew. Outfit title on each section: "#1 Maroon Velvet Anarkali" (50 px, y 0.76) and a subline
    "₹801 | L size order kiya" (36 px, y 0.87). `saveProject` after every change.
11. **Review.** No export per revision: the user reviews in Edits (Mac or phone). If the presenter reviews separately, one review
    export to AirDrop and notes on a storyboard artifact (db collection `notes`).
12. **Final, only when approved.** `setExportSettings` HD 16:9 High SDR 60 fps, `export` to a new filename (Edits
    never overwrites), then `finalize.sh <export> final/<Name>_FINAL.mp4` (-14 LUFS, H.264 High 4.2, BT.709 tv
    range, AAC 192k, faststart).

## Target shape

About 15 min for 7 outfits is the aim, but completeness wins: one haul ended at 25 min once only repeats were
removed. Roughly 2 to 3.5 min per outfit. Competitors' replay peaks land on try-on reveals beside the talking head
and on price or size text, so every outfit gets a reveal, a price card and a title with price and size.

## Edits quirks

- `frameSheet` ignores times: use `captureFrame(times: "a,b")`.
- Deleting a main clip deletes the text anchored to it.
- Photo overlays default to 3 s.
- Playback can drop audio on long timelines; the export is fine.
- An overlay whose in-point falls between keyframes exports with broken, blocky pictures until the next keyframe,
  while the preview looks clean. `overlays.py` therefore writes a keyframe every 3 frames (`-g 3 -bf 0`). After every
  export, check frames from the first seconds of each try-on in the exported file before running `finalize.sh`.
- After an Edits restart, run `/mcp` to reconnect the server.

## Assembling a full video in one go

- Order per set: append the set's **main clip first**, then its overlays and texts. Appending a main clip later pushes
  every overlay and text that sits past the old end (they have to be moved back with `applyEdits` `move`).
- `scripts/place.py <project> <key> <start>` prints every overlay, split, title and callout time from
  `work/plan.json` and `work/texts.json`. Pass the real end of the last main clip (`added[].end`), not the file length.
- `addMediaPanelItemsToTimeline` with `trackId`, `startTime`, `sourceIn`, `sourceOut` places a trimmed overlay in one
  call. `setTransforms` moves overlays, main pieces and texts together; it needs `x` and `y` in every item.
- Titles: Big News 50 pt white, y 0.76. Subline: Short Pop in `InstagramSansCondensed-Bold` 58 pt
  #FFE14D, y 0.88. Callouts: Highlighter, same font, 50 pt, y 0.12, x = 0.06 + boxWidth / 2 (read `boxWidth` from
  `elements` after setting the font and size), 4 s.
- Adding main clips stretches the hook music. Trim it back at the end: `applyEdits` trim, side right, a **positive**
  `deltaSeconds` shortens it. Then set the fade again.
- `replaceElementMedia` resets the clip to source 0: `slipClip` it to the clean part afterwards.
- Before the review, transcribe 6 s either side of every cut and look for restarted sentences ("agar main iske bottom
  ki baat karun" twice). Delete the first try on the main track (ripple moves everything after it) and add a 0.17 s
  dissolve. Strip every overlay at 2 fps and swap any where the presenter looks down or is still stepping back.
