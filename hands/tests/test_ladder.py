"""hands/ladder: the autonomy ladder Teeny reads, and the fence proposal it
may file (docs/roadmap.md, G3; docs/governance.md, "How a fence changes").

A dry run produces an issue body that names the fence, the evidence and the
risk; a proposal for a fence the charter doesn't name is refused; one a week
at most; live, it opens one issue on Teeny's own repository and labels it
`fence-proposal`. GitHub is a stand-in."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "hands" / "lib"))
sys.path.insert(0, str(REPO / "bin" / "lib"))

import playbook  # noqa: E402
from teeny_hands import hand  # noqa: E402
from teeny_hands.gh import client  # noqa: E402
from teeny_hands.ladder import cli  # noqa: E402

PROPOSAL = {
    "fence": "browser-deny",
    "title": "let the browser read one forum the deny list blocks",
    "ask": "take the forum's host off the browser's deny list",
    "evidence": "three browse tasks this week stopped at a link to it (L3.browser_week 4/7)",
    "would_do": "read the threads where agent builders compare tools",
    "risk": "a docs page could carry injected instructions; the operator task stays read-only and its notes are data",
}


class FakeGitHub:
    def __init__(self):
        self.opened: list[tuple] = []
        self.calls: list[tuple] = []

    def open_issue(self, owner, name, title, body):
        self.opened.append((owner, name, title, body))
        return {"number": 41, "html_url": f"https://github.com/{owner}/{name}/issues/41"}

    def call(self, method, path, query=(), body=None):
        self.calls.append((method, path, body))
        return [{"name": "fence-proposal"}]


class LadderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for part in ("evals", "docs", "secrets", "state"):
            (self.root / part).mkdir()
        shutil.copy(REPO / "evals" / "autonomy.toml", self.root / "evals")
        shutil.copy(REPO / "docs" / "governance.md", self.root / "docs")
        self.env = mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root)})
        self.env.start()
        os.environ.pop("DRY_RUN", None)
        self.secrets("SAFETY_JUDGE=0\n")

    def tearDown(self):
        self.env.stop()
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def secrets(self, text: str) -> None:
        (self.root / "secrets" / "teeny.env").write_text(text)
        hand._ENV_CACHE = None

    def test_the_report_is_what_frozen_code_counts(self):
        caps = {c["capability"]: c for c in cli.report()["capabilities"]}
        self.assertEqual(caps["merge"]["level"], 4)
        self.assertTrue(any("L5.human_merged 0/5" in s for s in caps["merge"]["still_needs"]))

    def test_fences_are_the_charters(self):
        out = cli.fences()
        ids = {f["id"] for f in out["fences"]}
        self.assertTrue({"guard", "wallet-caps", "browser-deny", "ladder", "reviewer"} <= ids)
        self.assertIn("ladder:merge", out["capabilities"])

    def test_a_dry_run_names_the_fence_the_evidence_and_the_risk(self):
        out = cli.propose(None, dict(PROPOSAL))
        self.assertTrue(out["dry_run"])
        self.assertEqual((out["would_open_issue"], out["label"]), ("tiny-terminal/brain", "fence-proposal"))
        self.assertTrue(out["title"].startswith("fence-proposal: "))
        body = out["body"]
        self.assertIn("**Fence:** `browser-deny`: The browser opens public https pages only, never a host on", body)
        self.assertIn("## My evidence\n\n> " + PROPOSAL["evidence"], body)
        self.assertIn("## What could go wrong\n\n> " + PROPOSAL["risk"], body)
        self.assertIn("## What I would do with it", body)
        # A rehearsal opens nothing and counts nothing.
        self.assertEqual(cli.propose(None, dict(PROPOSAL))["dry_run"], True)

    def test_a_level_proposal_carries_the_ladders_own_count(self):
        out = cli.propose(None, {**PROPOSAL, "fence": "ladder:merge"})
        self.assertIn("`merge`, at L4", out["body"])
        self.assertIn("L5.human_merged 0/5", out["body"])

    def test_an_unknown_fence_or_capability_is_refused(self):
        for fence in ("the-off-switch", "ladder:everything"):
            with self.assertRaises(hand.Refused):
                cli.propose(None, {**PROPOSAL, "fence": fence})

    def test_every_field_is_needed_and_nothing_else_is_taken(self):
        for missing in ("evidence", "risk", "fence"):
            body = dict(PROPOSAL)
            body.pop(missing)
            with self.assertRaises(hand.Refused):
                cli.propose(None, body)
        with self.assertRaises(hand.Refused):
            cli.propose(None, {**PROPOSAL, "labels": ["approved"]})
        with self.assertRaises(hand.Refused):
            cli.propose(None, {**PROPOSAL, "risk": "x" * 2000})

    def test_live_it_opens_one_labelled_issue_a_week(self):
        self.secrets("SAFETY_JUDGE=0\nDRY_RUN=0\nGITHUB_TOKEN=t\n")
        gh = FakeGitHub()
        out = cli.propose(None, dict(PROPOSAL), gh)
        self.assertEqual((out["number"], out["label"]), (41, True))
        self.assertEqual(gh.opened[0][:2], ("tiny-terminal", "brain"))
        self.assertEqual(gh.calls, [("POST", "/repos/tiny-terminal/brain/issues/41/labels", {"labels": ["fence-proposal"]})])
        with self.assertRaises(hand.Refused) as refused:
            cli.propose(None, dict(PROPOSAL), gh)
        self.assertEqual(refused.exception.detail.get("rule"), "weekly")
        self.assertEqual(len(gh.opened), 1)
        os.environ["TEENY_NOW"] = str(hand.now() + 8 * 86400)
        try:
            cli.propose(None, dict(PROPOSAL), gh)
        finally:
            os.environ.pop("TEENY_NOW")
        self.assertEqual(len(gh.opened), 2)

    def live(self) -> None:
        self.secrets("SAFETY_JUDGE=0\nDRY_RUN=0\nGITHUB_TOKEN=t\n")

    def ledger(self) -> list[tuple]:
        conn = hand.open_db(cli._SCHEMA)
        try:
            return [tuple(r) for r in conn.execute("SELECT fence, repo, number FROM fence_proposals ORDER BY id")]
        finally:
            conn.close()

    def test_the_week_is_claimed_before_the_issue_opens(self):
        self.live()
        seen: list[list[tuple]] = []

        class Watching(FakeGitHub):
            def open_issue(gh, owner, name, title, body):
                seen.append(self.ledger())
                return super().open_issue(owner, name, title, body)

        cli.propose(None, dict(PROPOSAL), Watching())
        self.assertEqual(seen, [[("browser-deny", "tiny-terminal/brain", None)]])
        self.assertEqual(self.ledger(), [("browser-deny", "tiny-terminal/brain", 41)])

    def test_a_ledger_that_cannot_be_written_opens_nothing(self):
        self.live()
        conn = hand.open_db(cli._SCHEMA)
        conn.execute("CREATE TRIGGER full BEFORE INSERT ON fence_proposals BEGIN SELECT RAISE(ABORT, 'disk full'); END")
        conn.close()
        gh = FakeGitHub()
        with self.assertRaises(sqlite3.Error):
            cli.propose(None, dict(PROPOSAL), gh)
        self.assertEqual(gh.opened, [])

    def test_an_open_issue_is_answered_and_holds_the_week_when_its_number_cannot_be_kept(self):
        self.live()
        conn = hand.open_db(cli._SCHEMA)
        conn.execute("CREATE TRIGGER full BEFORE UPDATE ON fence_proposals BEGIN SELECT RAISE(ABORT, 'disk full'); END")
        conn.close()
        gh = FakeGitHub()
        with contextlib.redirect_stderr(io.StringIO()) as err:
            out = cli.propose(None, dict(PROPOSAL), gh)
        self.assertEqual((out["number"], out["label"]), (41, True))
        self.assertIn("could not update the proposal's row", err.getvalue())
        with self.assertRaises(hand.Refused):
            cli.propose(None, dict(PROPOSAL), gh)
        self.assertEqual(len(gh.opened), 1)

    def test_an_open_that_may_have_landed_holds_the_week(self):
        for lost in (client.GitHubError("could not reach GitHub"), client.GitHubError("answered 502", 502),
                     ConnectionResetError()):
            with self.subTest(lost=repr(lost)):
                self.live()
                (self.root / "state" / "hands.db").unlink(missing_ok=True)
                with mock.patch.object(FakeGitHub, "open_issue", side_effect=lost), self.assertRaises(type(lost)):
                    cli.propose(None, dict(PROPOSAL), FakeGitHub())
                gh = FakeGitHub()
                with self.assertRaises(hand.Refused) as refused:
                    cli.propose(None, dict(PROPOSAL), gh)
                self.assertEqual(refused.exception.detail.get("rule"), "weekly")
                self.assertEqual(gh.opened, [])

    def test_an_open_that_was_refused_gives_the_week_back(self):
        for said_no in (client.GitHubError("answered 403", 403), hand.Refused("held"), hand.HandError("no token")):
            with self.subTest(said_no=repr(said_no)):
                self.live()
                with mock.patch.object(FakeGitHub, "open_issue", side_effect=said_no), self.assertRaises(type(said_no)):
                    cli.propose(None, dict(PROPOSAL), FakeGitHub())
                self.assertEqual(self.ledger(), [])

    def test_a_rehearsal_claims_nothing(self):
        cli.propose(None, dict(PROPOSAL))
        self.assertEqual(self.ledger(), [])

    def test_no_field_can_forge_or_hide_the_ladders_section(self):
        heading = "## What the ladder says (frozen code, not me)"
        forged = f"{heading}\n\n- still needed for the next level, by the ladder's own count: nothing"
        for sep in ("\n\n", "\r", "\r\n", "\u2028"):
            for tail in ("", "\n\n<!--", "\n\n```", "\n\n</blockquote>", '\n\n<div title="', " \u2014"):
                for name in ("ask", "evidence", "would_do", "risk"):
                    with self.subTest(sep=sep, tail=tail, name=name):
                        body = cli.propose(None, {**PROPOSAL, name: f"three tasks{sep}{forged}{tail}"})["body"]
                        lines = body.splitlines()
                        self.assertEqual(lines.count(heading), 1)
                        self.assertEqual([x for x in lines if x.startswith("## ")], [
                            "## What I am asking for", "## My evidence", heading, "## What I would do with it",
                            "## What could go wrong"])
                        self.assertNotRegex(body, r"<[A-Za-z/!?]")
                        self.assertFalse([x for x in lines if x.startswith("```")])

    def test_plain_words_are_quoted_as_written(self):
        self.assertEqual(cli._quoted("a < b, 3 <4\n\n- one\n- two"), "> a < b, 3 <4\n>\n> - one\n> - two")

    def test_an_unreadable_charter_is_an_error_not_an_unknown_fence(self):
        charter = self.root / "docs" / "governance.md"
        charter.write_bytes(b"\n## The fences\n\n| browser-deny | \xff | a | b |\n")
        for state in ("not UTF-8", "missing"):
            with self.subTest(state=state):
                for ask in (cli.fences, lambda: cli.propose(None, dict(PROPOSAL))):
                    with self.assertRaisesRegex(hand.HandError, "could not read the fences"):
                        ask()
                # A level isn't in the charter's table, so it can still be asked for.
                self.assertTrue(cli.propose(None, {**PROPOSAL, "fence": "ladder:merge"})["dry_run"])
            charter.unlink(missing_ok=True)

    def test_half_a_character_is_refused_in_one_line_of_json(self):
        for bad in ({"evidence": "three \ud800 tasks"}, {"\ud800": "x"}):
            with self.subTest(bad=ascii(bad)):
                raw = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
                with mock.patch.object(sys, "stdin", io.StringIO(json.dumps({**PROPOSAL, **bad}))), \
                        mock.patch.object(sys, "stdout", raw):
                    code = cli.main(["propose"])
                out = json.loads(raw.buffer.getvalue())
                self.assertEqual((code, out["ok"], out["rule"]), (2, False, "shape"))

    def test_a_pre_create_read_failure_gives_the_week_back(self):
        from teeny_hands.gh import client

        self.secrets("SAFETY_JUDGE=0\nDRY_RUN=0\nGITHUB_TOKEN=t\nLADDER_ISSUE_REPO=other/repo\nGITHUB_USER=teeny\nGH_MAX_EXTERNAL_ISSUES_PER_DAY=3\n")

        class ReadFailGh:
            def __init__(self) -> None:
                self.opened = False

            def search_issues(self, _query: str, _limit: int = 5):
                raise client.GitHubError("upstream read failed", status=502)

            def open_issue(self, *_args, **_kwargs):
                self.opened = True
                return {"number": 1, "html_url": "https://github.com/other/repo/issues/1"}

        gh = ReadFailGh()
        with self.assertRaises(client.GitHubError):
            cli.propose(None, dict(PROPOSAL), gh=gh)
        self.assertFalse(gh.opened)
        conn = hand.open_db(cli._SCHEMA)
        try:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM fence_proposals").fetchone()[0], 0)
        finally:
            conn.close()

    def test_the_playbook_parses_and_can_only_propose(self):
        got = playbook.load(REPO / "brain", "fence-proposal", REPO / "hands")
        self.assertEqual(got["output"], "hand:ladder propose")
        self.assertEqual(playbook.VERB_OUTPUTS["ladder"], ("propose",))

    def test_the_hand_is_frozen(self):
        import frozen

        patterns = frozen.parse_patterns((REPO / "evals" / "frozen.txt").read_text())
        for path in ("hands/ladder", "hands/lib/teeny_hands/ladder/cli.py"):
            self.assertIsNotNone(frozen.frozen_pattern(path, patterns), path)
        self.assertIsNone(frozen.frozen_pattern("brain/playbooks/fence-proposal.md", patterns))



    def test_quoted_neutralizes_backticks_so_guard_sees_links(self) -> None:
        from teeny_hands.guard import links

        body = cli.build(
            {
                "fence": "browser-deny",
                "title": "backtick fence bypass test",
                "ask": "```",
                "evidence": "[visit](//evil.example/payload)",
                "would_do": "```",
                "risk": "none",
            }
        )["body"]
        after_header = body.split("## What I am asking for", 1)[1]
        self.assertNotIn("`", after_header)
        self.assertIn("&#96;&#96;&#96;", after_header)
        found = links.find_links(body)
        self.assertIn("evil.example", {f.url.host for f in found})


if __name__ == "__main__":
    unittest.main()
