# What accumulates between editor runs

A local audit found 34 managed project directories and 40 run folders. Numbered renders dominated the stage footprint. Intermediate files also occupied several GiB. Stopping the editor removed its live marker and released its lock while leaving prior renders on disk.

A broad image comparison initially matched 5,008 files. Restricting the check to numbered queue frames found 4,998 matching production copies, about 6.7 GiB of logical data. Standalone captures fall outside that policy. None of the matched frames had aged seven days. No production files were removed. Do not equate matches with immediately reclaimable space. Some material outside the stage directories also shared inodes with a private project, and scripts can refer to an absolute render path.

One private macOS archive held 10,283 files. A clean project-only restore recovered 8,569 files. The 30 production checksum lists passed, and the recovered snapshot store restored both the original and revised takes offline. A same-disk clone is useful when retiring a worktree. Keep independent media for disk failure.

See [local studio storage](../../studio-storage.md) for the controls. Avoid treating every directory named Saved as a cache. Move unique selected frames into the production project before retiring its scratch stage.
