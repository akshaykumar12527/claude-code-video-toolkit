---
description: Trim a published project to the files a republish needs - dry run first, asks before deleting
---

Clean up a project in `projects/` after its video is published. Git ignores `projects/`, so a deleted file is gone.

1. Get the project name from the arguments. If there is none, list `projects/*` with size and last change, and ask.
2. Ask the user to confirm the video is published. If it is not, stop.
3. Run `python3 tools/tidy_project.py <project>` to list the candidate finals. Work out which one was published
   (newest edit, names such as `final_edits`), and ask the user to confirm it.
4. Check for files the project still needs. Search its `.html`, `.py`, `.js` and `.json` files for paths into
   `frames`, `work`, `compare`, `review` and `stale`, and search the toolkit docs for the project name. Pass each one
   that is needed as `--keep <path>`.
5. Run it again with `--final <path>` (repeat for a second reel) and every `--keep`. Show the user the list and total.
6. Delete only after the user says yes to that list: the same command plus `--delete`.
7. Report the space freed. Remind the user that `recording/source.*` and the final have no other copy unless they made
   one, and mention any folder that is still large, such as rejected avatar takes. Do not delete those without asking.
