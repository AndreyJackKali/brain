"""Tests for teeny_hands.rent_skillcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.rent_skillcheck import (  # noqa: E402
    MAX_HUMANS_LIMIT,
    RENT_CANCEL_REASONS,
    RENT_JOB_STATUSES,
    classify_rent_verb,
    validate_rent_command,
    validate_rent_price_usd,
    validate_rent_review_payload,
)


class RentSkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_constants(self):
        self.assertEqual(MAX_HUMANS_LIMIT, 50)
        self.assertIn("in_doubt", RENT_JOB_STATUSES)
        self.assertIn("task_no_longer_needed", RENT_CANCEL_REASONS)
        self.assertEqual(classify_rent_verb("post"), "A")
        self.assertEqual(classify_rent_verb("poll"), "J")
        self.assertEqual(classify_rent_verb("humans"), "R")
        self.assertEqual(classify_rent_verb("resolve"), "O")
        with self.assertRaises(ValueError):
            classify_rent_verb("pay")

    def test_mind_exec_fence_and_reference_cli_validation(self):
        self.assertEqual(validate_rent_command("hands/rent status")["reason"], "exec_denied_hand")
        self.assertEqual(validate_rent_command("DRY_RUN=0 hands/rent status")["reason"], "env_override_forbidden")
        self.assertEqual(validate_rent_command("hands/rent status; id")["reason"], "chained_command_forbidden")

        self.assertTrue(validate_rent_command("hands/rent list --status posted", caller="job")["ok"])
        self.assertTrue(validate_rent_command("hands/rent humans --city Glasgow --limit 50", caller="job")["ok"])
        self.assertEqual(
            validate_rent_command("hands/rent humans --limit 51", caller="job")["reason"],
            "invalid_limit",
        )
        self.assertEqual(
            validate_rent_command("hands/rent resolve 7 --as paid", caller="job")["reason"],
            "operator_only_verb",
        )
        self.assertTrue(validate_rent_command("hands/rent resolve 7 --as paid", caller="operator")["ok"])
        self.assertTrue(
            validate_rent_command("hands/rent cancel 7 --reason applicants_not_fit", caller="operator")["ok"]
        )

    def test_review_payload_and_price_validator(self):
        self.assertTrue(
            validate_rent_review_payload({"job": 3, "verdict": "approve", "reason": "criteria met"})["ok"]
        )
        bad = validate_rent_review_payload({"job": True, "verdict": "ship", "reason": "  ", "extra": 1})
        self.assertFalse(bad["ok"])
        for err in ("unknown_fields", "invalid_job", "invalid_verdict", "invalid_reason"):
            self.assertIn(err, bad["errors"])
        self.assertTrue(validate_rent_price_usd(25))
        self.assertTrue(validate_rent_price_usd(12.5))
        self.assertFalse(validate_rent_price_usd(True))
        self.assertFalse(validate_rent_price_usd(float("nan")))


if __name__ == "__main__":
    unittest.main()
