"""Tests for teeny_hands.surplus_skillcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.surplus_skillcheck import (  # noqa: E402
    MAX_SURPLUS_LOG,
    classify_surplus_verb,
    interpret_surplus_exit,
    validate_surplus_command,
    validate_surplus_runs_report,
)


class SurplusSkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_constants(self):
        self.assertEqual(MAX_SURPLUS_LOG, 500)
        self.assertEqual(classify_surplus_verb("sweep"), "J")
        self.assertEqual(classify_surplus_verb("status"), "R")
        self.assertEqual(classify_surplus_verb("log"), "R")
        with self.assertRaises(ValueError):
            classify_surplus_verb("bridge")

    def test_mind_exec_fence_and_job_cli_validation(self):
        self.assertEqual(validate_surplus_command("hands/surplus status")["reason"], "exec_denied_hand")
        self.assertEqual(validate_surplus_command("hands/surplus log # --help")["reason"], "unsupported_shell_syntax")
        self.assertTrue(validate_surplus_command("hands/surplus sweep", caller="job")["ok"])
        self.assertTrue(validate_surplus_command("hands/surplus log --max 500", caller="operator")["ok"])
        self.assertTrue(validate_surplus_command("hands/surplus log \\\n --max 25", caller="operator")["ok"])
        self.assertEqual(
            validate_surplus_command("hands/surplus log --max 501", caller="operator")["reason"],
            "invalid_max_limit",
        )
        self.assertEqual(
            validate_surplus_command("hands/surplus status --extra", caller="operator")["reason"],
            "unexpected_argument",
        )

    def test_runs_report_and_exit_interpreter(self):
        ok = validate_surplus_runs_report({"runs": [{"id": 1}, {"id": 2}]})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["count"], 2)
        self.assertFalse(validate_surplus_runs_report({"runs": "none"})["ok"])

        refused = interpret_surplus_exit(2, {"rule": "reserve", "refused": "below reserve"})
        self.assertEqual(refused["outcome"], "refused")
        self.assertEqual(refused["reason"], "below reserve")


if __name__ == "__main__":
    unittest.main()
