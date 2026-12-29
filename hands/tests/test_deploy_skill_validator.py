"""Tests for teeny_hands.deploy_skillcheck validator."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.deploy_skillcheck import (  # noqa: E402
    DEFAULT_DEPLOY_ROOT,
    MAX_DEPLOY_LIST,
    SITE_FOLDERS,
    classify_deploy_verb,
    interpret_deploy_exit,
    resolve_publish_folder,
    validate_deploy_command,
)


class DeploySkillValidatorTests(unittest.TestCase):
    def test_verb_classification_and_constants(self):
        self.assertEqual(MAX_DEPLOY_LIST, 100)
        self.assertEqual(SITE_FOLDERS, ("site", "public", "dist", "docs"))
        self.assertEqual(DEFAULT_DEPLOY_ROOT, "state/sites/")
        self.assertEqual(classify_deploy_verb("publish"), "A")
        self.assertEqual(classify_deploy_verb("list"), "R")
        self.assertEqual(classify_deploy_verb("unpublish"), "O")
        with self.assertRaises(ValueError):
            classify_deploy_verb("rollback")

    def test_validate_deploy_command_blocks_unpublish_and_validates_job(self):
        pub = validate_deploy_command("hands/deploy publish job-42")
        self.assertTrue(pub["ok"])
        self.assertEqual(pub["job"], "job-42")
        self.assertTrue(validate_deploy_command("hands/deploy list --max 15")["ok"])

        self.assertEqual(
            validate_deploy_command("hands/deploy unpublish demo --note 'expired'")["reason"],
            "operator_only_verb",
        )
        self.assertEqual(validate_deploy_command("hands/deploy publish ../escape")["reason"], "invalid_publish_job")
        self.assertEqual(validate_deploy_command("hands/deploy list --max 0")["reason"], "invalid_max_limit")
        self.assertEqual(validate_deploy_command("DEPLOY_ROOT=/tmp hands/deploy list")["reason"], "env_override_forbidden")

    def test_resolve_publish_folder_priority_and_exit_interpreter(self):
        self.assertEqual(resolve_publish_folder(["docs", "dist", "public"]), "public")
        self.assertEqual(resolve_publish_folder(["docs/", "site/"]), "site")
        self.assertIsNone(resolve_publish_folder(["src", "build"]))

        ok = interpret_deploy_exit(0, {"url": "https://demo.teeny.site"})
        self.assertEqual(ok["url"], "https://demo.teeny.site")
        refused = interpret_deploy_exit(2, {"rule": "static_only", "refused": "executable script detected"})
        self.assertEqual(refused["outcome"], "refused")
        self.assertEqual(refused["reason"], "executable script detected")


if __name__ == "__main__":
    unittest.main()
