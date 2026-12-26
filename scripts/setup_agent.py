#!/usr/bin/env python3
"""Unified agent setup CLI for agent-video-toolkit.

Configures Codex, Kiro CLI, OpenCode and stdio MCP clients using the real local
checkout path on macOS, Linux and Windows, and reports local prerequisite
status without installing software on the user's behalf.

Existing files and directories are never modified or deleted without first
showing the planned changes and receiving --force.

Examples:
  uv run scripts/setup_agent.py --detect
  uv run scripts/setup_agent.py --agent codex --dry-run
  uv run scripts/setup_agent.py --agent codex --force
  uv run scripts/setup_agent.py --agent kiro --force
  uv run scripts/setup_agent.py --agent opencode --target ../my-video-workdir
  uv run scripts/setup_agent.py --agent opencode --print
  uv run scripts/setup_agent.py --agent mcp
  uv run scripts/setup_agent.py --agent mcp --target ~/.cursor/mcp.json --force
  uv run scripts/setup_agent.py --agent codex --reset --force
"""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_TOOLS_DIR = SCRIPTS_DIR.parent / "tools"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(REPO_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_TOOLS_DIR))

from _migrate_common import (  # noqa: E402
    contains_generated_block,
    copy_tree,
    ensure_clean_dir,
    find_repo_root,
    load_mapping,
    remove_dir,
    remove_generated_block,
    replace_generated_block,
    write_text,
)
import migrate_to_codex  # noqa: E402
import migrate_to_kiro  # noqa: E402
import verify_setup  # noqa: E402

try:
    from win_encoding import ensure_utf8_output  # noqa: E402
except ImportError:
    def ensure_utf8_output() -> None:
        pass


SUPPORTED_AGENTS = ("codex", "kiro", "opencode", "mcp")

AGENT_BINARIES = (
    ("claude", "claude", "Claude Code"),
    ("codex", "codex", "Codex CLI"),
    ("kiro", "kiro-cli", "Kiro CLI"),
    ("opencode", "opencode", "OpenCode"),
)

OPENCODE_BASE_PERMISSIONS: dict[str, str] = {
    "*": "deny",
    "read": "allow",
    "external_directory": "deny",
}

OPENCODE_READONLY_TOOLS = (
    "video_estimate",
    "video_status",
    "video_result",
)

OPENCODE_SUBMIT_TOOLS = (
    "video_submit",
    "video_cancel",
    "video_resume",
)

USAGE_EXAMPLES = """\
Examples:
  uv run scripts/setup_agent.py --detect
  uv run scripts/setup_agent.py --agent codex --dry-run
  uv run scripts/setup_agent.py --agent codex --force
  uv run scripts/setup_agent.py --agent kiro --force
  uv run scripts/setup_agent.py --agent kiro --workspace-skills --force
  uv run scripts/setup_agent.py --agent opencode --target ../video-workdir
  uv run scripts/setup_agent.py --agent opencode --target ../video-workdir --dry-run
  uv run scripts/setup_agent.py --agent opencode --print
  uv run scripts/setup_agent.py --agent mcp
  uv run scripts/setup_agent.py --agent mcp --target /path/to/mcp.json --force
  uv run scripts/setup_agent.py --agent codex --reset --force
"""


class SetupError(Exception):
    """Expected operational or usage failure with an explicit exit code."""

    def __init__(
        self,
        message: str,
        exit_code: int = 1,
        hint: str | None = None,
        preview: str | None = None,
        planned_config: dict[str, Any] | None = None,
        plan: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code
        self.hint = hint
        self.preview = preview
        self.planned_config = planned_config
        self.plan = plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="setup_agent.py",
        description="Configure Codex, Kiro, OpenCode or MCP clients for agent-video-toolkit and check prerequisites.",
        epilog=USAGE_EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--agent",
        choices=SUPPORTED_AGENTS,
        default=None,
        help="Agent or client to configure (codex, kiro, opencode, mcp).",
    )
    parser.add_argument(
        "--detect",
        action="store_true",
        help="Detect installed coding agents and report local prerequisites without changing files.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Toolkit repository root. Auto-detected by default.",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=None,
        help="Target directory or JSON file for opencode (opencode.json) or mcp config.",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=None,
        help="For codex or kiro: override destination skills directory.",
    )
    parser.add_argument(
        "--map-file",
        type=Path,
        default=None,
        help="For codex or kiro: optional migration map override file.",
    )
    parser.add_argument(
        "--workspace-skills",
        action="store_true",
        help="For kiro: install skills to .kiro/skills inside the repo instead of ~/.kiro/skills.",
    )
    parser.add_argument(
        "--allow-submit",
        action="store_true",
        help="For opencode: also allow submit, cancel and resume MCP tools (read-only by default).",
    )
    parser.add_argument(
        "--server-name",
        default=None,
        help="MCP server key name (default: 'toolkit' for opencode, 'agent-video-toolkit' for mcp).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Apply changes to existing files or skills (an update/overwrite, or with --reset a removal) after previewing.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned changes or diff without writing or removing files.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Remove toolkit-installed skills, generated blocks, or MCP config entries (shows planned changes; --force applies).",
    )
    parser.add_argument(
        "--print",
        dest="print_only",
        action="store_true",
        help="For opencode or mcp: print the generated JSON config to stdout without writing a file.",
    )
    parser.add_argument(
        "--skip-verify",
        action="store_true",
        help="Skip local prerequisite checks.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a structured JSON summary to stdout.",
    )
    return parser


