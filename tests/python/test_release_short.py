"""A release Short drafted from a range of commits (tools/release_short.py)."""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("release_short", ROOT / "tools" / "release_short.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)


def item(subject, author="Ann Team", **more):
    kind, text = rs.parse_subject(subject)
    it = {"sha": hashlib.sha1(subject.encode()).hexdigest(), "author": author, "subject": subject, "type": kind, "text": text,
          "commands": rs.commands_in(text), "bot": rs.is_bot(author), "outside": author != "Ann Team" and not rs.is_bot(author)}
    it.update(more)
    if "login" in it and "no_name" not in it:
        it.setdefault("name", author)          # the profile's public name; a profile without one has only the handle
    return it


class Subjects(unittest.TestCase):
    def test_a_type_is_read_in_either_style(self):
        self.assertEqual(rs.parse_subject("FEAT: cut.py takes --srt"), ("FEAT", "cut.py takes --srt"))
        self.assertEqual(rs.parse_subject("fix(captions): keep a cue up"), ("FIX", "keep a cue up"))
        self.assertEqual(rs.parse_subject("Sync upstream skills"), ("", "Sync upstream skills"))

    def test_a_word_before_a_colon_that_is_no_type_stays_in_the_text(self):
        self.assertEqual(rs.parse_subject("Lecture: a heading that continues"), ("", "Lecture: a heading that continues"))

    def test_commands_and_a_flag_in_brackets(self):
        self.assertEqual(rs.commands_in("cutdown.py burns subtitles into a cut-down (--subtitles video.srt)"),
                         ["cutdown.py", "cutdown.py --subtitles video.srt"])
        self.assertEqual(rs.commands_in("captions.py --cue-style reading cuts subtitles for a player"), ["captions.py --cue-style"])
        self.assertEqual(rs.commands_in("modal_setup.py --all no longer asks"), ["modal_setup.py --all"])
        self.assertEqual(rs.commands_in("ideogram4.py --model 4.6 and --edit image.png"), ["ideogram4.py --model 4.6"])
        self.assertEqual(rs.parse_subject("ADD: a thing"), ("", "a thing"))
        self.assertEqual(rs.parse_subject('Revert "feat: a thing"')[0], "REVERT")
        self.assertEqual(rs.commands_in("A lecture can open seated by the fire"), [])

    def test_a_command_keeps_its_case_when_spoken(self):
        self.assertEqual(rs.spoken("cutdown.py burns subtitles (--subtitles a.srt)"), "cutdown.py burns subtitles.")
        self.assertEqual(rs.spoken("a lecture can open seated"), "A lecture can open seated.")


class Order(unittest.TestCase):
    def setUp(self):
        self.items = [
            item("DOCS: how to record a clone"),
            item("FEAT: stats.py reports search terms", pr=7),
            item("FEAT: cut.py burns subtitles (--subtitles a.srt)", author="Pat Guest", pr=5, login="pat"),
            item("FIX: cut.py merges windows", author="Pat Guest", pr=6, login="pat"),
            item("FEAT: cut.py sets a mark (--logo m.png)", author="Pat Guest", pr=4, login="pat"),
            item("DEPS: bump things", author="dependabot[bot]"),
            item("FIX: short takes your own MP3s", author="Yu Guest", pr=3, login="yu"),
        ]

    def test_each_contributor_leads_once_and_docs_and_bots_are_left_out(self):
        order = rs.headline_order(self.items, None)
        self.assertEqual([it.get("pr") for it in order[:2]], [5, 3])
        self.assertNotIn("DOCS", [it["type"] for it in order])
        self.assertFalse(any(it["bot"] for it in order))

    def test_a_pick_goes_first_by_pull_request_or_hash(self):
        self.assertEqual(rs.headline_order(self.items, "7")[0]["pr"], 7)
        self.assertEqual(rs.headline_order(self.items, "#4")[0]["pr"], 4)
        sha = self.items[1]["sha"]
        self.assertEqual(rs.headline_order(self.items, sha[:8])[0]["sha"], sha)
        with self.assertRaises(SystemExit):
            rs.headline_order(self.items, "999")

    def test_contributors_are_the_people_outside_the_team(self):
        people = rs.contributors(self.items)
        self.assertEqual([p["login"] for p in people], ["pat", "yu"])
        self.assertEqual(people[0]["prs"], [4, 5, 6])
        self.assertEqual(people[0]["made"], ["cut.py burns subtitles", "cut.py sets a mark"])
        self.assertEqual(people[1]["made"], ["short takes your own MP3s"])  # a fix is what they made when it is all they made

    def test_team_is_guessed_as_the_author_with_most_commits(self):
        team, guessed = rs.pick_team(self.items, [])
        self.assertTrue(guessed)
        self.assertEqual(team, {"pat guest"} | {"pat"})
        team, guessed = rs.pick_team(self.items, ["@Ann"])
        self.assertEqual((team, guessed), ({"ann"}, False))

    def test_script_counts_only_spoken_words_and_credits_name_pull_requests(self):
        order = rs.headline_order(self.items, None)
        people = rs.contributors(self.items)
        script, words = rs.script_md("1.2", order, people, None)
        self.assertIn("what's new in 1.2?", script)
        self.assertIn("Thank you Pat Guest and Yu Guest.", script)
        self.assertLess(words, 80)
        credits = rs.credits_md("1.2", people, None)
        self.assertIn("- **Pat Guest** (@pat): cut.py burns subtitles; cut.py sets a mark (#4, #5, #6).", credits)


    def test_a_profile_with_no_public_name_is_credited_by_handle(self):
        people = rs.contributors([item("FIX: short takes your own MP3s", "yu guest", login="yu-ops", pr=3, no_name=True)])
        self.assertEqual((people[0]["name"], people[0]["login"]), ("yu-ops", "yu-ops"))

class PullRequests(unittest.TestCase):
    def test_a_commit_finds_its_pull_request_by_hash_then_by_first_line(self):
        items = [{"sha": "a" * 40, "author": "Pat Guest", "subject": "FEAT: one"},
                 {"sha": "b" * 40, "author": "Ann Team", "subject": "FEAT: two, squashed"},
                 {"sha": "c" * 40, "author": "Pat Guest", "subject": "FIX: carried by a maintainer's pull request"},
                 {"sha": "d" * 40, "author": "Ann Team", "subject": "FEAT: no pull request"}]
        prs = [
            {"number": 1, "title": "One", "author": {"login": "pat", "name": "Pat Guest"}, "mergeCommit": {"oid": "f" * 40},
             "commits": {"nodes": [{"commit": {"oid": "a" * 40, "messageHeadline": "FEAT: one", "author": {"user": {"login": "pat"}}}}]}},
            {"number": 2, "title": "FEAT: two, squashed", "author": {"login": "ann"}, "mergeCommit": {"oid": "e" * 40}, "commits": {"nodes": []}},
            {"number": 3, "title": "Land a fork's fix", "author": {"login": "ann", "name": "Ann Team"}, "mergeCommit": None,
             "commits": {"nodes": [{"commit": {"oid": "9" * 40, "messageHeadline": "FIX: carried by a maintainer's pull request", "author": {"user": {"login": "pat"}}}}]}},
        ]
        rs.attach_prs(items, prs)
        self.assertEqual([(it.get("pr"), it.get("login")) for it in items], [(1, "pat"), (2, "ann"), (3, "pat"), (None, None)])
        self.assertEqual(items[0]["name"], "Pat Guest")
        self.assertNotIn("name", items[2])  # the pull request's author is not the commit's


class RealRepository(unittest.TestCase):
    """The whole tool on a repository made here, with git alone."""

    def git(self, repo, *args, author="Ann Team"):
        env = {"GIT_AUTHOR_NAME": author, "GIT_AUTHOR_EMAIL": "a@example.com", "GIT_COMMITTER_NAME": author, "GIT_COMMITTER_EMAIL": "a@example.com",
               "GIT_CONFIG_GLOBAL": str(Path(repo) / "none"), "GIT_CONFIG_NOSYSTEM": "1"}
        import os
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env={**os.environ, **env})

    def test_draft_from_a_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            self.git(repo, "init", "-q", "-b", "main")
            for i, (subject, author) in enumerate([("first", "Ann Team"), ("FEAT: old.py does a thing", "Ann Team"),
                                                   ("FEAT: stats.py reports terms", "Ann Team"), ("FIX: stats.py reads Zoë's name", "Ann Team"),
                                                   ("FEAT: cut.py burns subtitles (--subtitles a.srt)", "Pat Guest")]):
                (repo / f"f{i}.txt").write_text(subject, encoding="utf-8")
                self.git(repo, "add", "-A")
                self.git(repo, "commit", "-q", "-m", subject, author=author)
                if i == 1:
                    self.git(repo, "tag", "v1.0.0")
            out = Path(tmp) / "out dir"
            run = subprocess.run([sys.executable, str(ROOT / "tools" / "release_short.py"), "--repo", str(repo), "--from", "v1.0.0",
                                  "--version", "1.1", "--out", str(out)], capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr.decode("utf-8", "replace"))
            data = json.loads((out / "release.json").read_text(encoding="utf-8"))
            self.assertEqual(len(data["items"]), 3)
            self.assertFalse(data["github"])
            self.assertEqual(data["team"], ["ann team"])
            self.assertEqual(data["headline"]["text"], "cut.py burns subtitles (--subtitles a.srt)")
            self.assertEqual([c["name"] for c in data["contributors"]], ["Pat Guest"])
            self.assertEqual(data["capture"][0], {"for": data["headline"]["sha"][:7], "command": "cut.py --subtitles a.srt"})
            self.assertEqual([c["command"] for c in data["capture"]], ["cut.py --subtitles a.srt", "stats.py"])  # no bare cut.py
            self.assertIn("Zoë", json.dumps(data, ensure_ascii=False))
            notes = (out / "highlights.md").read_text(encoding="utf-8")
            self.assertLess(notes.index("(SHORT_URL)"), notes.index("- **"))          # the Short's link leads
            self.assertIn("- **cut.py burns subtitles (--subtitles a.srt).** By Pat Guest.", notes)
            self.assertIn("## Contributors", notes)
            self.assertTrue(notes.rstrip().endswith("## All commits"))
            self.assertIn("Thank you Pat Guest.", (out / "SCRIPT.md").read_text(encoding="utf-8"))
            self.assertIn("**Pat Guest**", (out / "credits.md").read_text(encoding="utf-8"))

    def test_an_empty_range_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.git(tmp, "init", "-q", "-b", "main")
            (Path(tmp) / "a").write_text("a")
            self.git(tmp, "add", "-A")
            self.git(tmp, "commit", "-q", "-m", "first")
            run = subprocess.run([sys.executable, str(ROOT / "tools" / "release_short.py"), "--repo", tmp, "--from", "HEAD"], capture_output=True)
            self.assertEqual(run.returncode, 1)
            self.assertIn(b"no commits", run.stderr)


if __name__ == "__main__":
    unittest.main()
