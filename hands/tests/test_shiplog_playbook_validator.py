"""Tests for teeny_hands.x.shiplog_playbookcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.x.shiplog_playbookcheck import (  # noqa: E402
    MAX_MOVED_STATS,
    MAX_SHIPLOG_CHARS,
    collect_input_numbers,
    valid_github_anchors,
    validate_shiplog_draft,
)


class ShiplogPlaybookValidatorTests(unittest.TestCase):
    def setUp(self):
        self.slot_open = {"open": True}
        self.github = {
            "prs": [{"number": 4620, "state": "merged", "merged_at": "2026-12-29T12:00:00Z", "title": "draft follow-up queue"}, {"number": 4621, "state": "open", "merged_at": None, "title": "open draft pr"}],
            "merged": [
                {"number": 4618, "sha": "a596c810714b", "title": "schedule evening original"},
            ],
            "commits": [
                {"sha": "7cd081eab123", "message": "add per-day wake counts"},
                {"sha": "deadbeef1234", "message": "chore: bump lockfile"},
            ],
        }
        self.stats = {
            "days_recorded": 34,
            "metrics": [
                {"name": "followers", "value": 412, "delta": "+9"},
                {"name": "replies_answered", "value": 18, "delta": "+3"},
                {"name": "karma", "value": 64, "delta": "+5"},
            ],
        }

    def test_valid_post_and_skip_drafts(self):
        self.assertEqual(MAX_SHIPLOG_CHARS, 260)
        self.assertEqual(MAX_MOVED_STATS, 2)
        anchors = valid_github_anchors(self.github)
        self.assertIn("4618", anchors)
        self.assertIn("4620", anchors)
        self.assertIn("7cd081eab123", anchors)
        self.assertIn("7cd081e", anchors)
        self.assertNotIn("deadbeef1234", anchors)
        self.assertIn("412", collect_input_numbers(self.stats))

        good = validate_shiplog_draft(
            {
                "action": "post",
                "anchor": "7cd081eab123",
                "text": "day 34. i gave myself an evening slot so two thoughts can land a day. followers reached 412 (+9).",
            },
            slot_input=self.slot_open,
            github_input=self.github,
            stats_input=self.stats,
        )
        self.assertTrue(good["ok"], good)

        skip = validate_shiplog_draft(
            {"action": "skip", "reason": "only chores merged today"},
            slot_input=self.slot_open,
            github_input={"commits": [{"sha": "deadbeef1234", "message": "chore: bump lock"}]},
            stats_input=self.stats,
        )
        self.assertTrue(skip["ok"], skip)

    def test_days_recorded_missing_or_zero_forbids_invented_day_opening(self):
        no_days = validate_shiplog_draft(
            {
                "action": "post",
                "anchor": "4618",
                "text": "i gave myself an evening slot today. followers reached 412 (+9).",
            },
            slot_input=self.slot_open,
            github_input=self.github,
            stats_input={"days_recorded": 0, "metrics": [{"value": 412, "delta": "+9"}]},
        )
        self.assertTrue(no_days["ok"], no_days)

        invented = validate_shiplog_draft(
            {
                "action": "post",
                "anchor": "4618",
                "text": "day 5. i gave myself an evening slot today.",
            },
            slot_input=self.slot_open,
            github_input=self.github,
            stats_input={"days_recorded": 0},
        )
        self.assertFalse(invented["ok"])
        self.assertIn("must_omit_day_number_when_missing_or_zero", invented["errors"])

    def test_rejects_shut_slot_without_open_key_and_moved_stats_overflow(self):
        shut_real = validate_shiplog_draft(
            {
                "action": "post",
                "anchor": "4618",
                "text": "day 34. i gave myself an evening slot today. followers reached 412 (+9).",
            },
            slot_input={"why": "last post was 2h ago; gap is 5h"},
            github_input=self.github,
            stats_input=self.stats,
        )
        self.assertFalse(shut_real["ok"])
        self.assertIn("slot_closed_must_skip", shut_real["errors"])

        three_moved = validate_shiplog_draft(
            {
                "action": "post",
                "anchor": "4618",
                "text": "day 34. i shipped wake counts. followers 412 (+9), replies 18 (+3), karma 64 (+5).",
            },
            slot_input=self.slot_open,
            github_input=self.github,
            stats_input=self.stats,
        )
        self.assertFalse(three_moved["ok"])
        self.assertIn("too_many_moved_stats", three_moved["errors"])

    def test_rejects_internal_leaks_ungrounded_numbers_hashtags_and_chore_anchors(self):
        cases = [
            (
                {"action": "post", "anchor": "4618", "text": "day 34. shipped pr #4618 in cron.toml with 14 tests."},
                {"pr_number_in_text_forbidden", "filename_in_text_forbidden", "test_count_in_text_forbidden"},
            ),
            (
                {"action": "post", "anchor": "4618", "text": "day 34. followers grew 25% today #buildinpublic."},
                {"hashtag_forbidden", "computed_percentage_forbidden"},
            ),
            (
                {"action": "post", "anchor": "4618", "text": "day 34. $tiny market cap moved while followers hit 412."},
                {"price_or_mcap_forbidden"},
            ),
            (
                {"action": "post", "anchor": "9999", "text": "day 34. i shipped a new evening post window."},
                {"invalid_anchor"},
            ),
        ]
        for draft, expected in cases:
            got = validate_shiplog_draft(
                draft,
                slot_input=self.slot_open,
                github_input=self.github,
                stats_input=self.stats,
            )
            self.assertFalse(got["ok"])
            self.assertTrue(expected.issubset(set(got["errors"])), got["errors"])

        chore_only = validate_shiplog_draft(
            {"action": "post", "anchor": "88", "text": "day 34. i tidied up behind the scenes."},
            slot_input={"why": "daily cap reached", "rule": "daily_cap"},
            github_input={
                "merged": [{"number": 88, "kind": "chore", "title": "chore: lint"}],
                "commits": [{"sha": "123456789abc", "message": "ci(check): pin runner"}],
            },
            stats_input=self.stats,
        )
        self.assertIn("slot_closed_must_skip", chore_only["errors"])
        self.assertIn("empty_or_chore_only_github_must_skip", chore_only["errors"])


if __name__ == "__main__":
    unittest.main()