def check_local_prerequisites() -> dict[str, Any]:
    """Report Node, uv, git, Python, FFmpeg and local Python environment status."""
    base_checks = verify_setup.check_prerequisites()
    checks: list[dict[str, Any]] = []

    uv_ok, uv_ver = verify_setup.check_command(["uv", "--version"])
    checks.append({
        "name": "uv",
        "required": True,
        "ok": uv_ok,
        "detail": uv_ver if uv_ok else "Install from https://docs.astral.sh/uv/",
    })

    git_ok, git_ver = verify_setup.check_command(["git", "--version"])
    checks.append({
        "name": "git",
        "required": False,
        "ok": git_ok,
        "detail": git_ver if git_ok else "Install from https://git-scm.com/",
    })

    existing_names = {c["name"] for c in checks}
    for item in base_checks:
        if item["name"] not in existing_names:
            checks.append(item)

    ready = all(c["ok"] for c in checks if c.get("required"))
    missing_required = [c["name"] for c in checks if c.get("required") and not c["ok"]]
    missing_optional = [c["name"] for c in checks if not c.get("required") and not c["ok"]]
    return {
        "ready": ready,
        "checks": checks,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
    }


def detect_installed_agents() -> list[dict[str, Any]]:
    """Detect coding agent CLIs available on PATH."""
    detected: list[dict[str, Any]] = []
    for agent_id, binary, label in AGENT_BINARIES:
        path = shutil.which(binary)
        detected.append({
            "agent": agent_id,
            "binary": binary,
            "label": label,
            "installed": path is not None,
            "path": path,
        })
    return detected


def build_mcp_command(repo_root: Path) -> list[str]:
    """Return the uv command argv that runs the toolkit MCP server."""
    return [
        "uv",
        "run",
        "--locked",
        "--directory",
        repo_root.resolve().as_posix(),
        "--extra",
        "mcp",
        "tools/video_mcp.py",
    ]


def build_opencode_config(
    repo_root: Path,
    server_name: str = "toolkit",
    allow_submit: bool = False,
) -> dict[str, Any]:
    """Build an opencode.json document matching docs/opencode.md."""
    permissions = dict(OPENCODE_BASE_PERMISSIONS)
    for tool in OPENCODE_READONLY_TOOLS:
        permissions[f"{server_name}_{tool}"] = "allow"
    if allow_submit:
        for tool in OPENCODE_SUBMIT_TOOLS:
            permissions[f"{server_name}_{tool}"] = "allow"

    return {
        "mcp": {
            server_name: {
                "type": "local",
                "command": build_mcp_command(repo_root),
            }
        },
        "permission": permissions,
    }


def build_generic_mcp_config(
    repo_root: Path,
    server_name: str = "agent-video-toolkit",
) -> dict[str, Any]:
    """Build a standard mcpServers JSON document for stdio MCP clients."""
    cmd = build_mcp_command(repo_root)
    return {
        "mcpServers": {
            server_name: {
                "command": cmd[0],
                "args": cmd[1:],
            }
        }
    }


def resolve_opencode_path(target: Path | None, repo_root: Path) -> Path:
    """Resolve the target opencode.json file path, guarding the toolkit checkout."""
    if target is None:
        cwd = Path.cwd().resolve()
        if cwd == repo_root.resolve():
            raise SetupError(
                "Pass --target <workdir> so opencode.json is created outside the toolkit checkout, "
                "or pass --print to inspect the JSON.",
                exit_code=2,
                hint="uv run scripts/setup_agent.py --agent opencode --target ../video-workdir",
            )
        return cwd / "opencode.json"

    resolved = target.expanduser().resolve()
    if resolved.suffix.lower() == ".json":
        return resolved
    return resolved / "opencode.json"


def _format_json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2) + "\n"


def _unified_diff(path: Path, before_text: str, after_text: str) -> str:
    lines = difflib.unified_diff(
        before_text.splitlines(keepends=True),
        after_text.splitlines(keepends=True),
        fromfile=f"{path} (current)",
        tofile=f"{path} (planned)",
    )
    return "".join(lines).rstrip("\n")


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _read_json_object(path: Path) -> tuple[str, dict[str, Any]]:
    raw_text = path.read_text(encoding="utf-8")
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SetupError(
            f"Existing JSON file is not valid JSON: {path} ({exc})",
            exit_code=1,
        ) from exc
    if not isinstance(parsed, dict):
        raise SetupError(
            f"Existing JSON file must contain a top-level object: {path}",
            exit_code=1,
        )
    return raw_text, parsed


