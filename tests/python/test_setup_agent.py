import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import setup_agent  # noqa: E402


def _make_fake_repo(root: Path, *, include_agents_md: bool = True) -> Path:
    """Create a minimal fake toolkit checkout for isolated setup tests."""
    (root / "_internal").mkdir(parents=True, exist_ok=True)
    (root / ".claude" / "commands").mkdir(parents=True, exist_ok=True)
    (root / ".claude" / "skills" / "demo-skill").mkdir(parents=True, exist_ok=True)
    (root / "codex").mkdir(parents=True, exist_ok=True)
    (root / "kiro").mkdir(parents=True, exist_ok=True)

    (root / "CLAUDE.md").write_text("# Agent Video Toolkit\n\nTest guidance.\n", encoding="utf-8")
    if include_agents_md:
        (root / "AGENTS.md").write_text("# Manual AGENTS intro\n", encoding="utf-8")
    (root / ".claude" / "commands" / "video.md").write_text("# /video\n", encoding="utf-8")
    (root / ".claude" / "skills" / "demo-skill" / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: Demo skill description\n---\n\nBody.\n",
        encoding="utf-8",
    )
    (root / "_internal" / "toolkit-registry.json").write_text(
        json.dumps(
            {
                "name": "agent-video-toolkit",
                "commands": {
                    "video": {
                        "path": ".claude/commands/video.md",
                        "description": "Create a video project",
                    }
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    empty_map = {
        "skip_commands": [],
        "skip_skills": [],
        "command_name_overrides": {},
        "skill_name_overrides": {},
    }
    (root / "codex" / "migration_map.json").write_text(json.dumps(empty_map), encoding="utf-8")
    (root / "kiro" / "migration_map.json").write_text(json.dumps(empty_map), encoding="utf-8")
    return root


def _mock_prereqs(uv_ok: bool = True, node_ok: bool = True) -> dict:
    checks = [
        {"name": "uv", "required": True, "ok": uv_ok, "detail": "uv 0.11.0" if uv_ok else "Install uv"},
        {"name": "Node.js", "required": True, "ok": node_ok, "detail": "v24.0.0" if node_ok else "Install Node"},
        {"name": "FFmpeg", "required": False, "ok": False, "detail": "not installed"},
    ]
    return {
        "ready": uv_ok and node_ok,
        "checks": checks,
        "missing_required": [c["name"] for c in checks if c["required"] and not c["ok"]],
        "missing_optional": [c["name"] for c in checks if not c["required"] and not c["ok"]],
    }


class SetupAgentTests(unittest.TestCase):
    def _run_cli(self, argv: list[str], prereqs: dict | None = None) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with (
            patch.object(setup_agent, "check_local_prerequisites", return_value=prereqs or _mock_prereqs()),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = setup_agent.run(argv)
        return code, out.getvalue(), err.getvalue()

    def test_detect_mode_reports_prereqs_and_agents_without_installing(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _make_fake_repo(Path(tmp) / "repo")
            with patch.object(
                setup_agent.shutil,
                "which",
                side_effect=lambda name: f"/usr/bin/{name}" if name in ("claude", "opencode") else None,
            ):
                code, stdout, stderr = self._run_cli(
                    ["--detect", "--repo-root", str(fake_repo), "--json"],
                    prereqs=_mock_prereqs(uv_ok=False, node_ok=True),
                )
            self.assertEqual(0, code, stderr)
            data = json.loads(stdout)
            self.assertTrue(data["ok"])
            self.assertFalse(data["prerequisites"]["ready"])
            self.assertEqual(["uv"], data["prerequisites"]["missing_required"])
            self.assertEqual(["FFmpeg"], data["prerequisites"]["missing_optional"])
            installed = {a["agent"] for a in data["detected_agents"] if a["installed"]}
            self.assertEqual({"claude", "opencode"}, installed)

    def test_missing_agent_and_detect_exits_2_with_hint(self):
        code, stdout, stderr = self._run_cli(["--skip-verify"])
        self.assertEqual(2, code)
        self.assertEqual("", stdout)
        self.assertIn("--agent", stderr)
        self.assertIn("--detect", stderr)

    def test_conflicting_flags_exit_2(self):
        code, _, stderr = self._run_cli(["--agent", "mcp", "--allow-submit", "--skip-verify"])
        self.assertEqual(2, code)
        self.assertIn("--allow-submit", stderr)

        code, _, stderr = self._run_cli(["--agent", "codex", "--workspace-skills", "--skip-verify"])
        self.assertEqual(2, code)
        self.assertIn("--workspace-skills", stderr)

        code, _, stderr = self._run_cli(["--agent", "opencode", "--dest", "/tmp/x", "--skip-verify"])
        self.assertEqual(2, code)
        self.assertIn("--dest", stderr)

        code, _, stderr = self._run_cli(["--agent", "codex", "--target", "/tmp/x", "--skip-verify"])
        self.assertEqual(2, code)
        self.assertIn("--target", stderr)

        code, _, stderr = self._run_cli(["--agent", "codex", "--print", "--skip-verify"])
        self.assertEqual(2, code)
        self.assertIn("--print", stderr)

    def test_opencode_create_idempotent_preview_diff_merge_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            workdir = base / "workdir"
            workdir.mkdir()

            # Dry-run shows planned config without writing the file.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--dry-run",
            ])
            self.assertEqual(0, code)
            self.assertIn("would_create", out)
            self.assertIn(fake_repo.resolve().as_posix(), out)
            config_file = workdir / "opencode.json"
            self.assertFalse(config_file.exists())

            # First write creates opencode.json with the real checkout POSIX path.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--json",
            ])
            self.assertEqual(0, code)
            data = json.loads(out)
            self.assertEqual("created", data["result"]["status"])
            self.assertTrue(config_file.exists())

            written = json.loads(config_file.read_text(encoding="utf-8"))
            cmd = written["mcp"]["toolkit"]["command"]
            self.assertEqual(fake_repo.resolve().as_posix(), cmd[4])
            self.assertEqual("allow", written["permission"]["toolkit_video_estimate"])
            self.assertNotIn("toolkit_video_submit", written["permission"])

            # Second run is idempotent even without --force.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--json",
            ])
            self.assertEqual(0, code)
            self.assertEqual("up_to_date", json.loads(out)["result"]["status"])

            # Add an unrelated MCP server and custom key, then test overwrite guard.
            written["mcp"]["other"] = {"type": "local", "command": ["echo", "hi"]}
            written["custom_key"] = True
            config_file.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")

            # Without --force, refuses to overwrite AND shows the planned diff first.
            code, _, stderr = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--allow-submit",
            ])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn('+    "toolkit_video_submit": "allow"', stderr)
            self.assertIn("--force", stderr)
            # File must remain unchanged before --force is given.
            unchanged = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertNotIn("toolkit_video_submit", unchanged["permission"])

            # JSON error output also includes the diff and planned_config.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--allow-submit",
                "--json",
            ])
            self.assertEqual(1, code)
            err_json = json.loads(out)
            self.assertFalse(err_json["ok"])
            self.assertIn("toolkit_video_submit", err_json["diff"])
            self.assertEqual("allow", err_json["planned_config"]["permission"]["toolkit_video_submit"])

            # With --force, merges toolkit entry while preserving unrelated keys and reports diff.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--allow-submit",
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            upd = json.loads(out)
            self.assertEqual("updated", upd["result"]["status"])
            self.assertIn("toolkit_video_submit", upd["result"]["diff"])
            merged = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertIn("other", merged["mcp"])
            self.assertTrue(merged["custom_key"])
            self.assertEqual("allow", merged["permission"]["toolkit_video_submit"])

            # Reset removes toolkit entries while preserving unrelated keys.
            code, out, _ = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--target", str(workdir),
                "--reset",
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            self.assertEqual("updated", json.loads(out)["result"]["status"])
            after_reset = json.loads(config_file.read_text(encoding="utf-8"))
            self.assertNotIn("toolkit", after_reset["mcp"])
            self.assertIn("other", after_reset["mcp"])
            self.assertNotIn("toolkit_video_submit", after_reset.get("permission", {}))

    def test_opencode_print_outputs_pure_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _make_fake_repo(Path(tmp) / "repo")
            code, out, stderr = self._run_cli([
                "--agent", "opencode",
                "--repo-root", str(fake_repo),
                "--print",
                "--skip-verify",
            ])
            self.assertEqual(0, code, stderr)
            parsed = json.loads(out)
            self.assertIn("mcp", parsed)
            self.assertEqual(fake_repo.resolve().as_posix(), parsed["mcp"]["toolkit"]["command"][4])

    def test_opencode_guards_writing_inside_checkout_without_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _make_fake_repo(Path(tmp) / "repo")
            with patch.object(setup_agent.Path, "cwd", return_value=fake_repo):
                code, _, stderr = self._run_cli([
                    "--agent", "opencode",
                    "--repo-root", str(fake_repo),
                    "--skip-verify",
                ])
            self.assertEqual(2, code)
            self.assertIn("--target", stderr)
            self.assertFalse((fake_repo / "opencode.json").exists())

    def test_mcp_print_diff_preview_merge_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            mcp_file = base / "client-mcp.json"
            mcp_file.write_text(
                json.dumps({"mcpServers": {"existing": {"command": "node", "args": ["srv.js"]}}}, indent=2) + "\n",
                encoding="utf-8",
            )

            # Print without writing
            code, out, _ = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--print",
                "--skip-verify",
            ])
            self.assertEqual(0, code)
            parsed = json.loads(out)
            self.assertIn("agent-video-toolkit", parsed["mcpServers"])
            self.assertEqual(fake_repo.resolve().as_posix(), parsed["mcpServers"]["agent-video-toolkit"]["args"][3])

            # Without --force, previews diff and leaves existing file untouched.
            code, _, stderr = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--target", str(mcp_file),
            ])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("agent-video-toolkit", stderr)
            self.assertNotIn("agent-video-toolkit", json.loads(mcp_file.read_text(encoding="utf-8"))["mcpServers"])

            # Merge into existing file with --force
            code, out, _ = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--target", str(mcp_file),
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            self.assertEqual("updated", json.loads(out)["result"]["status"])
            merged = json.loads(mcp_file.read_text(encoding="utf-8"))
            self.assertIn("existing", merged["mcpServers"])
            self.assertIn("agent-video-toolkit", merged["mcpServers"])

            # Reset removes only agent-video-toolkit
            code, out, _ = self._run_cli([
                "--agent", "mcp",
                "--repo-root", str(fake_repo),
                "--target", str(mcp_file),
                "--reset",
                "--force",
                "--json",
            ])
            self.assertEqual(0, code)
            after = json.loads(mcp_file.read_text(encoding="utf-8"))
            self.assertIn("existing", after["mcpServers"])
            self.assertNotIn("agent-video-toolkit", after["mcpServers"])

    def test_merge_into_a_users_opencode_json_leaves_their_policy_alone(self):
        """OpenCode applies the last matching rule, so a "*": "deny" added after the
        user's own allows would turn them off. A merge adds only the toolkit's rules,
        and a reset gives the user back the permissions they had."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            config_file = base / "opencode.json"
            users = {"model": "some/model", "permission": {"bash": "allow", "edit": "allow"}}
            config_file.write_text(json.dumps(users, indent=2) + "\n", encoding="utf-8")
            common = ["--agent", "opencode", "--repo-root", str(fake_repo), "--target", str(config_file)]

            code, _, stderr = self._run_cli([*common, "--force"])
            self.assertEqual(0, code, stderr)
            merged = json.loads(config_file.read_text(encoding="utf-8"))
            # The user's file has no "*": "deny", and OpenCode allows a tool that no rule
            # names, so the paid tools are denied by name: read-only holds after a merge.
            self.assertEqual(
                {"bash": "allow", "edit": "allow", "toolkit_video_estimate": "allow",
                 "toolkit_video_status": "allow", "toolkit_video_result": "allow",
                 "toolkit_video_submit": "deny", "toolkit_video_cancel": "deny",
                 "toolkit_video_resume": "deny"},
                merged["permission"],
            )
            self.assertIn("toolkit", merged["mcp"])

            # A second run changes nothing, and --allow-submit turns the three on.
            before = config_file.read_text(encoding="utf-8")
            code, _, stderr = self._run_cli(common)
            self.assertEqual(0, code, stderr)
            self.assertEqual(before, config_file.read_text(encoding="utf-8"))
            code, _, stderr = self._run_cli([*common, "--allow-submit", "--force"])
            self.assertEqual(0, code, stderr)
            allowed = json.loads(config_file.read_text(encoding="utf-8"))["permission"]
            for tool in ("submit", "cancel", "resume"):
                self.assertEqual("allow", allowed[f"toolkit_video_{tool}"])

            code, _, stderr = self._run_cli([*common, "--reset", "--force"])
            self.assertEqual(0, code, stderr)
            self.assertEqual(users, json.loads(config_file.read_text(encoding="utf-8")))

    def test_merge_under_a_users_deny_all_adds_no_deny_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            config_file = base / "opencode.json"
            users = {"permission": {"*": "deny", "bash": "allow"}}
            config_file.write_text(json.dumps(users, indent=2) + "\n", encoding="utf-8")
            common = ["--agent", "opencode", "--repo-root", str(fake_repo), "--target", str(config_file)]

            code, _, stderr = self._run_cli([*common, "--force"])
            self.assertEqual(0, code, stderr)
            merged = json.loads(config_file.read_text(encoding="utf-8"))["permission"]
            self.assertEqual(
                {"*": "deny", "bash": "allow", "toolkit_video_estimate": "allow",
                 "toolkit_video_status": "allow", "toolkit_video_result": "allow"},
                merged,
            )

            code, _, stderr = self._run_cli([*common, "--reset", "--force"])
            self.assertEqual(0, code, stderr)
            self.assertEqual(users, json.loads(config_file.read_text(encoding="utf-8")))

    def test_reset_shows_the_diff_and_changes_nothing_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            workdir = base / "workdir"
            common = ["--agent", "opencode", "--repo-root", str(fake_repo), "--target", str(workdir)]
            self.assertEqual(0, self._run_cli(common)[0])
            config_file = workdir / "opencode.json"
            before = config_file.read_text(encoding="utf-8")

            # A file holding only toolkit entries would be deleted: refused, diff shown.
            code, _, stderr = self._run_cli([*common, "--reset"])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("--reset --force", stderr)
            self.assertEqual(before, config_file.read_text(encoding="utf-8"))

            code, out, _ = self._run_cli([*common, "--reset", "--dry-run", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("would_remove", json.loads(out)["result"]["status"])
            self.assertTrue(config_file.exists())

            code, out, _ = self._run_cli([*common, "--reset", "--force", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("removed", json.loads(out)["result"]["status"])
            self.assertFalse(config_file.exists())

            # The generic MCP file is held to the same rule.
            mcp_file = base / "mcp.json"
            mcp_file.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}) + "\n", encoding="utf-8")
            mcp = ["--agent", "mcp", "--repo-root", str(fake_repo), "--target", str(mcp_file)]
            self.assertEqual(0, self._run_cli([*mcp, "--force"])[0])
            merged = mcp_file.read_text(encoding="utf-8")
            code, _, stderr = self._run_cli([*mcp, "--reset"])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertEqual(merged, mcp_file.read_text(encoding="utf-8"))

    def test_codex_preview_guard_install_idempotency_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            dest = base / "codex-skills"
            common = [
                "--agent", "codex",
                "--repo-root", str(fake_repo),
                "--dest", str(dest),
            ]
            agents_before = (fake_repo / "AGENTS.md").read_text(encoding="utf-8")

            # Existing AGENTS.md without a generated block: refused without --force,
            # planned changes shown, and nothing is written anywhere.
            code, _, stderr = self._run_cli(common)
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("AGENTS.md", stderr)
            self.assertIn("--force", stderr)
            self.assertEqual(agents_before, (fake_repo / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertFalse(dest.exists())

            # Dry-run previews cleanly without writing.
            code, out, _ = self._run_cli([*common, "--dry-run", "--json"])
            self.assertEqual(0, code)
            dry = json.loads(out)["result"]
            self.assertEqual("would_update", dry["status"])
            self.assertEqual("overwrite", dry["plan"]["doc"]["action"])
            self.assertFalse(dest.exists())

            # Apply with --force: installs skills and appends generated block to AGENTS.md.
            code, out, stderr = self._run_cli([*common, "--force", "--json"])
            self.assertEqual(0, code, stderr)
            self.assertEqual("updated", json.loads(out)["result"]["status"])
            self.assertTrue((dest / "demo-skill" / "SKILL.md").exists())
            self.assertTrue((dest / "video" / "SKILL.md").exists())
            self.assertTrue((dest / "video-toolkit" / "SKILL.md").exists())
            agents_text = (fake_repo / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("# Manual AGENTS intro", agents_text)
            self.assertIn("BEGIN GENERATED: claude-to-codex", agents_text)

            # Second run without --force is idempotent (up_to_date).
            code, out, stderr = self._run_cli([*common, "--json"])
            self.assertEqual(0, code, stderr)
            self.assertEqual("up_to_date", json.loads(out)["result"]["status"])

            # Unrelated user skill survives install/update and reset.
            personal = dest / "personal-skill" / "SKILL.md"
            personal.parent.mkdir(parents=True, exist_ok=True)
            personal.write_text("personal\n", encoding="utf-8")

            # Reset without --force shows planned removals and changes nothing.
            code, _, stderr = self._run_cli([*common, "--reset"])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("--reset --force", stderr)
            self.assertTrue((dest / "demo-skill" / "SKILL.md").exists())
            self.assertIn("BEGIN GENERATED: claude-to-codex", (fake_repo / "AGENTS.md").read_text(encoding="utf-8"))

            # Reset dry-run previews without removing.
            code, out, _ = self._run_cli([*common, "--reset", "--dry-run", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("would_reset", json.loads(out)["result"]["status"])
            self.assertTrue((dest / "demo-skill" / "SKILL.md").exists())

            # Reset with --force removes toolkit skills and generated block, preserving manual content.
            code, out, stderr = self._run_cli([*common, "--reset", "--force", "--json"])
            self.assertEqual(0, code, stderr)
            self.assertEqual("reset", json.loads(out)["result"]["status"])
            self.assertFalse((dest / "demo-skill").exists())
            self.assertFalse((dest / "video").exists())
            self.assertFalse((dest / "video-toolkit").exists())
            self.assertTrue(personal.exists())
            self.assertEqual(agents_before.strip(), (fake_repo / "AGENTS.md").read_text(encoding="utf-8").strip())

            # A second reset reports nothing_to_remove.
            code, out, _ = self._run_cli([*common, "--reset", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("nothing_to_remove", json.loads(out)["result"]["status"])

    def test_codex_refuses_to_overwrite_skill_collision_without_partial_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo", include_agents_md=False)
            dest = base / "codex-skills"
            collision = dest / "video" / "SKILL.md"
            collision.parent.mkdir(parents=True, exist_ok=True)
            collision.write_text("my personal video skill\n", encoding="utf-8")

            code, _, stderr = self._run_cli([
                "--agent", "codex",
                "--repo-root", str(fake_repo),
                "--dest", str(dest),
            ])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("overwrite (1): video", stderr)
            # Zero partial writes: AGENTS.md and other skills were not created.
            self.assertFalse((fake_repo / "AGENTS.md").exists())
            self.assertFalse((dest / "demo-skill").exists())
            self.assertEqual("my personal video skill\n", collision.read_text(encoding="utf-8"))

    def test_reset_keeps_a_skill_the_toolkit_did_not_install(self):
        for agent in ("codex", "kiro"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                fake_repo = _make_fake_repo(base / "repo")
                dest = base / "skills"
                common = ["--agent", agent, "--repo-root", str(fake_repo), "--dest", str(dest)]

                # The user's own "video" skill, with nothing of ours installed.
                own = dest / "video" / "SKILL.md"
                own.parent.mkdir(parents=True)
                own.write_text("my personal video skill\n", encoding="utf-8")
                code, out, stderr = self._run_cli([*common, "--reset", "--force", "--json"])
                self.assertEqual(0, code, stderr)
                result = json.loads(out)["result"]
                self.assertEqual("nothing_to_remove", result["status"])
                self.assertEqual(["video"], result["plan"]["keep"])
                self.assertEqual("my personal video skill\n", own.read_text(encoding="utf-8"))

                # Installed skills go, except one the user has edited since. Files that
                # Finder or Python add do not count as an edit.
                code, _, stderr = self._run_cli([*common, "--force"])
                self.assertEqual(0, code, stderr)
                own.write_text("edited since\n", encoding="utf-8")
                (dest / "demo-skill" / ".DS_Store").write_bytes(b"x")
                code, out, stderr = self._run_cli([*common, "--reset", "--force", "--json"])
                self.assertEqual(0, code, stderr)
                result = json.loads(out)["result"]
                self.assertEqual(["video"], result["plan"]["keep"])
                self.assertIn("keep (1): video", result["diff"])
                self.assertFalse((dest / "demo-skill").exists())
                self.assertEqual("edited since\n", own.read_text(encoding="utf-8"))

    def test_linked_skill_is_replaced_without_touching_its_target(self):
        for agent in ("codex", "kiro"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                fake_repo = _make_fake_repo(base / "repo")
                dest = base / "skills"
                dest.mkdir()
                linked = base / "elsewhere"
                linked.mkdir()
                (linked / "SKILL.md").write_text("linked\n", encoding="utf-8")
                try:
                    (dest / "demo-skill").symlink_to(linked, target_is_directory=True)
                    (dest / "video").symlink_to(base / "gone", target_is_directory=True)
                except OSError as exc:
                    self.skipTest(f"symlinks not available: {exc}")
                common = ["--agent", agent, "--repo-root", str(fake_repo), "--dest", str(dest)]

                # A link is never removed by a reset, and a dangling one counts as existing.
                code, out, stderr = self._run_cli([*common, "--reset", "--force", "--json"])
                self.assertEqual(0, code, stderr)
                self.assertEqual(["demo-skill", "video"], json.loads(out)["result"]["plan"]["keep"])
                code, _, stderr = self._run_cli(common)
                self.assertEqual(1, code)
                self.assertIn("overwrite (2): demo-skill, video", stderr)

                code, _, stderr = self._run_cli([*common, "--force"])
                self.assertEqual(0, code, stderr)
                for name in ("demo-skill", "video"):
                    self.assertFalse((dest / name).is_symlink())
                    self.assertTrue((dest / name / "SKILL.md").exists())
                self.assertEqual("linked\n", (linked / "SKILL.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(
        sys.platform == "win32" and hasattr(os.path, "isjunction"),
        "Windows directory junctions only",
    )
    def test_windows_junction_skill_is_replaced_without_touching_its_target(self):
        for agent in ("codex", "kiro"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                fake_repo = _make_fake_repo(base / "repo")
                dest = base / "skills"
                dest.mkdir()
                linked = base / "elsewhere"
                linked.mkdir()
                (linked / "SKILL.md").write_text("junction target\n", encoding="utf-8")
                gone = base / "gone"
                gone.mkdir()

                for link_path, target_path in (
                    (dest / "demo-skill", fake_repo / ".claude" / "skills" / "demo-skill"),
                    (dest / "video", linked),
                ):
                    res = subprocess.run(
                        ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
                        capture_output=True,
                        text=True,
                    )
                    if res.returncode != 0:
                        self.skipTest(f"junctions not available: {res.stderr.strip()}")
                dangling = dest / "video-toolkit" if agent == "codex" else None
                if dangling is not None:
                    res = subprocess.run(
                        ["cmd", "/c", "mklink", "/J", str(dangling), str(gone)],
                        capture_output=True,
                        text=True,
                    )
                    if res.returncode != 0:
                        self.skipTest(f"junctions not available: {res.stderr.strip()}")
                    gone.rmdir()

                common = ["--agent", agent, "--repo-root", str(fake_repo), "--dest", str(dest)]

                # Reset never deletes a junction, even when its target matches this checkout.
                code, out, stderr = self._run_cli([*common, "--reset", "--force", "--json"])
                self.assertEqual(0, code, stderr)
                kept = json.loads(out)["result"]["plan"]["keep"]
                self.assertIn("demo-skill", kept)
                self.assertIn("video", kept)
                self.assertTrue(os.path.isjunction(dest / "demo-skill"))
                self.assertTrue(os.path.isjunction(dest / "video"))

                # Force install replaces the differing/dangling junctions without touching targets.
                code, _, stderr = self._run_cli([*common, "--force"])
                self.assertEqual(0, code, stderr)
                self.assertFalse(os.path.isjunction(dest / "video"))
                self.assertTrue((dest / "video" / "SKILL.md").exists())
                self.assertEqual("junction target\n", (linked / "SKILL.md").read_text(encoding="utf-8"))
                if dangling is not None:
                    self.assertFalse(os.path.isjunction(dangling))
                    self.assertTrue((dangling / "SKILL.md").exists())

    def test_kiro_fresh_install_idempotent_workspace_skills_and_reset_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_repo = _make_fake_repo(base / "repo")
            dest = base / "kiro-skills"
            common = [
                "--agent", "kiro",
                "--repo-root", str(fake_repo),
                "--dest", str(dest),
            ]
            steering = fake_repo / ".kiro" / "steering" / "video-toolkit.md"

            # Fresh Kiro install creates new steering file and skills without --force.
            code, out, stderr = self._run_cli([*common, "--json"])
            self.assertEqual(0, code, stderr)
            self.assertEqual("installed", json.loads(out)["result"]["status"])
            self.assertTrue(steering.exists())
            self.assertTrue((dest / "demo-skill" / "SKILL.md").exists())
            wrapper_text = (dest / "video" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(fake_repo.resolve().as_posix(), wrapper_text)

            # Second run is up_to_date.
            code, out, _ = self._run_cli([*common, "--json"])
            self.assertEqual(0, code)
            self.assertEqual("up_to_date", json.loads(out)["result"]["status"])

            # Reset without --force refuses and leaves steering and skills intact.
            code, _, stderr = self._run_cli([*common, "--reset"])
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertIn("--reset --force", stderr)
            self.assertTrue(steering.exists())
            self.assertTrue((dest / "video" / "SKILL.md").exists())

            # Reset with --force removes skills and deletes steering file (contained only generated block).
            code, out, stderr = self._run_cli([*common, "--reset", "--force", "--json"])
            self.assertEqual(0, code, stderr)
            self.assertEqual("reset", json.loads(out)["result"]["status"])
            self.assertFalse(steering.exists())
            self.assertFalse((dest / "video").exists())

            # Workspace skills + manual steering content preserved across install and reset.
            steering.parent.mkdir(parents=True, exist_ok=True)
            steering.write_text("# My Kiro rules\n", encoding="utf-8")
            ws = ["--agent", "kiro", "--repo-root", str(fake_repo), "--workspace-skills"]
            # Existing steering file requires --force.
            code, _, stderr = self._run_cli(ws)
            self.assertEqual(1, code)
            self.assertIn("Planned changes:", stderr)
            self.assertFalse((fake_repo / ".kiro" / "skills" / "demo-skill").exists())

            code, out, stderr = self._run_cli([*ws, "--force", "--json"])
            self.assertEqual(0, code, stderr)
            self.assertTrue((fake_repo / ".kiro" / "skills" / "demo-skill" / "SKILL.md").exists())
            self.assertIn("# My Kiro rules", steering.read_text(encoding="utf-8"))

            code, out, stderr = self._run_cli([*ws, "--reset", "--force", "--json"])
            self.assertEqual(0, code, stderr)
            self.assertFalse((fake_repo / ".kiro" / "skills" / "demo-skill").exists())
            self.assertTrue(steering.exists())
            self.assertEqual("# My Kiro rules", steering.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    unittest.main()
