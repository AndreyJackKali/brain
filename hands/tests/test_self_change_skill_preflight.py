"""Regression tests for brain/skills/self-change/__init__.py preflight validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "self-change" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("self_change_skill_preflight_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class SelfChangeSkillPreflightTest(unittest.TestCase):
    def test_classify_merge_tier_matches_frozen_jailed_and_operator_paths(self) -> None:
        mod = _load_mod()
        self.assertEqual(mod.classify_merge_tier("brain/SOUL.md"), "self-merge")
        self.assertEqual(mod.classify_merge_tier("home/tools/hello/run.py"), "self-merge")
        self.assertEqual(mod.classify_merge_tier("docs/roadmap.md"), "self-merge")
        self.assertEqual(mod.classify_merge_tier("web/src/lib/presence.ts"), "operator-approval")
        self.assertEqual(mod.classify_merge_tier("hands/gh"), "operator-approval")
        self.assertEqual(mod.classify_merge_tier("evals/frozen.txt"), "frozen")
        self.assertEqual(mod.classify_merge_tier("core/src/index.ts"), "frozen")
        self.assertEqual(mod.classify_merge_tier("docs/governance.md"), "frozen")
        self.assertEqual(mod.classify_merge_tier("hands/lib/teeny_hands/hand/shadow.py"), "frozen")

    def test_validate_candidate_tree_refuses_dotgit_symlinks_frozen_and_caps(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            (root / "brain").mkdir(parents=True)
            (root / "brain" / "SOUL.md").write_text("hi\n", encoding="utf-8")
            ok = mod.validate_candidate_tree(root, ["brain/SOUL.md"], changed_lines=12)
            self.assertTrue(ok["ok"], ok)

            (root / ".git").mkdir()
            bad_git = mod.validate_candidate_tree(root, ["brain/SOUL.md"], changed_lines=12)
            self.assertFalse(bad_git["ok"])
            (root / ".git").rmdir()

            (root / "brain" / "link.md").symlink_to(root / "brain" / "SOUL.md")
            bad_link = mod.validate_candidate_tree(root, ["brain/link.md"], changed_lines=5)
            self.assertFalse(bad_link["ok"])

            bad_caps = mod.validate_candidate_tree(
                root,
                [f"brain/playbooks/p{i}.md" for i in range(101)],
                changed_lines=3001,
            )
            self.assertFalse(bad_caps["ok"])
            self.assertEqual(len(bad_caps["reasons"]), 2)

    def test_parse_stands_in_for_and_cli_stdio_guards(self) -> None:
        mod = _load_mod()
        parsed = mod.parse_stands_in_for("stands_in_for: gh open-pr title-cap — upstream rejects 80-char titles")
        self.assertEqual((parsed.hand, parsed.verb, parsed.rule), ("gh", "open-pr", "title-cap"))
        self.assertIn("80-char", parsed.why)

        for bad in ("gh open-pr", "BadHand verb rule — why", "gh open-pr rule —   ", "gh open-pr rule\x00 — why"):
            with self.assertRaises(ValueError):
                mod.parse_stands_in_for(bad)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(mod.main(["--classify", "brain/SOUL.md"]), 0)
        self.assertEqual(json.loads(buf.getvalue())["tier"], "self-merge")

        detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached.detach()
        with contextlib.redirect_stdout(detached):
            self.assertEqual(mod.main(["--classify", "brain/SOUL.md"]), 1)


if __name__ == "__main__":
    unittest.main()
