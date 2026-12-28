"""Tests for teeny_hands.upstream_skillcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.upstream_skillcheck import (  # noqa: E402
    MAX_CHANGELOG_LINE_CHARS,
    MAX_CHANGELOG_LINES,
    MAX_WHY_CHARS,
    classify_upstream_verb,
    compare_openclaw_versions,
    is_valid_openclaw_version,
    validate_upstream_command,
    validate_upstream_propose_payload,
    validate_upstream_releases_report,
)


class UpstreamSkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_version_helpers(self):
        self.assertEqual((MAX_CHANGELOG_LINES, MAX_CHANGELOG_LINE_CHARS, MAX_WHY_CHARS), (40, 300, 1500))
        self.assertEqual(classify_upstream_verb("releases"), "R")
        self.assertEqual(classify_upstream_verb("propose"), "A")
        self.assertTrue(is_valid_openclaw_version("2026.12.28"))
        self.assertFalse(is_valid_openclaw_version("2026.12.28\n"))
        self.assertFalse(is_valid_openclaw_version("^2026.12.28"))
        self.assertEqual(compare_openclaw_versions("2026.12.10", "2026.12.2"), 1)

    def test_validate_upstream_command_fences(self):
        self.assertTrue(validate_upstream_command("hands/upstream releases")["ok"])
        self.assertEqual(validate_upstream_command("hands/upstream propose")["kind"], "A")
        self.assertEqual(validate_upstream_command("hands/upstream propose # --help")["reason"], "unsupported_shell_syntax")
        self.assertEqual(validate_upstream_command("hands/upstream releases --json")["reason"], "unexpected_argument")
        self.assertEqual(validate_upstream_command("DRY_RUN=0 hands/upstream propose")["reason"], "env_override_forbidden")

    def test_validate_propose_payload_and_releases_report(self):
        self.assertTrue(
            validate_upstream_propose_payload({"version": "2026.12.28", "why": "Fixes gateway reconnect"})["ok"]
        )
        bad = validate_upstream_propose_payload({"version": "2026.12.28\n", "why": "x" * 1501, "extra": True})
        self.assertFalse(bad["ok"])
        for err in ("unknown_fields", "invalid_version", "invalid_why"):
            self.assertIn(err, bad["errors"])

        rep = validate_upstream_releases_report({
            "pin": "2026.11.10",
            "latest": "2026.12.28",
            "newer": True,
            "changelog": ["Security fix in WebSocket framing"],
        })
        self.assertTrue(rep["ok"])


if __name__ == "__main__":
    unittest.main()
