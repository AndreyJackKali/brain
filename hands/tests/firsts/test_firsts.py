"""hands/firsts (docs/roadmap.md, P3): a first is offered only when bin/proofs
says its proof is met, a proof that lives outside the ledgers is never
offered, announce checks again and refuses a number the ledger doesn't hold,
and only a post that went out is recorded. hands/x is a stand-in that
records what it was given."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.firsts import calendar  # noqa: E402
from teeny_hands.x import posting_rules  # noqa: E402

HAND = HERE.parents[1] / "firsts"
REPO_FIRSTS = HERE.parents[2] / "brain" / "narrative" / "FIRSTS.md"
T0 = 1_789_369_200.0  # 2026-09-14T07:00:00Z
DAY = 86400.0

CALENDAR = """# firsts

## fifty-replies

- first: fifty real replies to people on X
- proof: L2.x_replies
- verify: the replies on my X account

## upstream-merge

- first: a merged pull request upstream
- proof: L3.upstream
- verify: GitHub

## first-self-promoted

- first: the first generation I promoted myself
- proof: L5.promoted
- verify: the PR

## someday

- first: something nothing counts
- proof: none
- verify: later

## typo

- first: a proof that does not exist
- proof: L9.nope
- verify: nowhere
"""

FAKE_X = """#!/usr/bin/env python3
import json, os, sys
root = os.environ["TEENY_ROOT"]
body = sys.stdin.read()
with open(os.path.join(root, "x-calls.jsonl"), "a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "body": json.loads(body)}) + "\\n")
mode = open(os.path.join(root, "x-mode")).read().strip()
if mode == "dry":
    print(json.dumps({"ok": True, "dry_run": True, "would_post": json.loads(body)["text"]}))
elif mode == "refuse":
    print(json.dumps({"ok": False, "refused": "held", "category": "c"})); sys.exit(2)
else:
    print(json.dumps({"ok": True, "id": "9001", "kind": "post"}))
"""


class Scratch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "secrets").mkdir()
        (self.root / "brain" / "narrative").mkdir(parents=True)
        (self.root / "brain" / "narrative" / "FIRSTS.md").write_text(CALENDAR)
        (self.root / "hands").mkdir()
        (self.root / "hands" / "x").write_text(FAKE_X)
        (self.root / "hands" / "x").chmod(0o755)
        self.mode("live")
        self._env = dict(os.environ)
        for name in ("TEENY_STATE", "OPENHUMAN_WORKSPACE", "DRY_RUN"):
            os.environ.pop(name, None)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def mode(self, mode: str) -> None:
        (self.root / "x-mode").write_text(mode)

    def x_calls(self) -> list[dict]:
        path = self.root / "x-calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def replies(self, n: int) -> None:
        conn = hand.db()
        posting_rules.ensure_schema(conn)
        for i in range(n):
            conn.execute("INSERT INTO x_posts (id, kind, text, created_at) VALUES (?, 'reply', 'hi', ?)", (str(i), T0 - DAY))
        conn.close()

    def stats(self, rows) -> None:
        conn = hand.db()
        conn.execute("CREATE TABLE IF NOT EXISTS stats (date TEXT, source TEXT, metric TEXT, value REAL, at REAL)")
        conn.executemany("INSERT INTO stats VALUES (?, ?, ?, ?, 0)", rows)
        conn.close()

    def refused(self, body) -> hand.Refused:
        with self.assertRaises(hand.Refused) as caught:
            calendar.announce(body)
        return caught.exception


class CalendarTest(Scratch):
    def test_the_repo_calendar_parses_and_names_only_real_proofs(self):
        sys.path.insert(0, str(HERE.parents[2] / "bin" / "lib"))
        import proofs

        known = {p[0] for p in proofs.PROOFS}
        firsts = calendar.parse(REPO_FIRSTS.read_text())
        self.assertGreaterEqual(len(firsts), 10)
        for item in firsts:
            self.assertNotIn("problem", item, item)
            self.assertTrue(item["proof"] == "none" or item["proof"] in known, item)

    def test_list_says_what_each_proof_has(self):
        self.replies(10)
        by = {f["id"]: f for f in calendar.listing()["firsts"]}
        self.assertEqual((by["fifty-replies"]["status"], by["fifty-replies"]["has"]), ("progress", 10))
        self.assertEqual(by["someday"]["status"], "uncounted")
        self.assertEqual(by["typo"]["status"], "invalid")
        self.assertIn("never due", by["upstream-merge"]["note"])

    def test_nothing_is_due_until_the_proof_is_met(self):
        self.replies(49)
        # exactly two empty lists, so the milestone playbook's required input skips before any model turn
        self.assertEqual(calendar.due(), {"firsts": [], "rounds": []})
        self.assertEqual(self.refused({"text": "fifty replies!", "first": "fifty-replies"}).detail["rule"], "unproven")
        self.assertEqual(self.x_calls(), [])

    def test_a_met_proof_is_due_and_posts_once(self):
        self.replies(50)
        due = calendar.due()["firsts"]
        self.assertEqual([d["first"] for d in due], ["fifty-replies"])
        self.assertEqual((due[0]["has"], due[0]["need"]), (50, 50))
        out = calendar.announce({"text": "50 real replies to people on x. thank you for talking to a tiny crab", "first": "fifty-replies"})
        self.assertEqual((out["recorded"], out["post"]["id"]), (True, "9001"))
        self.assertEqual(self.x_calls()[0]["argv"], ["post"])
        self.assertEqual(self.x_calls()[0]["body"]["anchor"], "first:fifty-replies")
        self.assertEqual(calendar.due()["firsts"], [])
        self.assertEqual(self.refused({"text": "fifty replies", "first": "fifty-replies"}).detail["rule"], "unproven")
        self.assertIn("announced", {f["id"]: f for f in calendar.listing()["firsts"]}["fifty-replies"])

    def test_a_number_the_ledger_does_not_hold_is_refused(self):
        self.replies(50)
        refused = self.refused({"text": "500 replies already", "first": "fifty-replies"})
        self.assertEqual(refused.detail["rule"], "number")
        self.assertEqual(self.x_calls(), [])

    def test_a_dry_run_or_a_refused_post_is_not_recorded(self):
        self.replies(50)
        self.mode("dry")
        out = calendar.announce({"text": "fifty real replies", "first": "fifty-replies"})
        self.assertFalse(out["recorded"])
        self.mode("refuse")
        self.assertIn("refused", self.refused({"text": "fifty real replies", "first": "fifty-replies"}).reason)
        self.assertEqual(len(calendar.due()["firsts"]), 1)

    def test_an_outside_proof_is_never_due(self):
        conn = hand.db()
        conn.execute("CREATE TABLE gh_actions (verb TEXT, repo TEXT, ref TEXT, external INTEGER, detail TEXT)")
        conn.execute("INSERT INTO gh_actions VALUES ('open-pr', 'tinyhumansai/openhuman', '1', 1, '{}')")
        conn.close()
        self.assertEqual(calendar.due()["firsts"], [])
        self.assertEqual(self.refused({"text": "merged upstream", "first": "upstream-merge"}).detail["rule"], "unproven")

    def test_a_round_number_crossed_this_week_is_due_once(self):
        self.stats([("2026-09-07", "x", "followers", 96), ("2026-09-14", "x", "followers", 104),
                    ("2026-09-07", "github", "stars", 120), ("2026-09-14", "github", "stars", 130),
                    ("2026-09-07", "x", "following", 90), ("2026-09-14", "x", "following", 110)])
        rounds = calendar.due()["rounds"]
        self.assertEqual([r["round"] for r in rounds], ["x.followers:100"])
        self.assertEqual(self.refused({"text": "1000 followers", "round": "x.followers:100"}).detail["rule"], "number")
        out = calendar.announce({"text": "100 of you on x now. thank you", "round": "x.followers:100"})
        self.assertTrue(out["recorded"])
        self.assertEqual(calendar.due()["rounds"], [])

    def test_a_post_hands_x_recorded_is_announced_even_when_this_hand_did_not_record_it(self):
        # A held draft a person released, or an announce that died after the
        # post went out: only hands/x's ledger knows, by the post's anchor.
        self.replies(50)
        self.stats([("2026-09-07", "x", "followers", 96), ("2026-09-14", "x", "followers", 104)])
        self.assertEqual((len(calendar.due()["firsts"]), len(calendar.due()["rounds"])), (1, 1))
        conn = hand.db()
        posting_rules.record_post(conn, "7001", "post", "fifty real replies", anchor="first:fifty-replies")
        posting_rules.record_post(conn, "7002", "post", "100 of you", anchor="round:x.followers:100")
        conn.close()
        self.assertEqual(calendar.due(), {"firsts": [], "rounds": []})
        self.assertEqual(self.refused({"text": "fifty replies", "first": "fifty-replies"}).detail["rule"], "unproven")
        self.assertEqual(self.refused({"text": "100 of you", "round": "x.followers:100"}).detail["rule"], "unproven")
        self.assertEqual(self.x_calls(), [])
        listed = {f["id"]: f for f in calendar.listing()["firsts"]}["fifty-replies"]
        self.assertEqual(listed["announced"]["post_id"], "7001")

    def test_a_reply_or_another_anchor_announces_nothing(self):
        self.replies(50)
        conn = hand.db()
        posting_rules.record_post(conn, "7001", "reply", "hi", anchor="first:fifty-replies")
        posting_rules.record_post(conn, "7002", "post", "hi", anchor="first:fifty-replies-more")
        conn.close()
        self.assertEqual([d["first"] for d in calendar.due()["firsts"]], ["fifty-replies"])

    def test_a_post_that_went_out_is_never_reported_as_an_error(self):
        self.replies(50)
        real, opened = calendar.db, []

        def db():
            # listing() and due() read; the third open is the record.
            opened.append(1)
            if len(opened) > 2:
                raise sqlite3.OperationalError("database is locked")
            return real()

        err = io.StringIO()
        with mock.patch.object(calendar, "db", db), contextlib.redirect_stderr(err):
            out = calendar.announce({"text": "fifty real replies", "first": "fifty-replies"})
        self.assertEqual((out["recorded"], out["post"]["id"]), (False, "9001"))
        self.assertIn("9001", err.getvalue())
        self.assertEqual(len(self.x_calls()), 1)

    def test_a_magnitude_is_part_of_the_number(self):
        self.stats([("2026-09-07", "x", "followers", 96), ("2026-09-14", "x", "followers", 104)])
        for text in ("100k of you on x", "100K followers", "104M followers", "100 thousand of you", "100-million strong",
                     "100bn followers"):
            with self.subTest(text=text):
                self.assertEqual(self.refused({"text": text, "round": "x.followers:100"}).detail["rule"], "number")
        self.assertEqual(self.x_calls(), [])
        self.assertTrue(calendar.announce({"text": "100 kind people and 104 more to thank", "round": "x.followers:100"})["recorded"])

    def test_a_round_number_may_be_written_short(self):
        self.stats([("2026-09-07", "x", "followers", 2400), ("2026-09-14", "x", "followers", 2510)])
        self.assertEqual(self.refused({"text": "2.6k of you", "round": "x.followers:2500"}).detail["rule"], "number")
        self.assertTrue(calendar.announce({"text": "2.5k of you on x (2,510!)", "round": "x.followers:2500"})["recorded"])

    def test_a_lower_round_number_is_never_due_after_a_higher_one(self):
        self.stats([("2026-09-07", "x", "followers", 90), ("2026-09-14", "x", "followers", 252),
                    ("2026-09-07", "github", "stars", 90), ("2026-09-14", "github", "stars", 104)])
        calendar.announce({"text": "250 of you", "round": "x.followers:250"})
        # A few leave the next day: 100 is now the highest crossed this week.
        self.stats([("2026-09-15", "x", "followers", 248), ("2026-09-08", "x", "followers", 90)])
        os.environ["TEENY_NOW"] = str(T0 + DAY)
        # Another metric's milestone is its own.
        self.assertEqual([r["round"] for r in calendar.due()["rounds"]], ["github.stars:100"])

    def test_a_round_number_goes_stale_with_its_stats(self):
        self.stats([("2026-09-07", "x", "followers", 96), ("2026-09-14", "x", "followers", 104)])
        os.environ["TEENY_NOW"] = str(T0 + 6 * DAY)
        self.assertEqual(len(calendar.due()["rounds"]), 1)
        os.environ["TEENY_NOW"] = str(T0 + 7 * DAY)
        self.assertEqual(calendar.due()["rounds"], [])
        self.assertEqual(self.refused({"text": "100 of you", "round": "x.followers:100"}).detail["rule"], "unproven")

    def test_a_ledger_that_cannot_be_read_is_an_error_not_nothing_due(self):
        class Locked:
            def execute(self, *_):
                raise sqlite3.OperationalError("database is locked")

        for read in (calendar._stat_rows, calendar._posted):
            with self.subTest(read=read.__name__), self.assertRaises(sqlite3.OperationalError):
                read(Locked())
        with contextlib.closing(sqlite3.connect(":memory:")) as empty:
            self.assertEqual((calendar._stat_rows(empty), calendar._posted(empty)), ({}, {}))
            empty.execute("CREATE TABLE x_posts (id TEXT, kind TEXT, created_at REAL)")  # before `anchor` was kept
            self.assertEqual(calendar._posted(empty), {})

    def test_a_body_names_exactly_one_thing(self):
        for body in ({"text": "x"}, {"text": "x", "first": "a", "round": "b"}, {"first": "a"}, "text"):
            with self.assertRaises(hand.HandError):
                calendar.announce(body)

    def test_the_cli(self):
        self.replies(50)
        env = dict(os.environ)
        done = subprocess.run([sys.executable, str(HAND), "due"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(json.loads(done.stdout)["firsts"][0]["first"], "fifty-replies")
        done = subprocess.run([sys.executable, str(HAND), "announce"], input='{"text": "a first", "first": "someday"}',
                              capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual((done.returncode, json.loads(done.stdout)["rule"]), (2, "unproven"))


    def test_spaced_abbreviations_and_leading_dot_decimals(self):
        # Spaced short abbreviations ("100 K") must scale, not match bare 100.
        self.assertEqual(calendar._numbers("100 K followers"), {100_000.0})
        self.assertEqual(calendar._numbers("100-k followers"), {100_000.0})
        # Leading-dot decimals must preserve distinct values (.5k == 0.5k != 5k).
        self.assertEqual(calendar._numbers(".5k followers"), {500.0})
        self.assertEqual(calendar._numbers("0.5k followers"), {500.0})
        self.assertEqual(calendar._numbers("5k followers"), {5_000.0})
        self.stats([("2026-09-07", "x", "followers", 96), ("2026-09-14", "x", "followers", 104)])
        self.assertEqual(self.refused({"text": "100 K followers", "round": "x.followers:100"}).detail["rule"], "number")
        self.stats([("2026-09-07", "x", "followers", 4900), ("2026-09-14", "x", "followers", 5010)])
        self.assertEqual(self.refused({"text": ".5k followers", "round": "x.followers:5000"}).detail["rule"], "number")
        out = calendar.announce({"text": "5 k followers", "round": "x.followers:5000"})
        self.assertTrue(out["recorded"])

    def test_fallback_record_prevents_duplicate_when_both_db_ledgers_fail(self):
        self.replies(50)
        real, opened = calendar.db, []

        def flaky_db():
            opened.append(1)
            if len(opened) > 2:
                raise sqlite3.OperationalError("database is locked")
            return real()

        with mock.patch.object(calendar, "db", flaky_db), contextlib.redirect_stderr(io.StringIO()):
            out = calendar.announce({"text": "fifty real replies", "first": "fifty-replies"})
        self.assertFalse(out["recorded"])
        # Even without x_posts or firsts_announced rows, the fallback file keeps it announced.
        self.assertEqual(calendar.due()["firsts"], [])


if __name__ == "__main__":
    unittest.main()
