---
description: Long try-on haul video - new from footage in Downloads, or resume
---

Edit a long try-on haul video from a talk and one try-on clip per outfit.

1. Read `templates/haul-long-video/README.md` in full. It is the recipe and holds every rule the user gave.
2. Resume or new:
   - List `~/Movies/*/work/haul.json`. If one is unfinished (no `final/*_FINAL.mp4`), offer to resume it
     and read its `work/` files to see which step it reached.
   - For a new one, find the new clips in `~/Downloads` (check `mdls -raw -name kMDItemDateAdded`: AirDrop keeps the
     shooting date as mtime), make a contact sheet per clip, **move** them (and any screenshots) into `~/Movies/Haul_<Name>/source/`, map the talk and the
     try-ons to outfits, create
     `~/Movies/Haul_<Name>/work/haul.json` and start `prep.py` then `transcribe.py` in the background.
3. Ask the user for the marketplace price screenshots and the purchase prices if they are not in Downloads.
4. Follow the README steps in order. Show the hook first and get approval before the outfits. Run one heavy job at
   a time. Never export until the user says the edit is final.
5. Write what was decided (prices, outfit names, feedback) back into `haul.json` and the project memory.
