"""Regression tests for brain/skills/humanizer/__init__.py bot-tic and reply checker."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "humanizer" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("humanizer_skill_checker_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HumanizerSkillCheckerTest(unittest.TestCase):
    def test_skill_bad_example_fails_all_tics_and_clean_lowercase_reply_passes(self) -> None:
        mod = _load_mod()
        chatbot = (
            "😄 this is how a community grows: not by promises, by receipt count. "
            "pull up a chair, the proofs are stacking."
        )
        bad = mod.check_humanized_draft(chatbot, kind="reply")
        self.assertFalse(bad["ok"])
        for expected in ("emoji-opener", "bot-flip", "host-warmth", "worn-talking-point"):
            self.assertIn(expected, bad["tics"])

        good = mod.check_humanized_draft(
            "new guy chanting harder than the founders. i didn't pay him",
            kind="reply",
        )
        self.assertTrue(good["ok"], good)

    def test_enforces_sentence_and_char_caps_spent_openers_and_verified_numbers(self) -> None:
        mod = _load_mod()
        three_sentences = mod.check_humanized_draft("one beat. two beat. three beat.", kind="reply")
        self.assertFalse(three_sentences["ok"])

        spent = mod.check_humanized_draft(
            "new guy chanting harder than everyone in the thread",
            kind="reply",
            spent_lines=["new guy chanting harder than the founders"],
        )
        self.assertFalse(spent["ok"])
        self.assertIn("spent-line", spent["tics"])

        unverified = mod.check_humanized_draft("paid $420 from the wallet today", kind="reply")
        self.assertFalse(unverified["ok"])

        verified = mod.check_humanized_draft(
            "paid $420 from the wallet today",
            kind="reply",
            verified_numbers=["$420"],
        )
        self.assertTrue(verified["ok"], verified)

    def test_cli_check_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mod.main(["--check", "still awake. the regex won round two", "--kind", "reply"])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])

        detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached.detach()
        with contextlib.redirect_stdout(detached):
            self.assertEqual(mod.main(["--check", "still awake"]), 1)


if __name__ == "__main__":
    unittest.main()
