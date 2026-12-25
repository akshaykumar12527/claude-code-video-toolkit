# Local studio storage

Run `uv run tools/studio_storage.py audit` at handoff and before retiring a worktree. This is a local filesystem tool. It starts no editors and makes no provider calls.

## Locate work in other checkouts

A local audit sees only the current checkout. In one storage review an editor's data
folder held a second checkout with over 30 GiB of project and scratch files. The
session logs accounted for a much smaller share. Before clearing application data,
run this from a trusted toolkit checkout.

```sh
uv run tools/studio_storage.py worktrees
```

Use a Git version that supports `git worktree list --porcelain -z`. Check for `-z`
in `git worktree list -h`. Add `--details` to the storage command to see private
paths locally. It asks Git for registered worktrees, then reads filesystem
metadata under each one's `projects/` and `scratch/`.
It starts no editors, takes no stage locks and removes nothing. It does not search for
other repositories, application caches or archives outside these folders.

- The current checkout comes first. Each file counts once by device and inode. Hard links
  count toward the first tree that contains the file. A nested checkout has its own row.
  Its parent reports the number of skipped checkouts in `nested_checkouts` and reads
  `partial`. Files outside the nested checkout's two data folders are excluded from both
  rows. Inspect the entire checkout before removing a parent folder.
- The total estimates storage across the measured directories. Shared APFS blocks can
  appear more than once. Use [the Mac storage check](blender/discoveries/shared-storage.md)
  before estimating what removal might free.
- The scan skips symbolic links. A linked data root, a read failure, a different
  device or a Windows reparse point such as a cloud placeholder makes the row
  `partial`. Files without an inode number count separately and also mark the row
  `partial`. Treat partial totals as incomplete.
- Git can flag a checkout as `prunable` while its files still exist. The tool measures
  those files when it can. A `missing`, `aliased`, `unavailable` or `bare` checkout
  has no estimate. Check `exists` (`null` if unknown) and inspect it separately.
  Git's locked flag describes the worktree. Check for running processes separately.
