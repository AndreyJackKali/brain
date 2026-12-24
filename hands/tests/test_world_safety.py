"""Regression tests for hands/world scoring, collection, and report hardening."""

from __future__ import annotations

import argparse
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

_LIB = str(Path(__file__).resolve().parent.parent / "lib")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

from wallet.support import DAY, T0, Scratch  # noqa: E402
from teeny_hands import hand, stimuli  # noqa: E402
from teeny_hands.mail import actions as mail  # noqa: E402
from teeny_hands.stats import collect as stats  # noqa: E402
from teeny_hands.world import cli, collect, score  # noqa: E402


class ScoreValidationTest(unittest.TestCase):
    def test_curve_rejects_non_finite_bool_and_non_positive_offset(self):
        for bad_val in (float("nan"), float("inf"), float("-inf"), True, False, "10"):
            with self.assertRaises(ValueError):
                score.curve(bad_val, 10.0)
        for bad_offset in (0.0, -5.0, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                score.curve(10.0, bad_offset)

    def test_credit_rejects_non_finite_and_caps_same_day_duplicates(self):
        comp = score.BY_NAME["attention"]
        with self.assertRaises(ValueError):
            score.credit([("2026-09-07", float("nan")), ("2026-09-08", 10.0)], comp)
        with self.assertRaises(ValueError):
            score.credit([("2026-09-07", True), ("2026-09-08", 10.0)], comp)
        with self.assertRaises(ValueError):
            score.credit([("2026-09-07", 10.0, True), ("2026-09-08", 20.0, 1)], comp)
        # Two rows on the same date must not grant an extra day's cap.
        got = score.credit([("2026-09-07", 50.0), ("2026-09-07", 5000.0)], comp)
        self.assertEqual(got["credit"], 0.0)
        self.assertEqual(got["capped_days"], 1)

    def test_j_score_rejects_negative_penalty_and_non_finite_values(self):
        with self.assertRaises(ValueError):
            score.j_score({"attention": 0.1}, -1)
        with self.assertRaises(ValueError):
            score.j_score({"attention": float("nan")}, 0)
        with self.assertRaises(ValueError):
            score.j_score({"attention": True}, 0)
        with self.assertRaises(ValueError):
            score.j_score({"attention": 0.1}, float("inf"))


class CliDaysTest(unittest.TestCase):
    def test_days_rejects_non_ascii_and_underscores(self):
        self.assertEqual(cli._days("7"), 7)
        for bad in ("0", "-1", "366", "1_0", "٥", "²", "7.0", "abc"):
            with self.assertRaises(argparse.ArgumentTypeError):
                cli._days(bad)


class CollectSafetyTest(Scratch):
    def test_first_contact_mail_uses_exact_address_not_like_substrings_or_wildcards(self):
        conn = mail.db()
        conn.execute("INSERT INTO mail_sent (at, kind, to_addr) VALUES (?, 'send', 'abob@example.org')", (T0 - 5 * DAY,))
        conn.execute("INSERT INTO mail_sent (at, kind, to_addr) VALUES (?, 'send', 'bob@example.org.evil.net')", (T0 - 5 * DAY,))
        conn.execute("INSERT INTO mail_sent (at, kind, to_addr) VALUES (?, 'send', 'axb@example.org')", (T0 - 5 * DAY,))
        conn.execute("INSERT INTO mail_sent (at, kind, to_addr) VALUES (?, 'send', \"o'bob@example.org\")", (T0 - 5 * DAY,))
        conn.execute("INSERT INTO mail_sent (at, kind, to_addr) VALUES (?, 'send', 'foo!bob@example.org')", (T0 - 5 * DAY,))
        conn.execute("INSERT INTO mail_sent (at, kind, to_addr) VALUES (?, 'send', 'Team <exact@example.org>')", (T0 - 5 * DAY,))
        conn.close()
        conn = collect.db()
        try:
            self.assertEqual(collect.first_contact(conn, "mail", "bob@example.org", T0 - DAY), "theirs")
            self.assertEqual(collect.first_contact(conn, "mail", "a_b@example.org", T0 - DAY), "theirs")
            self.assertEqual(collect.first_contact(conn, "mail", "a%b@example.org", T0 - DAY), "theirs")
            self.assertEqual(collect.first_contact(conn, "mail", "Exact <exact@example.org>", T0 - DAY), "teenys")
            self.assertEqual(collect.first_contact(conn, "mail", "exact@example.org", float("nan")), "unknown")
        finally:
            conn.close()

    def test_arc_points_handles_negated_done_and_empty_headings(self):
        text = """# arcs
##   
- status: done

## first arc
- status: not done yet

## second arc
- status: not yet completed

## third arc
- status: not quite done

## fourth arc
- status: not fully complete

## fifth arc
- status: not only completed, but deployed
"""
        arcs = collect.arc_points(text)
        self.assertNotIn("", arcs)
        self.assertEqual(arcs["first arc"], 1)
        self.assertEqual(arcs["second arc"], 1)
        self.assertEqual(arcs["third arc"], 1)
        self.assertEqual(arcs["fourth arc"], 1)
        self.assertEqual(arcs["fifth arc"], 2)

    def test_snapshot_fails_closed_on_non_finite_stats_and_malformed_wallet(self):
        conn = stats.db()
        conn.execute("INSERT INTO stats VALUES ('2026-09-14', 'x', 'followers', ?, 0)", (float("inf"),))
        conn.close()
        with mock.patch("teeny_hands.wallet.reads.tiny", return_value={"amount": float("nan"), "mint": "m", "cluster": "c"}), \
             mock.patch("teeny_hands.wallet.reads.balance", return_value={"usdc": {"raw": "1000000"}, "sol": {"raw": "0"}}), \
             mock.patch("teeny_hands.wallet.reads.costs", return_value={"complete": True, "total_usd": float("nan")}):
            out = collect.snapshot()
        self.assertIn("attention", out["failed"])
        self.assertIn("tiny", out["failed"])
        self.assertIn("money", out["failed"])
        self.assertNotIn("tiny", out["written"])
        self.assertNotIn("money", out["written"])

    def test_attention_survives_corrupt_stimulus_timestamp(self):
        stimuli.add("x", "mention", "m1", "hi", who="alice", at=T0 - DAY)
        stimuli.add("x", "mention", "m2", "bad", who="bob", at=T0 - DAY)
        conn = stimuli.db()
        conn.execute("UPDATE stimuli SET at = 'not-a-ts' WHERE who = 'bob'")
        conn.close()
        out = collect.snapshot()
        self.assertIn("attention", out["written"])

    def test_report_and_history_validate_days_and_survive_corrupt_rows(self):
        for bad_days in (0, -3, 366, True, False, "7"):
            with self.assertRaises(hand.HandError):
                collect.report(bad_days)
            with self.assertRaises(hand.HandError):
                collect.history(bad_days)
        conn = collect.db()
        conn.execute("INSERT INTO world_scores VALUES ('zzz-corrupt', 'attention', 999, 'not json', 0)")
        conn.execute("INSERT INTO world_scores VALUES ('2026-09-13', 'attention', 100, '[1,2,3]', 0)")
        conn.execute("INSERT INTO world_scores VALUES ('2026-09-14', 'attention', 120, '{\"version\": true, \"split\": [1], \"parts\": \"bad\"}', 0)")
        conn.execute("INSERT INTO world_scores VALUES ('2026-09-14', 'tiny', ?, '{}', 0)", (float("inf"),))
        conn.execute("INSERT INTO world_scores VALUES ('2026-09-14', 'penalty', -5, '{}', 0)")
        conn.close()
        rep = collect.report(7)
        self.assertEqual(rep["as_of"], "2026-09-14")
        self.assertEqual(rep["penalty"]["events"], 0)
        by = {c["component"]: c for c in rep["components"]}
        self.assertEqual(by["attention"]["value"], 120)
        self.assertEqual(by["attention"]["parts"], {})
        self.assertIsNone(by["tiny"]["value"])
        hist = collect.history(7)
        self.assertEqual(hist["as_of"], "2026-09-14")
        self.assertEqual(len(hist["rows"]), 2)

    def test_version_and_reach_line_handle_malformed_details(self):
        self.assertEqual(collect._version({"version": True}), 1)
        self.assertEqual(collect._version({"version": 0}), 1)
        self.assertEqual(collect._version({"version": 2.9}), 1)
        self.assertEqual(collect._version({"version": "2"}), 2)
        self.assertEqual(collect._version({"version": "9" * 5000}), 1)
        self.assertEqual(collect._parse_detail('{"x": 1e400}'), {})
        line = collect._reach_line({"human": "bad", "agent": {"accounts": float("nan"), "followers": True}})
        self.assertIn("human 0 engaged account(s)", line)
        self.assertIn("agent 0 engaged account(s)", line)


if __name__ == "__main__":
    unittest.main()
