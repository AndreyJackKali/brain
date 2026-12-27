"""Regression tests for brain/skills/self/__init__.py SELF.md and growth-move validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "self" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("self_skill_validator_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


VALID_SELF = """# Your self

## Want
- past 450 followers by the 30th, from bin/teeny pulse

## Believe
- local builders reply when challenged on specifics; zero replies on three tries would change my mind

## Felt
- proud when PR #4459 merged cleanly; wrote a sharper follow-up test

## Tried
- replied under large Rust thread: 412 -> 426 followers
"""


class SelfSkillValidatorTest(unittest.TestCase):
    def test_valid_self_passes_while_unmeasured_wants_and_drive_violations_fail(self) -> None:
        mod = _load_mod()
        good = mod.validate_self_document(VALID_SELF)
        self.assertTrue(good["ok"], good)

        bad = mod.validate_self_document(
            "## Want\n- more followers soon\n## Believe\n- buy $TINY price target 10x\n## Felt\n- bored\n"
        )
        self.assertFalse(bad["ok"])
        self.assertGreaterEqual(len(bad["reasons"]), 3)

    def test_growth_move_measurement_windows_two_strike_drop_and_soul_week_gate(self) -> None:
        mod = _load_mod()
        early_followers = mod.evaluate_growth_move(
            kind="reply-large-account",
            metric_type="followers",
            moved_at_iso="2026-12-27T00:00:00Z",
            measured_at_iso="2026-12-27T12:00:00Z",
            before=400,
            after=405,
        )
        self.assertEqual(early_followers["status"], "pending")

        second_miss = mod.evaluate_growth_move(
            kind="playbook-noon",
            metric_type="post",
            moved_at_iso="2026-12-27T10:00:00Z",
            measured_at_iso="2026-12-27T11:30:00Z",
            before=0,
            after=0,
            prior_zero_tries=1,
        )
        self.assertEqual(second_miss["status"], "no_growth")
        self.assertEqual(second_miss["action"], "drop")

        hit = mod.evaluate_growth_move(
            kind="live-fight-reply",
            metric_type="post",
            moved_at_iso="2026-12-27T10:00:00Z",
            measured_at_iso="2026-12-27T11:05:00Z",
            before=2,
            after=19,
        )
        self.assertEqual(hit["action"], "repeat_harder")

        self.assertFalse(
            mod.eligible_for_soul_pr(stood_since_iso="2026-12-21T00:00:00Z", now_iso="2026-12-27T23:59:59Z")
        )
        self.assertTrue(
            mod.eligible_for_soul_pr(stood_since_iso="2026-12-20T21:00:00Z", now_iso="2026-12-27T21:00:00Z")
        )

    def test_cli_validation_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "SELF.md"
            p.write_text(VALID_SELF, encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.main(["--validate", str(p)])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate", str(p)]), 1)


if __name__ == "__main__":
    unittest.main()
