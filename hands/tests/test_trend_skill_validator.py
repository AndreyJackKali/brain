"""Tests for teeny_hands.trend_skillcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.trend_skillcheck import (  # noqa: E402
    MAX_STORY_SOURCES,
    MAX_TOP_LEADING,
    MAX_TOP_LIMIT,
    MAX_TOP_POSTS,
    classify_trend_verb,
    interpret_trend_exit,
    validate_trend_command,
)


class TrendSkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_bounds(self):
        self.assertEqual((MAX_TOP_LIMIT, MAX_TOP_LEADING, MAX_TOP_POSTS, MAX_STORY_SOURCES), (30, 10, 10, 50))
        self.assertEqual(classify_trend_verb("top"), "R")
        self.assertEqual(classify_trend_verb("story"), "R")
        with self.assertRaises(ValueError):
            classify_trend_verb("post")

    def test_validate_trend_command_enforces_top_and_story_bounds(self):
        self.assertTrue(
            validate_trend_command("hands/trend top --slot 2026-12-28:am --limit 30 --leading 0 --posts 10 --fresh")["ok"]
        )
        self.assertTrue(validate_trend_command("hands/trend story cluster-uuid-123 --max 50")["ok"])
        self.assertTrue(validate_trend_command("hands/trend top \\\n --limit 10")["ok"])

        self.assertEqual(validate_trend_command("hands/trend top --limit 31")["reason"], "invalid_limit")
        self.assertEqual(validate_trend_command("hands/trend top --leading 11")["reason"], "invalid_leading")
        self.assertEqual(validate_trend_command("hands/trend top --posts 0")["reason"], "invalid_posts")
        self.assertEqual(validate_trend_command("hands/trend story --max 10")["reason"], "missing_cluster_id")
        self.assertEqual(validate_trend_command("hands/trend story abc --max 51")["reason"], "invalid_max_limit")
        self.assertEqual(validate_trend_command("hands/trend top # --help")["reason"], "unsupported_shell_syntax")

    def test_interpret_trend_exit_classifies_transient_digg_errors(self):
        self.assertEqual(interpret_trend_exit(0, {"ok": True})["outcome"], "ok")
        rate = interpret_trend_exit(1, {"ok": False, "error": "digg", "reason": "rate_limited"})
        self.assertTrue(rate["transient"])
        self.assertEqual(rate["reason"], "rate_limited")
        bad = interpret_trend_exit(1, {"ok": False, "reason": "bad_json"})
        self.assertFalse(bad["transient"])


if __name__ == "__main__":
    unittest.main()
