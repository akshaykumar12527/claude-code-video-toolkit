# Restoring a Blender frame sequence

If a shot has an MP4 and a packed scene, its numbered frames can still
be the only lossless copy of an earlier take. Test recovery while the
originals are present. Follow [local studio storage](../../studio-storage.md)
for the storage audit and owner review. Its queue cleanup command has a
separate scope. It does not retire Blender frames.

## Identify one take

- Match the shot directory, source scene, movie and settings by their
  recorded paths and hashes. Check for a contiguous sequence from the
  recorded first frame, which can start above one. Keep the range and
  expected names with the archive.
- Count decoded video frames with `ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 shot.mp4`.
  A sequence with a missing first frame and an extra last frame can
  have the expected count. Check the names and hashes too. A cut,
  retime or hold can change the count.
- Check external references in the reopened scene. Inspect linked
  images and sequences, compositor inputs and strips in the video editor.
  Check the review pages and scripts too. A directory can be the output
  of one job and an input to another. Protect active jobs and their inputs.
- Record each file's project path, byte length, hash, identity and
  modification time. Inspect links and keep markers separately. Agree
  on the exact files and a private destination with the owner before
  transfer. Keep the recovery records private.

## Compare a restored copy

Make an archive that keeps each frame under its own project path.
Keep the expected archive digest outside the archive. Check the names,
sizes and hashes against the trusted inventory, including the complete
list of entries. Reject repeated names, links and paths that could leave
the recovery folder. Use a new directory for the restore.

The following read-only check is for two trusted directories on an idle
machine. The example uses a take with files named `f_0001.png` through
`f_0120.png`. Supply the first and last numbers from the original record.
Compare the original and restored files directly. Leave manifests and
other files outside the two frame directories. An extra file, including
`.DS_Store`, stops the check. Supply direct paths without symbolic links.
On a Mac this can mean using `/private/tmp` in place of `/tmp`.

```sh
python3 - original/shot restored/shot 1 120 <<'PY'
import os
import stat
import sys
from pathlib import Path

left, right = (Path(arg).absolute() for arg in sys.argv[1:3])
first, last = map(int, sys.argv[3:])
if not 0 <= first <= last <= 9999:
    raise SystemExit("Supply an inclusive four-digit range.")
names = {f"f_{n:04d}.png" for n in range(first, last + 1)}
for folder in (left, right):
    if folder.resolve(strict=True) != folder or not folder.is_dir():
        raise SystemExit(f"Use a direct path to a directory at {folder}")
    found = {p.name for p in folder.iterdir()}
    if found != names:
        raise SystemExit(f"Unexpected or missing names in {folder}: {sorted(found ^ names)[:5]}")
for name in sorted(names):
    a, b = left / name, right / name
    for p in (a, b):
        info = p.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size == 0:
            raise SystemExit(f"Check file type, links and size at {p}")
    if os.path.samefile(a, b):
        raise SystemExit(f"Both paths point to the same file at {name}")
    with a.open("rb") as source, b.open("rb") as copy:
        while True:
            block = source.read(1024 * 1024)
            if block != copy.read(1024 * 1024):
                raise SystemExit(f"Different content at {name}")
            if not block:
                break
print(f"Compared {len(names)} restored files.")
PY
```

This checks the two copies. Also compare the original files to the
recorded hashes. The same incorrect frame could be present in both.
Verify the archive on independent storage before retiring the originals.

## Recover frames missing from the working copy

In one recovery, all 101 review movies decoded and all 915 files in the
portable review matched their hashes. The original delivery inventory
still showed 4,753 missing PNGs. The movies and the source sequences
had separate acceptance checks.

1. Protect the backup first. If a sync can propagate deletions, have the
   backup owner pause it or protect a version outside its reach before
   proceeding. Preserve the surviving project files and stop writers.
   Keep the original inventory and verifier. Check their recorded hashes.
   A new inventory of the current folder would omit the missing paths.
2. Check when the backup finished. Look for a read-only snapshot that
   predates the loss and record its identifier privately. A snapshot can
   expire or capture a transfer in progress. Confirm it will remain
   available during recovery. Verify the needed files, copy them promptly
   to independent private storage and verify that copy.
3. Match the exact path, byte length and SHA-256 of each missing frame.
   If a review folder used links to select takes, check the recorded
   mapping to the original source paths. Several takes may have the same
   frame numbers. Keep conflicting copies separate.
4. Restore to a new private directory. Reject unexpected paths, symbolic
   links and files with a link count other than one. Compare each restored
   file with its original digest. Reconstruct the project there using verified
   copies of the surviving files. Recreate only known internal links after
   checking their targets stay inside the restore directory.
5. Confirm the original verifier resolves every inventory path inside the
   restore directory. Stop if it reads from the working project, a backup
   or another copy. Run the original delivery check on the reconstruction.
   Keep gaps visible. Give a new render or a frame decoded from a movie
   its own record if its bytes differ.
6. Return only recorded files whose destination paths are still absent.
   Check the physical parent directories. Recreate only missing directories
   on recorded paths. Prepare and verify each file in private staging on
   the same volume. Install it atomically without replacement. On POSIX,
   `link()` can create the new name exclusively. Remove the staging name
   after verifying the installed file. Stop and report any conflict or
   failed check to the owner.
7. Verify each returned file's hash in place and repeat the original delivery
   check on the working project. Once it passes, the owner can resume
   writers and sync. Confirm a fresh backup contains the restored files
   before releasing the independent recovery copy.

## Check the remote copy

A synced folder on a Mac can contain both a local download and a
remote copy. Reading the local file checks the download already on
disk. In one test the folder briefly reported a server error while its
children were uploading. A successful write and a listing were both
too early to claim success.

Wait for each file to report a completed upload without a conflict
or sync error. Check that sharing matches the owner's instructions.
When the provider supports it, remove only the cached download of a
test archive, confirm that it is remote, fetch it again and verify
the digest and every entry. Repeat for each part. Keep the original
source tree and a verified local copy throughout the test. A sync
service can propagate deletions across devices.

Move the approved frames aside temporarily. Check the remaining
file inventory, reopen the scenes and run the review checks again.
Stop if any inputs changed. Only release the approved local frames
after the recovery and dependency checks pass. Count temporary
archives separately when reporting the saving. Keep the destination,
hashes and restore instructions with the project handoff.
