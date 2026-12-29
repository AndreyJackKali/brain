"""Tests for teeny_hands.build_skillcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.build_skillcheck import (  # noqa: E402
    BUILD_JOB_STATUSES,
    MAX_JOBS_LIMIT,
    classify_build_verb,
    interpret_build_exit,
    validate_build_command,
    validate_frozen_report,
)


class BuildSkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_constants(self):
        self.assertEqual(MAX_JOBS_LIMIT, 500)
        self.assertEqual(
            BUILD_JOB_STATUSES,
            frozenset({"claimed", "ok", "failed", "shipped", "gave_up"}),
        )
        self.assertEqual(classify_build_verb("jobs"), "R")
        self.assertEqual(classify_build_verb("frozen"), "R")
        self.assertEqual(classify_build_verb("self-sync"), "J")
        with self.assertRaises(ValueError):
            classify_build_verb("compile")

    def test_validate_build_command_blocks_self_sync_and_enforces_cli_contract(self):
        self.assertTrue(validate_build_command("hands/build frozen")["ok"])
        for status in ("claimed", "ok", "failed", "shipped", "gave_up"):
            self.assertTrue(validate_build_command(f"hands/build jobs --status {status} --limit 25")["ok"])
        self.assertTrue(validate_build_command("hands/build jobs --limit 500")["ok"])
        self.assertTrue(validate_build_command("hands/build jobs \\\n --limit 500")["ok"])

        self.assertEqual(validate_build_command("hands/build self-sync")["reason"], "job_only_verb")
        self.assertEqual(validate_build_command("hands/build jobs --status succeeded")["reason"], "invalid_job_status")
        self.assertEqual(validate_build_command("hands/build jobs --status unknown")["reason"], "invalid_job_status")
        self.assertEqual(validate_build_command("hands/build jobs --limit 501")["reason"], "invalid_limit")
        self.assertEqual(validate_build_command("hands/build frozen --extra")["reason"], "unexpected_argument")
        self.assertEqual(validate_build_command("hands/build self-sync # --help")["reason"], "unsupported_shell_syntax")
        self.assertEqual(validate_build_command("DRY_RUN=0 hands/build frozen")["reason"], "env_override_forbidden")
        self.assertEqual(validate_build_command("hands/build frozen | cat")["reason"], "chained_command_forbidden")

    def test_validate_frozen_report_and_exit_interpreter(self):
        good = validate_frozen_report({"patterns": ["evals/**", "bin/**"], "often_wanted": [{"frozen": "evals/**"}]})
        self.assertTrue(good["ok"])
        self.assertEqual(good["pattern_count"], 2)

        bad = validate_frozen_report({"patterns": [], "often_wanted": "none"})
        self.assertFalse(bad["ok"])
        self.assertIn("invalid_patterns", bad["errors"])
        self.assertIn("invalid_often_wanted", bad["errors"])

        refused = interpret_build_exit(2, {"rule": "frozen", "reason": "job verb reserved"})
        self.assertEqual(refused["outcome"], "refused")
        self.assertEqual(refused["reason"], "job verb reserved")


if __name__ == "__main__":
    unittest.main()
