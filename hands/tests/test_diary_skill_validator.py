"""Regression tests for brain/skills/diary/__init__.py workdir, caps, and secret validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "diary" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("diary_skill_validator_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DiarySkillValidatorTest(unittest.TestCase):
    def test_valid_mind_entries_pass_while_code_owned_paths_and_dotgit_fail(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            (diary / "mind").mkdir(parents=True)
            (diary / "mind" / "week-1.md").write_text("# What I built\nPlain words.\n", encoding="utf-8")

            res = mod.validate_diary_workdir(
                diary,
                changed_paths=["mind/week-1.md"],
                message="mind: what i built this week",
            )
            self.assertTrue(res["ok"], res)
            self.assertEqual((res["files"], res["lines"]), (1, 2))

            (diary / "receipts").mkdir()
            (diary / "receipts" / "fake.json").write_text("{}\n", encoding="utf-8")
            bad_path = mod.validate_diary_workdir(diary, changed_paths=["receipts/fake.json"])
            self.assertFalse(bad_path["ok"])
            self.assertIn("code-owned", bad_path["reasons"][0])

            (diary / ".git").mkdir()
            bad_git = mod.validate_diary_workdir(diary, changed_paths=["mind/week-1.md"])
            self.assertFalse(bad_git["ok"])

    def test_refuses_symlinks_binary_files_secret_tokens_and_file_or_line_caps(self) -> None:
        mod = _load_mod()
        fake_gh_tok = "ghp_" + ("A1b2C3d4E5" * 3)
        self.assertIn("github-token", mod.looks_like_secret(f"token={fake_gh_tok}"))

        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            (diary / "mind").mkdir(parents=True)
            (diary / "mind" / "bin.md").write_bytes(b"hello\x00world")
            (diary / "mind" / "leak.md").write_text(f"my key is {fake_gh_tok}\n", encoding="utf-8")
            res = mod.validate_diary_workdir(diary, changed_paths=["mind/bin.md", "mind/leak.md"])
            self.assertFalse(res["ok"])
            self.assertEqual(len(res["reasons"]), 2)

        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            (diary / "mind").mkdir(parents=True)
            paths: list[str] = []
            for idx in range(21):
                rel = f"mind/p{idx}.md"
                (diary / rel).write_text("line\n" * 100, encoding="utf-8")
                paths.append(rel)
            capped = mod.validate_diary_workdir(diary, changed_paths=paths)
            self.assertFalse(capped["ok"])
            self.assertEqual(len(capped["reasons"]), 2)

    def test_cli_validation_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            diary = Path(tmp) / "diary"
            (diary / "mind").mkdir(parents=True)
            (diary / "mind" / "note.md").write_text("clean entry\n", encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.main(["--validate-dir", str(diary), "--message", "mind: add note"])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate-dir", str(diary)]), 1)


if __name__ == "__main__":
    unittest.main()
