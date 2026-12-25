"""Safety tests for hands/lib/teeny_hands/gh/contributing.py pointer resolution."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.gh import contributing  # noqa: E402


class ContributingPointerSafetyTest(unittest.TestCase):
    def test_pointer_to_dotfile_directory_resolves_forbids(self):
        # `.lstrip("./")` previously stripped the leading dot of `.github/AI_POLICY.md`,
        # turning it into `github/AI_POLICY.md` and missing the forbidding file.
        files = {
            "CONTRIBUTING.md": "For AI agent rules, see .github/AI_POLICY.md.",
            ".github/AI_POLICY.md": "AI-generated pull requests are strictly forbidden.",
        }
        got = contributing.assess(files)
        self.assertTrue(got["forbids_ai"], got)
        self.assertEqual(got["verdict"], "forbids")

    def test_pointer_with_leading_dot_slash_to_dot_github_resolves_forbids(self):
        files = {
            "CONTRIBUTING.md": "For coding agents, refer to ./.github/CONTRIBUTING.md.",
            ".github/CONTRIBUTING.md": "We do not accept LLM or bot-generated code.",
        }
        got = contributing.assess(files)
        self.assertTrue(got["forbids_ai"], got)
        self.assertEqual(got["verdict"], "forbids")

    def test_multiple_pointers_in_one_sentence_check_all_targets(self):
        # `re.search` previously checked only the first filename (`CONTRIBUTING.md`,
        # skipped because `path == item["file"]` or silent `CODE_OF_CONDUCT.md`),
        # ignoring a second target (`AI_POLICY.md`) that forbids AI.
        files = {
            "CONTRIBUTING.md": "In CONTRIBUTING.md, for AI rules see CODE_OF_CONDUCT.md and AI_POLICY.md.",
            "CODE_OF_CONDUCT.md": "Be kind to everyone.",
            "AI_POLICY.md": "No AI-generated contributions are allowed.",
        }
        got = contributing.assess(files)
        self.assertTrue(got["forbids_ai"], got)
        self.assertEqual(got["verdict"], "forbids")

    def test_case_insensitive_pointer_target_resolves_forbids(self):
        files = {
            "CONTRIBUTING.md": "For AI-assisted contributions, read ai_policy.md.",
            "AI_POLICY.md": "AI-assisted pull requests are banned.",
        }
        got = contributing.assess(files)
        self.assertTrue(got["forbids_ai"], got)
        self.assertEqual(got["verdict"], "forbids")

    def test_transitive_pointer_chain_propagates_forbids(self):
        files = {
            "CONTRIBUTING.md": "For AI agent guidelines, see .github/CONTRIBUTING.md.",
            ".github/CONTRIBUTING.md": "AI rules are documented in .github/AI_POLICY.md.",
            ".github/AI_POLICY.md": "Never submit ChatGPT or Claude generated code.",
        }
        got = contributing.assess(files)
        self.assertTrue(got["forbids_ai"], got)
        self.assertEqual(got["verdict"], "forbids")

    def test_pointer_to_allowing_dot_github_policy_still_allows(self):
        files = {
            "CONTRIBUTING.md": "For AI agent rules, see .github/AI_POLICY.md.",
            ".github/AI_POLICY.md": "AI-assisted pull requests are welcome if disclosed.",
        }
        got = contributing.assess(files)
        self.assertFalse(got["forbids_ai"], got)
        self.assertEqual(got["verdict"], "allows")


if __name__ == "__main__":
    unittest.main()
