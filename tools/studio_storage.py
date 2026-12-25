"""Private studio archives and conservative local render retention. Standard library only."""
import argparse
from collections import Counter
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
GIB = 1024**3
DEFAULT_ARCHIVE = Path("~/VideoStudio/archives")


def encode(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode()


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()


def regular(path):
    if path.resolve() != path or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected a regular file without links: {path}")
    return path


def files(folder):
    """Do not cross symlinks, including dangling links."""
    if folder.is_symlink():
        raise ValueError(f"Unexpected link: {folder}")
    if folder.is_file():
        yield regular(folder)
    elif folder.is_dir():
        for child in folder.iterdir():
            yield from files(child)
    else:
        raise ValueError(f"Missing or special path: {folder}")


def stages(root):
    scratch = root / "scratch"
    if scratch.is_symlink():
        raise ValueError("Unexpected scratch link")
    for marker in scratch.rglob(".studio"):
        if marker.is_file() and (marker.parent / "Stage.uproject").is_file():
            yield regular(marker).parent


def protected(root, project):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", project):
        raise ValueError("Use one project directory name")
    yield from files(root / "projects" / project)
    if project != "unreal-studio":
        return
    for name in ("unreal-leases", "unreal-cloud/leases.jsonl", "stage-store"):
        path = root / "scratch" / name
        if path.exists():
            yield from files(path)
    for stage in stages(root):
        if (stage / "session.json").exists():
            raise ValueError(f"Stop the editor before archiving {stage}")
        for child in stage.iterdir():
            if child.name not in {"Intermediate", "Saved", "DerivedDataCache", "session.lock"}:
                yield from files(child)


def copy_private(src, dst, clone):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if clone:
        import ctypes

        clonefile = ctypes.CDLL(None, use_errno=True).clonefile
        if clonefile(os.fsencode(src), os.fsencode(dst), 0):
            raise OSError(ctypes.get_errno(), "Cannot clone here. Check space before --full-copy")
    else:
        shutil.copy2(src, dst)


def fingerprint(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def archive(root, base, project, full_copy=False):
    warnings = []
    with contextlib.ExitStack() as locks:
        if project == "unreal-studio":
            for stage in sorted(stages(root)):
                if os.path.lexists(stage / "session.lock"):
                    locks.enter_context(stage_lock(stage))
                else:
                    warnings.append(f"No existing lock for {stage}. Confirm writers are stopped")
                if os.path.lexists(stage / ".save-pending"):
                    warnings.append(f"Interrupted save at {stage}. Forensic copy only")
            warnings.append("Excludes stage Saved folders. Preserve unique renders separately")
        result = _archive(root, base, project, full_copy)
        return dict(result, warnings=warnings)


def _archive(root, base, project, full_copy):
    if base.is_relative_to(root) or base.resolve() != base:
        raise ValueError("Choose an archive outside the checkout without links")
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix" and (
        base.stat().st_mode & 0o077 or base.stat().st_uid != os.getuid()
    ):
        raise ValueError("Use a private archive directory (mode 0700)")
    clone = sys.platform == "darwin" and not full_copy
    sources = {p: fingerprint(p) for p in protected(root, project)}
    if not sources:
        raise ValueError("No project files")
    if not clone and sum(v[2] for v in sources.values()) > shutil.disk_usage(base).free:
        raise ValueError("Insufficient space for full copy")
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        folder = Path(tmp) / "snapshot"
        folder.mkdir(mode=0o700)
        index = {}
        for src in sources:
            key = src.relative_to(root).as_posix()
            dst = folder / "tree" / key
            copy_private(regular(src), dst, clone)
            index[key] = digest(src)
            if digest(regular(dst)) != index[key] or dst.samefile(src):
                raise ValueError(f"Unverified copy: {key}")
        if sources != {p: fingerprint(p) for p in protected(root, project)}:
            raise ValueError("Source changed during archive. Retry after stopping writers")
        data = encode({"project": project, "files": index, "version": 1})
        token = hashlib.sha256(data).hexdigest()
        (folder / "inventory.json").write_bytes(data)
        target = base / token
        if target.exists():
            verify(target)
        else:
            folder.rename(target)
    return dict(archive=str(target), files=len(index), cloned=clone,
                logical_bytes=sum(v[2] for v in sources.values()))


def inventory(folder):
    manifest = regular(folder / "inventory.json")
    data = manifest.read_bytes()
    if hashlib.sha256(data).hexdigest() != folder.name:
        raise ValueError("Archive index digest mismatch")
    record = json.loads(data)
    if record.get("version") != 1 or not record.get("files"):
        raise ValueError("Invalid archive")
    for key, sha in record["files"].items():
        if (key.startswith("/") or ".." in Path(key).parts or "\\" in key
                or Path(key).as_posix() != key or not re.fullmatch("[a-f0-9]{64}", sha)):
            raise ValueError("Invalid archive entry")
    return record


def verify(folder):
    record = inventory(folder)
    for key, sha in record["files"].items():
        if digest(regular(folder / "tree" / key)) != sha:
            raise ValueError(f"Archive mismatch: {key}")
    return dict(archive=str(folder), files=len(record["files"]), verified=True)


def restore(folder, target, full_copy=False):
    """Recover just the production project. Never activate archived scratch state."""
    record = inventory(folder)
    name = record["project"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name):
        raise ValueError("Invalid project name")
    if os.path.lexists(target) or target.resolve() != target or target.is_relative_to(folder):
        raise ValueError("Choose a fresh destination outside the archive")
    prefix = "projects/" + name + "/"
    entries = [(k, h) for k, h in record["files"].items() if k.startswith(prefix)]
    if not entries:
        raise ValueError("No matching project files")
    clone = sys.platform == "darwin" and not full_copy
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "project"
        dest.mkdir(mode=0o700)
        for key, sha in entries:
            src = regular(folder / "tree" / key)
            dst = dest / key.removeprefix(prefix)
            copy_private(src, dst, clone)
            if digest(dst) != sha:
                raise ValueError(f"Bad restored file: {key}")
        if os.path.lexists(target):
            raise ValueError("Destination appeared during recovery")
        dest.rename(target)
    return dict(project=name, restored=len(entries), destination=str(target))


class _RetirementError(ValueError):
    """A comparison failure that can be shown without revealing private paths."""


def _project_manifest(folder):
    """Fingerprint ordinary files in a stopped, trusted production folder."""
    if not folder.is_dir() or folder.resolve(strict=True) != folder:
        raise _RetirementError("Use the exact physical path to each existing directory without links")
    manifest = {p.relative_to(folder).as_posix(): fingerprint(p) for p in files(folder)}
    if not manifest:
        raise _RetirementError("A project directory has no files")
    return manifest


def retirement_check(live, restored, *supplements, details=False):
    """Compare project files with independent restores. Never authorise removal."""
    roots = [p.expanduser().absolute() for p in (live, restored, *supplements)]
    manifests = []
    inodes = set()
    for i, folder in enumerate(roots):
        if any(folder.is_relative_to(p) or p.is_relative_to(folder) for p in roots[:i]):
            raise _RetirementError("Choose separate, non-overlapping project directories")
        inventory = _project_manifest(folder)
        identities = {fp[:2] for fp in inventory.values()}
        if not inodes.isdisjoint(identities):
            raise _RetirementError("Project directories share files. Make independent restores")
        inodes.update(identities)
        manifests.append(inventory)

    # Hash each root separately. A conflicting supplement must never mask a stale file.
    original = {}
    recovered = {}
    conflicts = set()
    for index, (folder, manifest) in enumerate(zip(roots, manifests)):
        for key in manifest:
            sha = digest(regular(folder / key))
            if index == 0:
                original[key] = sha
            elif recovered.setdefault(key, sha) != sha:
                conflicts.add(key)

    if any(_project_manifest(folder) != before for folder, before in zip(roots, manifests)):
        raise _RetirementError("Files changed during comparison. Stop writers and retry")

    common = (original.keys() & recovered.keys()) - conflicts
    changed = {key for key in common if original[key] != recovered[key]}
    issues = dict(only_in_live=sorted(original.keys() - recovered.keys()),
                  only_in_restore=sorted(recovered.keys() - original.keys()),
                  different_contents=sorted(changed), restore_conflicts=sorted(conflicts))
    report = dict(matched_files=len(common) - len(changed),
                  project_files_match=not any(issues.values()),
                  counts={key: len(paths) for key, paths in issues.items()})
    if details:
        report["paths"] = issues
    return report


def _registered(root):
    """Ask the current repository only. Preserve unusual path characters and lock flags."""
    try:
        data = subprocess.check_output(
            ["git", "--no-optional-locks", "worktree", "list", "--porcelain", "-z"],
            cwd=root, stderr=subprocess.PIPE,
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("Cannot list worktrees. Run in a Git checkout with worktree -z support") from exc
    entries = {}
    for record in data.split(b"\0\0"):
        if not record:
            continue
        first, *rest = record.split(b"\0")
        folder = Path(os.fsdecode(first.removeprefix(b"worktree ")))
        if not first.startswith(b"worktree ") or not folder.is_absolute():
            raise ValueError("Unexpected Git worktree record")
        entries[folder] = {field.partition(b" ")[0] for field in rest}
    if root not in entries:
        raise ValueError("The toolkit directory is not a registered worktree")
    return entries


def _tree_data(folder, registered, identities, seen, device):
    """Count local files. Flag incomplete reads and separate nested checkouts."""
    total = nested = 0
    complete = True
    pending = [folder]
    while pending:
        path = pending.pop()
        try:
            info = path.lstat()
        except FileNotFoundError:
            if path != folder:
                complete = False
            continue
        except OSError:
            complete = False
            continue
        if path in registered or (stat.S_ISDIR(info.st_mode)
                                  and (info.st_dev, info.st_ino) in identities):
            nested += 1
            complete = False
            continue
        if stat.S_ISLNK(info.st_mode):
            if path == folder:
                complete = False
            continue
        if info.st_dev != device or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            complete = False
            continue
        if stat.S_ISDIR(info.st_mode):
            try:
                pending.extend(path.iterdir())
            except OSError:
                complete = False
        elif path == folder:
            complete = False
        elif stat.S_ISREG(info.st_mode):
            key = info.st_dev, info.st_ino
            if not info.st_ino:
                complete = False
            if not info.st_ino or key not in seen:
                seen.add(key)
                total += info.st_blocks * 512 if hasattr(info, "st_blocks") else info.st_size
    return total, complete, nested


def worktree_usage(root, details=False):
    """Count project and scratch data in registered checkouts, current one first."""
    entries = _registered(root)
    rows = []
    scans = []
    identities = set()
    for folder in sorted(entries, key=lambda p: (p != root, str(p))):
        flags = entries[folder]
        row = dict(current=folder == root, locked=b"locked" in flags,
                   prunable=b"prunable" in flags, exists=None, status="unavailable")
        if details:
            row["path"] = str(folder)
        rows.append(row)
        try:
            info = folder.lstat()
            row["exists"] = True
            if stat.S_ISDIR(info.st_mode) and info.st_ino:
                identities.add((info.st_dev, info.st_ino))
            if b"bare" in flags:
                row["status"] = "bare"
                continue
            if stat.S_ISLNK(info.st_mode) or folder.resolve(strict=True) != folder:
                row["status"] = "aliased"
                continue
            if not stat.S_ISDIR(info.st_mode):
                continue
        except FileNotFoundError:
            if row["exists"] is None:
                row.update(exists=False, status="missing")
            continue
        except (OSError, RuntimeError):
            continue
        scans.append((folder, info.st_dev, row))

    # Git and the filesystem can spell one directory with different case or Unicode forms.
    seen = set()
    for folder, device, row in scans:
        row.update(status="measured", nested_checkouts=0)
        for name in ("projects", "scratch"):
            size, complete, nested = _tree_data(folder / name, entries, identities, seen, device)
            row[name + "_bytes"] = size
            row["nested_checkouts"] += nested
            if not complete:
                row["status"] = "partial"
    total = sum(row.get(key, 0) for row in rows for key in ("projects_bytes", "scratch_bytes"))
    return dict(worktrees=rows, measured_bytes=total)


def usage(folder, seen):
    total = 0
    if not folder.is_dir() or folder.is_symlink() or folder.resolve() != folder:
        return 0
    for parent, _, names in os.walk(folder):
        for name in names:
            try:
                info = (Path(parent) / name).lstat()
            except FileNotFoundError:
                continue
            key = info.st_dev, info.st_ino
            if key not in seen and stat.S_ISREG(info.st_mode):
                seen.add(key)
                total += info.st_blocks * 512 if hasattr(info, "st_blocks") else info.st_size
    return total


def blockers(stage):
    reasons = [name for name in (".save-pending", "session.json", ".keep")
               if os.path.lexists(stage / name)]
    for name in ("session.lock", "stage-state.json", "Content/StudioStage.umap"):
        if not (stage / name).is_file():
            reasons.append("missing " + name)
    return reasons


def audit(root, budget=10, floor=50):
    seen = set()
    private = usage(root / "projects", seen)
    scratch = usage(root / "scratch", seen)
    free = shutil.disk_usage(root).free
    rows = []
    for path in sorted(stages(root)):
        blocked = blockers(path)
        if not blocked:
            try:
                with idle(path):
                    pass
            except (RuntimeError, ValueError, OSError):
                blocked.append("busy or lock unavailable")
        last = max((p.stat().st_mtime for p in (path, path / "Saved/Studio",
                                                path / "stage-state.json") if p.exists()))
        rows.append(dict(stage=str(path.relative_to(root)), blocked=blocked,
                         review_after_14_days=not blocked and time.time() - last >= 14 * 86400,
                         runs=usage(path / "Saved/Studio", set()),
                         intermediate=usage(path / "Intermediate", set())))
    warnings = []
    if scratch > budget * GIB:
        warnings.append("scratch over budget")
    if free < floor * GIB:
        warnings.append("low free space")
    return dict(free_bytes=free, projects_bytes=private, scratch_extra_bytes=scratch,
                warnings=warnings, stages=rows)


def notice(root):
    """Advisory CLI hook. Synchronous size scan. Errors do not veto shutdown."""
    try:
        if os.environ.get("STUDIO_STORAGE_AUDIT") == "0":
            return
        seen = set()
        usage(root / "projects", seen)
        scratch = usage(root / "scratch", seen)
        free = shutil.disk_usage(root).free
        if (scratch > float(os.getenv("STUDIO_SCRATCH_GIB", "10")) * GIB
                or free < float(os.getenv("STUDIO_FREE_GIB", "50")) * GIB):
            print(f"Studio storage: scratch {scratch/GIB:.1f} GiB, free {free/GIB:.1f} GiB. "
                  "Run tools/studio_storage.py audit.", file=sys.stderr)
    except (OSError, ValueError):
        pass


@contextlib.contextmanager
def stage_lock(stage):
    """Use the existing lock without creating a studio or modifying its files."""
    path = regular(stage / "session.lock")
    if os.name == "nt":
        import msvcrt

        with path.open("r+b") as stream:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                yield
            finally:
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        return
    if os.name != "posix":
        raise RuntimeError("Unsupported stage lock platform")
    import fcntl

    with path.open("rb") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@contextlib.contextmanager
def idle(stage):
    if os.name != "posix":
        raise RuntimeError("Frame retention requires POSIX")
    with stage_lock(stage):
        if blockers(stage):
            raise RuntimeError(f"Blocked stage: {stage}")
        yield


def frame_candidates(stage):
    folder = stage / "Saved/Studio"
    if not folder.is_dir() or folder.resolve() != folder:
        return
    for run in folder.iterdir():
        if not run.is_dir() or run.is_symlink() or not re.fullmatch("[0-9a-f]{32}", run.name):
            continue
        if any(os.path.lexists(run / name) for name in (".keep", "request.json")):
            continue
        for shot in run.iterdir():
            if not shot.is_dir() or shot.is_symlink() or not re.fullmatch("[0-9a-f]{32}", shot.name):
                continue
            if os.path.lexists(shot / ".keep"):
                continue
            for frame in shot.iterdir():
                if re.fullmatch(r"shot_[0-9]{4,8}\.(png|exr)", frame.name):
                    info = frame.lstat()
                    if stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size:
                        yield frame


def archive_frames(folder):
    record = inventory(folder)
    if record["project"] != "unreal-studio":
        raise ValueError("Only Unreal frame cleanup is supported")
    by_size = {}
    for key, sha in record["files"].items():
        if key.startswith("projects/unreal-studio/") and key.lower().endswith((".png", ".exr")):
            path = regular(folder / "tree" / key)
            by_size.setdefault(path.stat().st_size, {})[sha] = key
    return by_size


def plan(root, folder, days=7):
    if folder.is_relative_to(root) or days < 0:
        raise ValueError("Use an external archive and nonnegative retention")
    index = archive_frames(folder)
    cutoff = time.time() - days * 86400
    counts, matches, blocked = Counter(), [], {}
    for stage in sorted(stages(root)):
        label = str(stage.relative_to(root))
        reasons = blockers(stage)
        if reasons:
            blocked[label] = reasons
            continue
        try:
            with idle(stage):
                for frame in sorted(frame_candidates(stage)):
                    fp = fingerprint(frame)
                    counts["frames"] += 1
                    options = index.get(fp[2])
                    if not options:
                        continue
                    sha = digest(frame)
                    if sha not in options:
                        continue
                    key = options[sha]
                    copy = regular(folder / "tree" / key)
                    if copy.samefile(frame) or digest(copy) != sha:
                        raise ValueError(f"Invalid archive copy: {key}")
                    counts["duplicates"] += 1
                    counts["duplicate_bytes"] += fp[2]
                    if fp[3] / 1e9 > cutoff:
                        counts["recent"] += 1
                        continue
                    matches.append(dict(stage=label, path=str(frame.relative_to(root)),
                                        copy=key, sha256=sha, identity=fp))
        except BlockingIOError:
            blocked[label] = ["locked"]
    counts["eligible"] = len(matches)
    counts["eligible_bytes"] = sum(m["identity"][2] for m in matches)
    review = dict(root=str(root), archive=str(folder), days=days, matches=matches)
    return dict(summary=counts, blocked=blocked, plan=review,
                digest=hashlib.sha256(encode(review)).hexdigest())


def apply_plan(root, folder, days, approved):
    """Regenerate from disk. No paths from an externally supplied plan are executed."""
    if days < 7:
        raise ValueError("Keep at least seven days before pruning")
    report = plan(root, folder, days)
    if report["digest"] != approved:
        raise ValueError("Plan changed. Review a new dry run")
    rows = report["plan"]["matches"]
    with contextlib.ExitStack() as locks:
        for stage in sorted({root / row["stage"] for row in rows}):
            locks.enter_context(idle(stage))
        for row in rows:
            frame = regular(root / row["path"])
            copy = regular(folder / "tree" / row["copy"])
            if (frame.stat().st_nlink != 1 or fingerprint(frame) != row["identity"]
                    or digest(frame) != row["sha256"] or digest(copy) != row["sha256"]):
                raise ValueError("Files changed. Review a new dry run")
        for row in rows:
            frame = regular(root / row["path"])
            if (blockers(root / row["stage"]) or fingerprint(frame) != row["identity"]
                    or any(os.path.lexists(p / ".keep") for p in (frame.parent, frame.parent.parent))
                    or os.path.lexists(frame.parent.parent / "request.json")):
                raise ValueError("Stage changed during cleanup. Audit again")
            frame.unlink()
    return dict(removed=len(rows), approved=approved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    worktrees = sub.add_parser("worktrees", help="Count local data across registered Git worktrees")
    worktrees.add_argument("--details", action="store_true", help="Include private worktree paths")
    check = sub.add_parser("audit")
    check.add_argument("--scratch-gib", type=float, default=os.getenv("STUDIO_SCRATCH_GIB", "10"))
    check.add_argument("--free-gib", type=float, default=os.getenv("STUDIO_FREE_GIB", "50"))
    save = sub.add_parser("archive")
    save.add_argument("--base", type=Path, default=DEFAULT_ARCHIVE)
    save.add_argument("--project", default="unreal-studio")
    save.add_argument("--full-copy", action="store_true")
    recover = sub.add_parser("restore")
    recover.add_argument("archive", type=Path)
    recover.add_argument("destination", type=Path)
    recover.add_argument("--full-copy", action="store_true")
    compare = sub.add_parser("retirement-check", help="Compare project files with a fresh restore")
    compare.add_argument("live", type=Path)
    compare.add_argument("restored", type=Path)
    compare.add_argument("supplements", type=Path, nargs="*")
    compare.add_argument("--details", action="store_true", help="Include private relative paths")
    for op in ("verify", "duplicates", "cleanup"):
        command = sub.add_parser(op)
        command.add_argument("archive", type=Path)
    command.add_argument("--days", type=int, default=7)
    mode = command.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--approve", metavar="REVIEWED_SHA256")
    args = parser.parse_args()
    if args.op == "worktrees":
        return worktree_usage(ROOT, args.details)
    if args.op == "audit":
        return audit(ROOT, args.scratch_gib, args.free_gib)
    if args.op == "retirement-check":
        try:
            return retirement_check(args.live, args.restored, *args.supplements, details=args.details)
        except (OSError, RuntimeError, ValueError) as error:
            if args.details or isinstance(error, _RetirementError):
                raise
            raise ValueError("Cannot compare these trees. Check the physical paths and stop writers. "
                             "Use --details only in private") from None
    if args.op == "archive":
        return archive(ROOT, args.base.expanduser().absolute(), args.project, args.full_copy)
    folder = args.archive.expanduser().absolute()
    if args.op == "restore":
        return restore(folder, args.destination.expanduser().absolute(), args.full_copy)
    if args.op == "verify":
        return verify(folder)
    if args.op == "duplicates":
        report = plan(ROOT, folder, 0)
        return dict(duplicates=report["plan"]["matches"], blocked=report["blocked"],
                    counts={k: v for k, v in report["summary"].items() if not k.startswith("eligible")})
    print("A same-disk archive cannot protect against disk failure. Keep an independent backup.",
          file=sys.stderr)
    if args.approve is not None:
        return apply_plan(ROOT, folder, args.days, args.approve)
    return plan(ROOT, folder, args.days)


if __name__ == "__main__":
    try:
        report = main()
        print(json.dumps(report, indent=2))
        if isinstance(report, dict) and report.get("project_files_match") is False:
            sys.exit(3)
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        sys.exit(f"Storage check failed: {exc}")