def _collect_tree_files(root: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for item in sorted(root.rglob("*")):
        # Finder and Python leave these behind; they don't make a skill the user's own.
        if item.name == ".DS_Store" or "__pycache__" in item.parts:
            continue
        if item.is_file():
            rel = item.relative_to(root).as_posix()
            files[rel] = item.read_bytes()
    return files


def _dir_matches_source(dest_dir: Path, src_dir: Path) -> bool:
    if not dest_dir.is_dir():
        return False
    return _collect_tree_files(dest_dir) == _collect_tree_files(src_dir)


def _dir_matches_single_file(dest_dir: Path, filename: str, expected_text: str) -> bool:
    if not dest_dir.is_dir():
        return False
    files = _collect_tree_files(dest_dir)
    if list(files.keys()) != [filename]:
        return False
    try:
        return (dest_dir / filename).read_text(encoding="utf-8") == expected_text
    except UnicodeDecodeError:
        return False


def _skill_state(target: Path, source: Path | str) -> str:
    """Compare a skill folder with what this checkout installs (a folder to copy, or
    the text of a generated SKILL.md): "missing", "match" or "differs"."""
    if not os.path.lexists(target):
        return "missing"
    if isinstance(source, Path):
        same = _dir_matches_source(target, source)
    else:
        same = _dir_matches_single_file(target, "SKILL.md", source)
    return "match" if same else "differs"


def _is_link_or_junction(target: Path) -> bool:
    if target.is_symlink():
        return True
    isjunction = getattr(os.path, "isjunction", None)
    return bool(isjunction and isjunction(target))


def _clear_skill_target(target: Path) -> None:
    """Make way for a skill. A link or Windows junction is unlinked, so its target is untouched."""
    if _is_link_or_junction(target) or target.is_file():
        target.unlink()
    elif target.exists():
        remove_dir(target, dry_run=False)


def _plan_managed_doc_install(
    doc_path: Path,
    new_block: str,
    begin_marker: str,
    end_marker: str,
    label: str,
) -> dict[str, Any]:
    if not doc_path.exists():
        after_text = f"{new_block}\n"
        line_count = len(after_text.splitlines())
        return {
            "path": doc_path,
            "action": "create",
            "after_text": after_text,
            "summary": f"{doc_path} (create: {label}, +{line_count} lines)",
        }

    existing = doc_path.read_text(encoding="utf-8")
    if contains_generated_block(existing, begin_marker, end_marker):
        after_text = replace_generated_block(existing, new_block, begin_marker, end_marker)
        if existing == after_text:
            return {
                "path": doc_path,
                "action": "up_to_date",
                "after_text": after_text,
                "summary": f"{doc_path} (up_to_date)",
            }
        delta = len(after_text.splitlines()) - len(existing.splitlines())
        sign = "+" if delta >= 0 else ""
        return {
            "path": doc_path,
            "action": "overwrite",
            "after_text": after_text,
            "summary": f"{doc_path} (update generated {label}, {sign}{delta} lines; manual content preserved)",
        }

    base = existing.rstrip()
    after_text = f"{base}\n\n{new_block}\n" if base else f"{new_block}\n"
    added = len(after_text.splitlines()) - len(existing.splitlines())
    return {
        "path": doc_path,
        "action": "overwrite",
        "after_text": after_text,
        "summary": f"{doc_path} (append generated {label}, +{added} lines; manual content preserved)",
    }


def _plan_managed_doc_reset(
    doc_path: Path,
    begin_marker: str,
    end_marker: str,
    label: str,
    *,
    delete_if_empty: bool,
) -> dict[str, Any]:
    if not doc_path.exists():
        return {
            "path": doc_path,
            "action": "missing",
            "after_text": None,
            "summary": f"{doc_path} (missing)",
        }

    existing = doc_path.read_text(encoding="utf-8")
    if not contains_generated_block(existing, begin_marker, end_marker):
        return {
            "path": doc_path,
            "action": "no_generated_block",
            "after_text": existing,
            "summary": f"{doc_path} (no generated block; untouched)",
        }

    after_text = remove_generated_block(existing, begin_marker, end_marker)
    removed = len(existing.splitlines()) - len(after_text.splitlines())
    if delete_if_empty and not after_text:
        return {
            "path": doc_path,
            "action": "delete",
            "after_text": None,
            "summary": f"{doc_path} (delete: contained only generated {label})",
        }
    return {
        "path": doc_path,
        "action": "update",
        "after_text": after_text,
        "summary": f"{doc_path} (remove generated {label}, -{removed} lines; manual content preserved)",
    }


def _format_skill_install_preview(
    *,
    dest_root: Path,
    doc_plan: dict[str, Any],
    create_names: list[str],
    overwrite_names: list[str],
    up_to_date_names: list[str],
) -> str:
    lines = [
        f"dest: {dest_root}",
        f"doc: {doc_plan['summary']}",
    ]
    if overwrite_names:
        lines.append(f"overwrite ({len(overwrite_names)}): {', '.join(overwrite_names)}")
    if create_names:
        lines.append(f"create ({len(create_names)}): {', '.join(create_names)}")
    if up_to_date_names:
        lines.append(f"up_to_date ({len(up_to_date_names)}): {', '.join(up_to_date_names)}")
    return "\n".join(lines)


def _format_skill_reset_preview(
    *,
    dest_root: Path,
    doc_plan: dict[str, Any],
    remove_names: list[str],
    keep_names: list[str],
) -> str:
    lines = [
        f"dest: {dest_root}",
        f"doc: {doc_plan['summary']}",
    ]
    if remove_names:
        lines.append(f"remove ({len(remove_names)}): {', '.join(remove_names)}")
    if keep_names:
        lines.append(
            f"keep ({len(keep_names)}): {', '.join(keep_names)} "
            "(not what this checkout installs: your own, edited, or from another toolkit version; "
            "delete by hand if you don't want them)"
        )
    return "\n".join(lines)


def _run_skill_agent_install(
    *,
    agent: str,
    dest_root: Path,
    doc_field: str,
    doc_plan: dict[str, Any],
    copied_skills: list[tuple[str, Path]],
    generated_skills: list[tuple[str, str]],
    skills_count: int,
    commands_count: int,
    force: bool,
    dry_run: bool,
    next_steps: list[str],
) -> dict[str, Any]:
    create_names: list[str] = []
    overwrite_names: list[str] = []
    up_to_date_names: list[str] = []
    copied_actions: list[tuple[str, Path, str]] = []
    generated_actions: list[tuple[str, str, str]] = []

    for name, src_dir in copied_skills:
        state = _skill_state(dest_root / name, src_dir)
        if state == "missing":
            action = "create"
            create_names.append(name)
        elif state == "match":
            action = "up_to_date"
            up_to_date_names.append(name)
        else:
            action = "overwrite"
            overwrite_names.append(name)
        copied_actions.append((name, src_dir, action))

    for name, content in generated_skills:
        state = _skill_state(dest_root / name, content)
        if state == "missing":
            action = "create"
            create_names.append(name)
        elif state == "match":
            action = "up_to_date"
            up_to_date_names.append(name)
        else:
            action = "overwrite"
            overwrite_names.append(name)
        generated_actions.append((name, content, action))

    doc_action = doc_plan["action"]
    plan_obj: dict[str, Any] = {
        "dest": str(dest_root),
        "doc": {
            "path": str(doc_plan["path"]),
            "action": doc_action,
            "summary": doc_plan["summary"],
        },
        "create": sorted(create_names),
        "overwrite": sorted(overwrite_names),
        "up_to_date": sorted(up_to_date_names),
    }

    if doc_action == "up_to_date" and not create_names and not overwrite_names:
        return {
            "agent": agent,
            "action": "install",
            "dry_run": dry_run,
            "status": "up_to_date",
            "dest": str(dest_root),
            doc_field: str(doc_plan["path"]),
            "skills_count": skills_count,
            "commands_count": commands_count,
            "plan": plan_obj,
        }

    preview = _format_skill_install_preview(
        dest_root=dest_root,
        doc_plan=doc_plan,
        create_names=sorted(create_names),
        overwrite_names=sorted(overwrite_names),
        up_to_date_names=sorted(up_to_date_names),
    )

    has_existing_changes = doc_action == "overwrite" or bool(overwrite_names)

    if dry_run:
        return {
            "agent": agent,
            "action": "install",
            "dry_run": True,
            "status": "would_update" if has_existing_changes else "would_install",
            "dest": str(dest_root),
            doc_field: str(doc_plan["path"]),
            "skills_count": skills_count,
            "commands_count": commands_count,
            "diff": preview,
            "plan": plan_obj,
        }

    if has_existing_changes and not force:
        reasons: list[str] = []
        if doc_action == "overwrite":
            reasons.append(str(doc_plan["path"]))
        if overwrite_names:
            reasons.append(f"{len(overwrite_names)} existing skill(s) in {dest_root}")
        raise SetupError(
            f"Refusing to modify existing files without --force: {', '.join(reasons)}.",
            exit_code=1,
            hint=f"Review the planned changes above, then re-run with --agent {agent} --force.",
            preview=preview,
            plan=plan_obj,
        )

    if doc_action in ("create", "overwrite"):
        _atomic_write_text(doc_plan["path"], doc_plan["after_text"])

    if create_names or overwrite_names:
        dest_root.mkdir(parents=True, exist_ok=True)
        for name, src_dir, action in copied_actions:
            if action == "up_to_date":
                continue
            _clear_skill_target(dest_root / name)
            copy_tree(src_dir, dest_root / name, force=False, dry_run=False)
        for name, content, action in generated_actions:
            if action == "up_to_date":
                continue
            target = dest_root / name
            _clear_skill_target(target)
            ensure_clean_dir(target, force=False, dry_run=False)
            write_text(target / "SKILL.md", content, dry_run=False)

    return {
        "agent": agent,
        "action": "install",
        "dry_run": False,
        "status": "updated" if has_existing_changes else "installed",
        "dest": str(dest_root),
        doc_field: str(doc_plan["path"]),
        "skills_count": skills_count,
        "commands_count": commands_count,
        "diff": preview,
        "plan": plan_obj,
        "next_steps": next_steps,
    }


def _run_skill_agent_reset(
    *,
    agent: str,
    dest_root: Path,
    doc_field: str,
    doc_plan: dict[str, Any],
    toolkit_skills: list[tuple[str, Path | str]],
    skills_count: int,
    commands_count: int,
    force: bool,
    dry_run: bool,
) -> dict[str, Any]:
    # Names like "video" and "design" are common, so a name is not proof that a skill is
    # ours. Only a folder that still holds what this checkout installs is removed.
    existing_dirs: list[str] = []
    kept_names: list[str] = []
    for name, source in sorted(toolkit_skills, key=lambda item: item[0]):
        target = dest_root / name
        state = _skill_state(target, source)
        if state == "missing":
            continue
        if state == "match" and not _is_link_or_junction(target):
            existing_dirs.append(name)
        else:
            kept_names.append(name)
    doc_changes = doc_plan["action"] in ("update", "delete")

    plan_obj: dict[str, Any] = {
        "dest": str(dest_root),
        "doc": {
            "path": str(doc_plan["path"]),
            "action": doc_plan["action"],
            "summary": doc_plan["summary"],
        },
        "remove": existing_dirs,
        "keep": kept_names,
    }
    preview = _format_skill_reset_preview(
        dest_root=dest_root,
        doc_plan=doc_plan,
        remove_names=existing_dirs,
        keep_names=kept_names,
    )

    if not existing_dirs and not doc_changes:
        return {
            **({"diff": preview} if kept_names else {}),
            "agent": agent,
            "action": "reset",
            "dry_run": dry_run,
            "status": "nothing_to_remove",
            "dest": str(dest_root),
            doc_field: str(doc_plan["path"]),
            "skills_count": skills_count,
            "commands_count": commands_count,
            "plan": plan_obj,
        }

    if dry_run:
        return {
            "agent": agent,
            "action": "reset",
            "dry_run": True,
            "status": "would_reset",
            "dest": str(dest_root),
            doc_field: str(doc_plan["path"]),
            "skills_count": skills_count,
            "commands_count": commands_count,
            "diff": preview,
            "plan": plan_obj,
        }

    if not force:
        raise SetupError(
            f"Resetting {agent} would remove or update toolkit files.",
            exit_code=1,
            hint=f"Review the planned changes above, then re-run with --agent {agent} --reset --force.",
            preview=preview,
            plan=plan_obj,
        )

    for name in existing_dirs:
        remove_dir(dest_root / name, dry_run=False)

    if doc_plan["action"] == "delete":
        doc_plan["path"].unlink()
    elif doc_plan["action"] == "update":
        _atomic_write_text(doc_plan["path"], doc_plan["after_text"])

    return {
        "agent": agent,
        "action": "reset",
        "dry_run": False,
        "status": "reset",
        "dest": str(dest_root),
        doc_field: str(doc_plan["path"]),
        "skills_count": skills_count,
        "commands_count": commands_count,
        "diff": preview,
        "plan": plan_obj,
    }


def setup_codex(
    repo_root: Path,
    *,
    dest_root: Path | None,
    map_file: Path | None,
    force: bool,
    dry_run: bool,
    reset: bool,
) -> dict[str, Any]:
    resolved_map = map_file or (repo_root / "codex" / "migration_map.json")
    try:
        mapping = load_mapping(resolved_map)
    except SystemExit as exc:
        raise SetupError(str(exc), exit_code=1) from exc

    registry = migrate_to_codex.load_registry(repo_root)
    toolkit_name = registry.get("name") or repo_root.name
    commands = migrate_to_codex.load_command_specs(repo_root, registry, mapping)
    skills = migrate_to_codex.load_skill_specs(repo_root, mapping)
    dest = (
        dest_root.expanduser().resolve()
        if dest_root is not None
        else (Path.home() / ".codex" / "skills").expanduser().resolve()
    )
    agents_path = repo_root / "AGENTS.md"

    skill_names = [s.name for s in skills]
    command_names = [c.name for c in commands]
    copied_skills = [(s.name, s.path) for s in skills]
    generated_skills = [
        (
            c.name,
            migrate_to_codex.command_wrapper_content(repo_root, c, skill_names, toolkit_name),
        )
        for c in commands
    ]
    generated_skills.append((
        "video-toolkit",
        migrate_to_codex.overview_skill_content(repo_root, command_names, skill_names, toolkit_name),
    ))

    if reset:
        doc_plan = _plan_managed_doc_reset(
            agents_path,
            migrate_to_codex.GENERATED_AGENTS_BEGIN,
            migrate_to_codex.GENERATED_AGENTS_END,
            "Codex block",
            delete_if_empty=False,
        )
        return _run_skill_agent_reset(
            agent="codex",
            dest_root=dest,
            doc_field="agents_file",
            doc_plan=doc_plan,
            toolkit_skills=[*copied_skills, *generated_skills],
            skills_count=len(skills),
            commands_count=len(commands),
            force=force,
            dry_run=dry_run,
        )

    doc_plan = _plan_managed_doc_install(
        agents_path,
        migrate_to_codex.build_agents_block(repo_root),
        migrate_to_codex.GENERATED_AGENTS_BEGIN,
        migrate_to_codex.GENERATED_AGENTS_END,
        "Codex block from CLAUDE.md",
    )
    return _run_skill_agent_install(
        agent="codex",
        dest_root=dest,
        doc_field="agents_file",
        doc_plan=doc_plan,
        copied_skills=copied_skills,
        generated_skills=generated_skills,
        skills_count=len(skills),
        commands_count=len(commands),
        force=force,
        dry_run=dry_run,
        next_steps=[
            f"Start Codex in {repo_root}",
            "Re-run `uv run scripts/setup_agent.py --agent codex --force` after CLAUDE.md changes.",
        ],
    )


def setup_kiro(
    repo_root: Path,
    *,
    dest_root: Path | None,
    map_file: Path | None,
    workspace_skills: bool,
    force: bool,
    dry_run: bool,
    reset: bool,
) -> dict[str, Any]:
    default_map = repo_root / "kiro" / "migration_map.json"
    resolved_map = map_file or (default_map if default_map.exists() else None)
    try:
        mapping = load_mapping(resolved_map)
    except SystemExit as exc:
        raise SetupError(str(exc), exit_code=1) from exc

    registry = migrate_to_kiro.load_registry(repo_root)
    toolkit_name = registry.get("name") or repo_root.name
    commands = migrate_to_kiro.load_command_specs(repo_root, registry, mapping)
    skills = migrate_to_kiro.load_skill_specs(repo_root, mapping)
    if dest_root is not None:
        dest = dest_root.expanduser().resolve()
    elif workspace_skills:
        dest = (repo_root / ".kiro" / "skills").resolve()
    else:
        dest = (Path.home() / ".kiro" / "skills").expanduser().resolve()
    steering_path = repo_root / ".kiro" / "steering" / migrate_to_kiro.STEERING_FILE_NAME

    skill_names = [s.name for s in skills]
    copied_skills = [(s.name, s.path) for s in skills]
    generated_skills = [
        (
            c.name,
            migrate_to_kiro.command_wrapper_content(repo_root, c, skill_names, toolkit_name),
        )
        for c in commands
    ]

    if reset:
        doc_plan = _plan_managed_doc_reset(
            steering_path,
            migrate_to_kiro.GENERATED_STEERING_BEGIN,
            migrate_to_kiro.GENERATED_STEERING_END,
            "Kiro steering block",
            delete_if_empty=True,
        )
        return _run_skill_agent_reset(
            agent="kiro",
            dest_root=dest,
            doc_field="steering_file",
            doc_plan=doc_plan,
            toolkit_skills=[*copied_skills, *generated_skills],
            skills_count=len(skills),
            commands_count=len(commands),
            force=force,
            dry_run=dry_run,
        )

    doc_plan = _plan_managed_doc_install(
        steering_path,
        migrate_to_kiro.build_steering_block(repo_root),
        migrate_to_kiro.GENERATED_STEERING_BEGIN,
        migrate_to_kiro.GENERATED_STEERING_END,
        "Kiro steering block from CLAUDE.md",
    )
    return _run_skill_agent_install(
        agent="kiro",
        dest_root=dest,
        doc_field="steering_file",
        doc_plan=doc_plan,
        copied_skills=copied_skills,
        generated_skills=generated_skills,
        skills_count=len(skills),
        commands_count=len(commands),
        force=force,
        dry_run=dry_run,
        next_steps=[
            "Run `kiro-cli chat` (from the toolkit root to load steering, or anywhere for global skills).",
            "Re-run `uv run scripts/setup_agent.py --agent kiro --force` after CLAUDE.md changes.",
        ],
    )


def _merge_opencode_config(
    existing: dict[str, Any],
    desired: dict[str, Any],
    server_name: str,
    allow_submit: bool,
) -> dict[str, Any]:
    merged = copy.deepcopy(existing)

    mcp = merged.get("mcp")
    if mcp is None:
        mcp = {}
    elif not isinstance(mcp, dict):
        raise SetupError("Existing opencode.json has a non-object 'mcp' field.", exit_code=1)
    mcp[server_name] = copy.deepcopy(desired["mcp"][server_name])
    merged["mcp"] = mcp

    permission = merged.get("permission")
    if permission is None:
        permission = {}
    elif not isinstance(permission, dict):
        raise SetupError("Existing opencode.json has a non-object 'permission' field.", exit_code=1)
    # Only the toolkit's own tool rules go into a file the user already has. The base
    # rules ("*": "deny" and the rest) would change their policy for every tool, and
    # OpenCode applies the last matching rule, so a deny added after their allows wins.
    for key, value in desired["permission"].items():
        if key not in OPENCODE_BASE_PERMISSIONS:
            permission[key] = value
    if not allow_submit:
        # OpenCode allows a tool that no rule names. Under the user's own "*": "deny"
        # leaving the paid tools out is enough; without it they get an explicit deny,
        # so read-only holds in a merged file too. A reset takes these rules out again.
        denied_by_default = permission.get("*") == "deny"
        for tool in OPENCODE_SUBMIT_TOOLS:
            if denied_by_default:
                permission.pop(f"{server_name}_{tool}", None)
            else:
                permission[f"{server_name}_{tool}"] = "deny"
    merged["permission"] = permission
    return merged


def _reset_opencode_config(
    existing: dict[str, Any],
    server_name: str,
) -> tuple[dict[str, Any] | None, bool]:
    """Remove the toolkit entry from opencode.json. Returns (remaining_or_None, changed)."""
    updated = copy.deepcopy(existing)
    changed = False

    mcp = updated.get("mcp")
    if isinstance(mcp, dict) and server_name in mcp:
        del mcp[server_name]
        changed = True
        if not mcp:
            del updated["mcp"]

    permission = updated.get("permission")
    if isinstance(permission, dict):
        prefix = f"{server_name}_video_"
        for key in list(permission.keys()):
            if key.startswith(prefix):
                del permission[key]
                changed = True
        if changed and permission == OPENCODE_BASE_PERMISSIONS and "mcp" not in updated:
            del updated["permission"]
        elif not permission:
            del updated["permission"]

    if not updated:
        return None, changed
    return updated, changed


def _merge_generic_mcp_config(
    existing: dict[str, Any],
    desired: dict[str, Any],
    server_name: str,
) -> dict[str, Any]:
    merged = copy.deepcopy(existing)
    servers = merged.get("mcpServers")
    if servers is None:
        servers = {}
    elif not isinstance(servers, dict):
        raise SetupError("Existing MCP config has a non-object 'mcpServers' field.", exit_code=1)
    servers[server_name] = copy.deepcopy(desired["mcpServers"][server_name])
    merged["mcpServers"] = servers
    return merged


def _reset_generic_mcp_config(
    existing: dict[str, Any],
    server_name: str,
) -> tuple[dict[str, Any] | None, bool]:
    updated = copy.deepcopy(existing)
    changed = False
    servers = updated.get("mcpServers")
    if isinstance(servers, dict) and server_name in servers:
        del servers[server_name]
        changed = True
        if not servers:
            del updated["mcpServers"]
    if not updated:
        return None, changed
    return updated, changed


def _write_or_preview_config(
    *,
    agent: str,
    config_path: Path,
    desired: dict[str, Any],
    merge_fn,
    force: bool,
    dry_run: bool,
    server_name: str,
    next_steps: list[str] | None = None,
) -> dict[str, Any]:
    diff_text: str | None = None

    if config_path.exists():
        existing_text, existing = _read_json_object(config_path)
        merged = merge_fn(existing, desired)
        if merged == existing:
            return {
                "agent": agent,
                "action": "install",
                "dry_run": dry_run,
                "status": "up_to_date",
                "path": str(config_path),
                "server_name": server_name,
                "config": merged,
            }
        planned_text = _format_json(merged)
        diff_text = _unified_diff(config_path, existing_text, planned_text)
        if not force and not dry_run:
            raise SetupError(
                f"{config_path} already exists and differs from the generated toolkit config.",
                exit_code=1,
                hint=f"Review the planned changes above, then re-run with --force to write {config_path}.",
                preview=diff_text,
                planned_config=merged,
            )
        final_config = merged
        status = "would_update" if dry_run else "updated"
    else:
        final_config = desired
        planned_text = _format_json(final_config)
        status = "would_create" if dry_run else "created"

    if not dry_run:
        _atomic_write_text(config_path, planned_text)

    result: dict[str, Any] = {
        "agent": agent,
        "action": "install",
        "dry_run": dry_run,
        "status": status,
        "path": str(config_path),
        "server_name": server_name,
        "config": final_config,
    }
    if diff_text is not None:
        result["diff"] = diff_text
    if next_steps:
        result["next_steps"] = next_steps
    return result


def _reset_or_preview_config(
    *,
    agent: str,
    config_path: Path,
    reset_fn,
    force: bool,
    dry_run: bool,
    server_name: str,
) -> dict[str, Any]:
    """Remove the toolkit entries, held to the same rule as a write: show the diff,
    and change or delete the file only with --force."""
    result: dict[str, Any] = {
        "agent": agent,
        "action": "reset",
        "dry_run": dry_run,
        "path": str(config_path),
        "server_name": server_name,
    }
    if not config_path.exists():
        return {**result, "status": "missing"}
    existing_text, existing = _read_json_object(config_path)
    remaining, changed = reset_fn(existing)
    if not changed:
        return {**result, "status": "nothing_to_remove"}
    after_text = "" if remaining is None else _format_json(remaining)
    diff_text = _unified_diff(config_path, existing_text, after_text)
    if not force and not dry_run:
        what = "delete" if remaining is None else "change"
        raise SetupError(
            f"Removing the toolkit entries would {what} {config_path}.",
            exit_code=1,
            hint=f"Review the planned changes above, then re-run with --reset --force to {what} {config_path}.",
            preview=diff_text,
        )
    if not dry_run:
        if remaining is None:
            config_path.unlink()
        else:
            _atomic_write_text(config_path, after_text)
    if dry_run:
        status = "would_remove" if remaining is None else "would_update"
    else:
        status = "removed" if remaining is None else "updated"
    return {**result, "status": status, "diff": diff_text}


def setup_opencode(
    repo_root: Path,
    *,
    target: Path | None,
    server_name: str,
    allow_submit: bool,
    force: bool,
    dry_run: bool,
    reset: bool,
    print_only: bool,
) -> dict[str, Any]:
    desired = build_opencode_config(
        repo_root=repo_root,
        server_name=server_name,
        allow_submit=allow_submit,
    )

    if print_only:
        return {
            "agent": "opencode",
            "action": "print",
            "dry_run": dry_run,
            "status": "printed",
            "server_name": server_name,
            "config": desired,
        }

    config_path = resolve_opencode_path(target, repo_root)

    if reset:
        return _reset_or_preview_config(
            agent="opencode",
            config_path=config_path,
            reset_fn=lambda existing: _reset_opencode_config(existing, server_name),
            force=force,
            dry_run=dry_run,
            server_name=server_name,
        )

    return _write_or_preview_config(
        agent="opencode",
        config_path=config_path,
        desired=desired,
        merge_fn=lambda existing, target_cfg: _merge_opencode_config(
            existing, target_cfg, server_name, allow_submit
        ),
        force=force,
        dry_run=dry_run,
        server_name=server_name,
        next_steps=[
            f"Run `opencode mcp list` from {config_path.parent}",
            f"Confirm `{server_name}` is connected, then ask OpenCode to estimate a video job spec.",
        ],
    )


def setup_mcp(
    repo_root: Path,
    *,
    target: Path | None,
    server_name: str,
    force: bool,
    dry_run: bool,
    reset: bool,
    print_only: bool,
) -> dict[str, Any]:
    desired = build_generic_mcp_config(repo_root=repo_root, server_name=server_name)

    if print_only or (target is None and not reset):
        return {
            "agent": "mcp",
            "action": "print",
            "dry_run": dry_run,
            "status": "printed",
            "server_name": server_name,
            "config": desired,
        }

    if target is None:
        raise SetupError(
            "--reset with --agent mcp requires --target <path-to-mcp-config.json>.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent mcp --target ~/.cursor/mcp.json --reset --force",
        )

    config_path = target.expanduser().resolve()
    if config_path.is_dir():
        config_path = config_path / "mcp.json"

    if reset:
        return _reset_or_preview_config(
            agent="mcp",
            config_path=config_path,
            reset_fn=lambda existing: _reset_generic_mcp_config(existing, server_name),
            force=force,
            dry_run=dry_run,
            server_name=server_name,
        )

    return _write_or_preview_config(
        agent="mcp",
        config_path=config_path,
        desired=desired,
        merge_fn=lambda existing, target_cfg: _merge_generic_mcp_config(
            existing, target_cfg, server_name
        ),
        force=force,
        dry_run=dry_run,
        server_name=server_name,
    )


def validate_args(args: argparse.Namespace) -> None:
    if not args.detect and args.agent is None:
        raise SetupError(
            "Specify --agent <codex|kiro|opencode|mcp> or --detect.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --detect",
        )

    if args.workspace_skills and args.agent != "kiro":
        raise SetupError(
            "--workspace-skills only applies to --agent kiro.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent kiro --workspace-skills --force",
        )

    if args.dest is not None and args.agent not in ("codex", "kiro"):
        raise SetupError(
            "--dest only applies to --agent codex or --agent kiro.",
            exit_code=2,
            hint="Use --target for --agent opencode or --agent mcp.",
        )

    if args.map_file is not None and args.agent not in ("codex", "kiro"):
        raise SetupError(
            "--map-file only applies to --agent codex or --agent kiro.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent codex --map-file codex/migration_map.json --dry-run",
        )

    if args.target is not None and args.agent not in ("opencode", "mcp"):
        raise SetupError(
            "--target only applies to --agent opencode or --agent mcp.",
            exit_code=2,
            hint="Use --dest to override the skills directory for --agent codex or --agent kiro.",
        )

    if args.server_name is not None and args.agent not in ("opencode", "mcp"):
        raise SetupError(
            "--server-name only applies to --agent opencode or --agent mcp.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent mcp --server-name video-toolkit",
        )

    if args.allow_submit and args.agent != "opencode":
        raise SetupError(
            "--allow-submit only applies to --agent opencode.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent opencode --target ../workdir --allow-submit",
        )

    if args.print_only and args.agent not in ("opencode", "mcp"):
        raise SetupError(
            "--print only applies to --agent opencode or --agent mcp.",
            exit_code=2,
            hint="uv run scripts/setup_agent.py --agent mcp --print",
        )


def format_human_report(payload: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"repo_root: {payload['repo_root']}")

    if "prerequisites" in payload:
        prereqs = payload["prerequisites"]
        lines.append("")
        lines.append("Prerequisites:")
        for item in prereqs["checks"]:
            mark = "[x]" if item["ok"] else "[ ]"
            req = " (required)" if item.get("required") else ""
            lines.append(f"  {mark} {item['name']}{req}: {item['detail']}")

    if "detected_agents" in payload:
        lines.append("")
        lines.append("Detected agent CLIs:")
        for item in payload["detected_agents"]:
            mark = "[x]" if item["installed"] else "[ ]"
            detail = item["path"] if item["installed"] else "not on PATH"
            lines.append(f"  {mark} {item['label']} ({item['binary']}): {detail}")

    result = payload.get("result")
    if result:
        agent = result["agent"]
        lines.append("")
        lines.append(f"Agent setup ({agent}): {result['status']}")
        if "dest" in result:
            lines.append(f"  dest: {result['dest']}")
        if "path" in result:
            lines.append(f"  config: {result['path']}")
        if "agents_file" in result:
            lines.append(f"  agents_file: {result['agents_file']}")
        if "steering_file" in result:
            lines.append(f"  steering_file: {result['steering_file']}")
        if "skills_count" in result:
            lines.append(f"  skills: {result['skills_count']}")
        if "commands_count" in result:
            lines.append(f"  commands: {result['commands_count']}")
        if result.get("diff"):
            lines.append("")
            lines.append("Changes:")
            lines.append(result["diff"])
        elif (result.get("action") == "print" or result.get("status") == "would_create") and "config" in result:
            lines.append("")
            lines.append(json.dumps(result["config"], indent=2))
        if result.get("next_steps"):
            lines.append("")
            lines.append("Next steps:")
            for step in result["next_steps"]:
                lines.append(f"  - {step}")

    return "\n".join(lines)


def run(argv: list[str] | None = None) -> int:
    ensure_utf8_output()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        validate_args(args)
        try:
            repo_root = find_repo_root(args.repo_root)
        except SystemExit as exc:
            raise SetupError(str(exc), exit_code=1) from exc

        payload: dict[str, Any] = {
            "ok": True,
            "repo_root": str(repo_root),
        }

        if not args.skip_verify:
            payload["prerequisites"] = check_local_prerequisites()

        if args.detect:
            payload["detected_agents"] = detect_installed_agents()

        if args.agent == "codex":
            payload["result"] = setup_codex(
                repo_root,
                dest_root=args.dest,
                map_file=args.map_file,
                force=args.force,
                dry_run=args.dry_run,
                reset=args.reset,
            )
        elif args.agent == "kiro":
            payload["result"] = setup_kiro(
                repo_root,
                dest_root=args.dest,
                map_file=args.map_file,
                workspace_skills=args.workspace_skills,
                force=args.force,
                dry_run=args.dry_run,
                reset=args.reset,
            )
        elif args.agent == "opencode":
            payload["result"] = setup_opencode(
                repo_root,
                target=args.target,
                server_name=args.server_name or "toolkit",
                allow_submit=args.allow_submit,
                force=args.force,
                dry_run=args.dry_run,
                reset=args.reset,
                print_only=args.print_only,
            )
        elif args.agent == "mcp":
            payload["result"] = setup_mcp(
                repo_root,
                target=args.target,
                server_name=args.server_name or "agent-video-toolkit",
                force=args.force,
                dry_run=args.dry_run,
                reset=args.reset,
                print_only=args.print_only,
            )

        if args.json:
            print(json.dumps(payload, indent=2))
        elif args.print_only and payload.get("result", {}).get("config") is not None:
            print(json.dumps(payload["result"]["config"], indent=2))
        else:
            print(format_human_report(payload))
        return 0

    except SetupError as exc:
        if args.json:
            err_obj: dict[str, Any] = {
                "ok": False,
                "error": exc.message,
                "exit_code": exc.exit_code,
            }
            if exc.preview:
                err_obj["diff"] = exc.preview
            if exc.planned_config is not None:
                err_obj["planned_config"] = exc.planned_config
            if exc.plan is not None:
                err_obj["plan"] = exc.plan
            if exc.hint:
                err_obj["hint"] = exc.hint
            print(json.dumps(err_obj, indent=2))
        else:
            print(f"Error: {exc.message}", file=sys.stderr)
            if exc.preview:
                print("\nPlanned changes:", file=sys.stderr)
                print(exc.preview, file=sys.stderr)
            if exc.hint:
                print(f"\n  {exc.hint}", file=sys.stderr)
        return exc.exit_code


def main() -> int:
    return run()


if __name__ == "__main__":
    sys.exit(main())
