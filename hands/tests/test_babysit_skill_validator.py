"""Tests for brain.skills.hands.babysit validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from brain.skills.hands.babysit import (  # noqa: E402
    MAX_INJECTION_DAYS,
    MAX_QUEUE_LIMIT,
    classify_babysit_verb,
    interpret_babysit_exit,
    validate_babysit_command,
    validate_babysit_payload,
)


class BabysitSkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_constants(self):
        self.assertEqual(MAX_QUEUE_LIMIT, 100)
        self.assertEqual(MAX_INJECTION_DAYS, 365)
        self.assertEqual(classify_babysit_verb("queue"), "R")
        self.assertEqual(classify_babysit_verb("audit"), "R")
        self.assertEqual(classify_babysit_verb("triage"), "A")
        self.assertEqual(classify_babysit_verb("merge"), "A")
        self.assertEqual(classify_babysit_verb("sweep"), "J")
        with self.assertRaises(ValueError):
            classify_babysit_verb("approve")

    def test_validate_babysit_command_enforces_job_fence_and_arguments(self):
        self.assertTrue(validate_babysit_command("hands/babysit queue --repo tiny-terminal/brain --max 20")["ok"])
        self.assertTrue(validate_babysit_command("hands/babysit audit tiny-terminal/brain 4607")["ok"])
        self.assertTrue(validate_babysit_command("hands/babysit injections --days 7 --max 25")["ok"])
        self.assertEqual(validate_babysit_command("hands/babysit merge")["kind"], "A")

        self.assertEqual(validate_babysit_command("hands/babysit sweep --max 10")["reason"], "job_only_verb")
        self.assertEqual(validate_babysit_command("hands/babysit audit invalid_slug 12")["reason"], "invalid_repo_slug")
        self.assertEqual(validate_babysit_command("hands/babysit audit tiny-terminal/brain 0")["reason"], "invalid_pr_number")
        self.assertEqual(validate_babysit_command("BABYSIT_MERGE=1 hands/babysit merge")["reason"], "env_override_forbidden")
        self.assertEqual(validate_babysit_command("hands/babysit queue; echo hi")["reason"], "chained_command_forbidden")
        self.assertEqual(validate_babysit_command("hands/babysit $(whoami)")["reason"], "unsupported_shell_syntax")

    def test_validate_payloads_and_exit_interpreter(self):
        sha = "a" * 40
        self.assertTrue(validate_babysit_payload("triage", {"repo": "tiny-terminal/brain", "number": 42})["ok"])
        self.assertTrue(validate_babysit_payload("merge", {"repo": "tiny-terminal/brain", "number": 42, "head_sha": sha})["ok"])

        bad = validate_babysit_payload("merge", {"repo": "bad", "number": True, "head_sha": "abcd", "extra": 1})
        self.assertFalse(bad["ok"])
        for err in ("unknown_fields", "invalid_repo", "invalid_number", "invalid_head_sha"):
            self.assertIn(err, bad["errors"])

        refused = interpret_babysit_exit(2, {"rule": "stale_head", "refused": "head_sha moved"})
        self.assertEqual(refused["outcome"], "refused")
        self.assertEqual(refused["reason"], "head_sha moved")
        with self.assertRaises(TypeError):
            interpret_babysit_exit(False)


if __name__ == "__main__":
    unittest.main()
