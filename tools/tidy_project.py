#!/usr/bin/env python3
"""Trim a published project down to what a republish or re-edit needs.

Dry run by default. Nothing is removed without --delete and an explicit --final.

  python3 tools/tidy_project.py how-sim-card-works
  python3 tools/tidy_project.py how-sim-card-works --final out/final.mp4
  python3 tools/tidy_project.py how-sim-card-works --final out/final.mp4 --delete

Keeps: the final video(s), recording/ (except preview*), publish/, clips/, every script, text and config file,
out/hook.mp4, out/main.mp4, out/endcard.mp4, and any folder this tool does not know.
Removes: frames, frames_*, stale, compare, review, work and backups, plus other videos in out/ and exports/.
"""
import argparse
import collections
import subprocess
import sys
from pathlib import Path

PROJECTS = Path(__file__).resolve().parent.parent / "projects"
TEXT = {".md", ".json", ".txt", ".srt", ".vtt", ".ass", ".csv", ".py", ".sh", ".mjs", ".js", ".ts", ".tsx",
        ".html", ".css", ".yaml", ".yml", ".toml"}
VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
DROP = {"frames", "stale", "compare", "review", "work"}
OUT_KEEP = {"out/hook.mp4", "out/main.mp4", "out/endcard.mp4"}


def plan(base, finals, keep):
    """Return the files to remove, as paths relative to the project."""
    remove = []
    for path in sorted(base.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        rel = path.relative_to(base).as_posix()
        top, ext = rel.split("/")[0], path.suffix.lower()
        if "/" not in rel or rel in finals or any(rel == k or rel.startswith(k + "/") for k in keep):
            continue
        if top == "backups":
            remove.append(rel)
        elif ext in TEXT:
            continue
        elif top in DROP or top.startswith("frames_"):
            remove.append(rel)
        elif ext in VIDEO and (
            (top == "recording" and path.name.startswith("preview"))
            or (top == "out" and rel not in OUT_KEEP)
            or top == "exports"
        ):
            remove.append(rel)
    return remove


def seconds(path):
    """Decode the whole file, so a truncated video fails here and not after the clean-up."""
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
                       check=True, capture_output=True)
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                              str(path)], check=True, capture_output=True, text=True).stdout
        return float(out)
    except (OSError, ValueError, subprocess.CalledProcessError):
        return 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="folder name inside projects/")
    ap.add_argument("--final", action="append", default=[], metavar="PATH",
                    help="published video, relative to the project; repeat for more than one")
    ap.add_argument("--keep", action="append", default=[], metavar="PATH", help="extra file or folder to keep")
    ap.add_argument("--delete", action="store_true", help="remove the files; without it this is a dry run")
    a = ap.parse_args()

    base = (PROJECTS / a.project).resolve()
    if base.parent != PROJECTS.resolve() or not base.is_dir():
        sys.exit(f"No such project: {a.project}")
    norm = lambda p: Path(p).as_posix().rstrip("/")
    finals, keep = {norm(p) for p in a.final}, {norm(p) for p in a.keep}

    for k in keep:
        if not (base / k).exists():
            sys.exit(f"--keep path not found: {k}")
    for f in finals:
        if not (base / f).is_file():
            sys.exit(f"--final file not found: {f}")
    if not finals:
        print("Candidates for --final (largest first):")
        vids = [p for d in ("out", "exports") for p in (base / d).rglob("*") if p.suffix.lower() in VIDEO]
        for p in sorted(vids, key=lambda p: -p.stat().st_size)[:10]:
            print(f"  {p.stat().st_size / 1e6:7.1f} MB  {p.relative_to(base).as_posix()}")
        if a.delete:
            sys.exit("Refusing to delete without --final.")

    remove = plan(base, finals, keep)
    size, count = collections.Counter(), collections.Counter()
    for rel in remove:
        top = rel.split("/")[0]
        size[top] += (base / rel).stat().st_size
        count[top] += 1
    print(f"{'Removing' if a.delete else 'Would remove'} from {a.project}:")
    for top, n in size.most_common():
        print(f"  {n / 1e6:7.1f} MB  {count[top]:4d} files  {top}/")
        if top in ("out", "exports", "recording"):
            for rel in remove:
                if rel.startswith(top + "/"):
                    print(f"              {rel}")
    print(f"  {sum(size.values()) / 1e6:7.1f} MB  total")

    if not a.delete:
        print("Dry run. Nothing was removed.")
        return
    if not any(p.is_file() for p in (base / "recording").glob("source.*")):
        sys.exit("Stopped: recording/source.* is missing, so work/ may hold the only take. Nothing was removed.")
    for f in finals:
        if seconds(base / f) < 1:
            sys.exit(f"Stopped: {f} does not play. Nothing was removed.")
    for rel in remove:
        (base / rel).unlink()
    for d in sorted((p for p in base.rglob("*") if p.is_dir() and not p.is_symlink()), reverse=True):
        if d.relative_to(base).parts[0] in DROP | {"backups"} or d.relative_to(base).parts[0].startswith("frames_"):
            if not any(d.iterdir()):
                d.rmdir()
    print("Removed.")


if __name__ == "__main__":
    main()