- A large or detached worktree can contain the only copy of a film. Follow the
  [retirement checks](#retire-a-project) before removing it.

## What survives

| Event | Behaviour |
|---|---|
| Start and shutdown | The Blender session server and local Unreal supervisor check disk pressure at launch and exit. Managed Unreal checks before start and after stop. Warnings go to stderr. |
| Another render | Previous frames stay in place. The audit identifies Unreal runs and intermediate data. |
| New agent session | Reuse the private archive path from your handoff. A different checkout can have an empty projects directory. |
| Reboot | Files normally remain on disk. A stale session marker blocks cleanup. Investigate it before touching the stage. There is no boot job. |
| Worktree removal | Ignored projects, scratch and local receipts may disappear together. Archives outside the worktree survive its removal. |

Default warnings are 10 GiB of extra scratch and less than 50 GiB free. Set `STUDIO_SCRATCH_GIB` and `STUDIO_FREE_GIB` to change them. Set `STUDIO_STORAGE_AUDIT=0` to silence the session hooks. Audit counts each inode once across projects and scratch, assigning shared files to projects first. Stage rows are standalone estimates. Copy-on-write sharing, sparse files and filesystem snapshots affect actual free space. Warnings do not stop work. The hooks do not hash, archive or remove files.

## Check shared Remotion dependencies

A finished project can supply another project's `node_modules` through a symbolic
link. Removing the shared folder leaves the link in place. We found five projects
with missing targets. One project and its sibling pinned different Remotion
versions. A sixth project had a working link, but the installed version differed
from the one in the lockfile.

### Record dependencies before cleanup

From the toolkit root on macOS or Linux, list direct links in `projects/*/node_modules`.
Run this in each relevant checkout. Keep paths and command output private.

```sh
test -d projects && test ! -L projects &&
  find projects -mindepth 2 -maxdepth 2 -name node_modules -type l -exec ls -ld {} +
```

Check the exit status. Stop on failure, including a linked `projects` directory.
This lists broken links too. Resolve relative targets from the directory containing
the link. **An empty list cannot rule out other consumers.** Check linked project
roots, nested projects, workspaces, individual package links, `file:` dependencies
and lockfile entries with `"link": true`. Node can load a package from a parent
directory or through `NODE_PATH`.

Record these results from each consumer's project directory before changing anything.
The two Node commands show the resolved entry point and the local package version.

```sh
node -v
npm -v
node -p "require.resolve('remotion')"
node -p "require('./node_modules/remotion/package.json').version"
npm ls --all
```

Check the resolved path against the folder under review. Use `pwd -P` inside that
folder to see its physical path. If resolution fails or the local copy is missing,
keep the project for investigation. Record missing or invalid packages. Keep any
installation needed to reproduce a build.

### Test a lockfile separately

For a standalone project with trusted registry packages, prefer the project's own
`package-lock.json`. If only a sibling has one, first compare dependencies, development
packages and exact version pins. Match Node and npm versions. Review relevant
`.npmrc` keys privately and reproduce registry and dependency settings, including
peer dependency flags. Keep tokens out of copies, commands and reports.

Run this whole block from the consumer directory. Set `lock` to the candidate file.
Use this only for registry dependencies with a lockfile that lists `packages`.
Stop if either file names a local dependency or a workspace. The block creates
a private directory under `/tmp` and prints its physical path. Never run the install
line alone in a working project. It can remove an installation used by others.

```sh
(
  set -e
  unset NODE_PATH
  lock=package-lock.json
  trial=$(mktemp -d /tmp/remotion-check.XXXXXXXX)
  printf 'Private test directory %s\n' "$(cd "$trial" && pwd -P)"
  cp package.json "$trial/package.json"
  cp "$lock" "$trial/package-lock.json"
  cd "$trial"
  test ! -e node_modules && test ! -L node_modules || exit 1
  node -e '
    const project = require("./package.json")
    const lock = require("./package-lock.json")
    const data = JSON.stringify([project, lock])
    if (project.workspaces || !lock.packages ||
        /"link":true|"(file|link|workspace):/i.test(data)) process.exit(1)
  '
  npm ci --ignore-scripts --include=dev --include=optional --no-audit --no-fund
  npm ls --all
  node -p "require.resolve('remotion')"
  node -p "require('./node_modules/remotion/package.json').version"
)
```

Stop on any error. Confirm resolution stays in the test directory. Inspect
`remotion` and every `@remotion/*` package throughout the tree. Investigate duplicate
installations and version differences. Compare with the exact pins in `package.json`
and with the original installation. Keep the tested lockfile with the project and
record its source. Remove only your own temporary copy after the check.

This test skips install scripts and checks package resolution only. Verify a real
build separately. Review the affected projects and get approval before removing
any shared folder.

## Check a Remotion bundle before clearing it

A bundle can hold an earlier take after the project has moved on. We checked ten bundles.
In nine, every file under `out/bundle/public/` matched the current file at the same path
under `public/`. In the tenth, three files were missing from those paths under `public/`
and four had different contents. We kept that bundle.

If your project copies `public/` to `out/bundle/public/`, stop any processes writing to
these trees. From the project directory on macOS or Linux, check that `out`, `out/bundle`,
`out/bundle/public` and `public` are directories. Stop if any is a symbolic link.
Check both trees for links and other special files.

```sh
find out/bundle/public public ! -type f ! -type d -print
```

If this prints any paths or reports an error, keep the bundle for review. Otherwise
compare the two trees.

```sh
diff -qr out/bundle/public public
```

Look for **both an exit status of 0 and no output** before calling the trees a match.
In a macOS test, `diff` printed a difference but returned 0 when a file on one side
was a directory on the other. We saw this in both directions.

Read every difference, including when `diff` exits with 1. Keep the bundle for review
unless every difference is an extra entry on the current project side (`public/`).
An exit status above 1 or any error means the comparison failed. Keep the bundle.

This checks the copied assets alone. Check the rest of the bundle for work you still need,
including the exact build used for a render. Get approval before removing anything.

## Save a private version

Stop writers first. Choose a trusted checkout. The default destination is `~/VideoStudio/archives`. Keep that directory private. The contents can include local configuration, scripts and billing records. Never commit or upload the whole archive.

```sh
uv run tools/studio_storage.py archive
# Set A to the returned archive directory, including its digest.
uv run tools/studio_storage.py verify "$A"
uv run tools/studio_storage.py restore "$A" /path/to/a/new/private/project
```

The archive holds a readable tree and an inventory. It checks every copy against the source before installation. The directory name is the SHA256 of the inventory. Keep that ID in independent private records. Repeating the same inputs reuses the same verified version. Different inputs produce separate versions. There is no automatic expiration of archives.

On macOS this uses filesystem clones. A later write to either file leaves the other intact. If cloning is unavailable, check free space before requesting `--full-copy`. Other platforms use ordinary copies. A clone on the same disk protects against worktree loss only. Keep an independent backup on a second device for disk failure. Plan for full temporary space on a copying filesystem.

The default project is `projects/unreal-studio`. Its archive also covers the managed Unreal lease directory, legacy ledger, stage store and managed stage inputs under scratch. It excludes stage Saved, Intermediate, DerivedDataCache and session locks. Move accepted frames and any unique material you want to keep into the production project before archiving. On POSIX and Windows the archive holds existing stage locks during copying. It reports stages without locks and pending saves. An interrupted save is forensic evidence only. Recover from the last verified snapshot. Use `archive --project NAME` for another private production folder such as a Blender project. Only that project folder is included.

Restore creates a new production folder. Review the archived scratch records separately. Never revive stale sessions or blindly replace a newer ledger. Before any new spending, reconcile live provider state and restore the correct private budget history. For editable takes use the [Unreal snapshot procedure](unreal/discoveries/portable-replay.md).

## Retire a project

At sign-off, keep the approved films, editable sources, original media, permissions,
receipts and decisions. Check dependencies outside the project, including
[shared Remotion installations](#check-shared-remotion-dependencies) and other
projects that load a rig or voice from this folder. Give each finished version one
verified archive and record its ID privately. Use a documented supplement for
additional paths. When a file changes at an existing path, save a new version to
avoid conflicting restores.

**Test recovery against the live files.** Archive verification checks what was saved.
It can succeed even when a newer film is missing. In one test over 9,000 files matched
but a later movie was missing. Restoring a saved supplement closed the gap.

Stop writers. Verify each archive you plan to retain against its recorded ID. Restore
each into a separate fresh directory outside the checkout. Use the root of the restored
project, where the film and source paths begin. An Unreal restore leaves scratch records
in the archive. For a supplement stored separately, verify its recorded checksums and
restore it with the original project-relative paths. Never fill gaps from the live tree.
If anything is missing, save and verify the missing work, then repeat the restore.

Run the first command for a single restore or the second for a base and a supplement.

```sh
uv run tools/studio_storage.py retirement-check "$LIVE_PROJECT" "$RESTORED_PROJECT"
uv run tools/studio_storage.py retirement-check "$LIVE_PROJECT" "$RESTORED_PROJECT" "$EXTRA"
```

The check is read-only. Use distinct real directories, including their parent paths.
Use the exact physical paths. On macOS, `pwd -P` resolves a linked parent. Compare
before browsing in Finder, which can add a `.DS_Store` file to the restore.
Keep linked projects for separate review. The command refuses links and files shared
by hard links across the inputs.

A match requires exit 0 and `project_files_match` set to true. Exit 3 means the comparison
found missing, extra or changed files, or two restores disagreed on a path. Treat any
other failure as incomplete. The command prints counts. Add `--details` only for private
inspection of relative paths. Share counts alone.

A match covers file paths and bytes. It skips empty directories and does not check
permissions, timestamps, external dependencies or scratch space. Play the restored
films, reopen the edit and check the independent backup before releasing a working copy.

**Review working files separately.** Run the audit in the checkout you intend to retire.
Keep unique renders, unfinished saves and any material needed to rebuild a scene. Review
old drafts, generated bundles and caches with the owner. Stop the editor and check the
stage locks before touching generated data. Use the [frame review](#review-retention)
for numbered renders and [check shared disk space](blender/discoveries/shared-storage.md)
before estimating savings on macOS. A match in a history inventory alone does not put a
frame in the cleanup plan. Use the verified archive of that production version.

**Retire the checkout last.** Confirm the commits are preserved and check
`git status --short --ignored` in the old worktree. Inspect ignored directories, including
scratch, and check for other users of those paths. Save the exact cleanup plan and
recovery instructions privately. Get approval for the specific removals. Use
`git worktree remove` from another checkout only when the old worktree is idle and
everything needed has a verified recovery path. Stop if Git refuses. Recheck the
retained files and record the space recovered.

## Review retention

```sh
uv run tools/studio_storage.py duplicates "$A"
uv run tools/studio_storage.py cleanup "$A" --dry-run
```

These commands check only numbered PNG and EXR queue frames in managed Unreal run and job directories on POSIX. They match bytes against the archived production project. A private copy under archived scratch alone is insufficient. Duplicates includes recent matches. The cleanup plan only includes matches at least seven days old by modification time. Increase the window with `--days`. After 14 days the audit flags older stages for manual review based on directory and sidecar timestamps. This is a hint, never permission to remove a stage.

Keep source assets, accepted movies, snapshots, receipts, decisions and selected comparisons. Keep a frame directory when tools still need its original paths. Place a `.keep` marker in the stage, run or job to protect it. The tool cannot infer creative intent or every external dependency. It skips linked frames, pending jobs, busy stages and incomplete saves. It never prunes Blender data, unique frames, intermediate directories or whole stages.

Review the exact plan including every source path and recovery path. Save that plan privately. **Only after explicit approval** of the plan, run `uv run tools/studio_storage.py cleanup "$A" --approve REVIEWED_SHA256` with the same retention window. This permanently unlinks the listed scratch copies. It regenerates the plan from disk, takes studio locks and rechecks files. Use an idle trusted filesystem and keep other writers out. A change can interrupt cleanup after some files have been removed. Audit again after interruption. To recover a frame, copy its recorded archive counterpart to the missing path and verify the recorded hash.
