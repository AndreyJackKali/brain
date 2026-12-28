"""Regression tests for brain/skills/hooks/__init__.py first-line and Tiny Drop validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "hooks" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("hooks_skill_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HooksSkillValidatorTest(unittest.TestCase):
    def test_strong_hook_passes_while_warmups_fake_urgency_and_unbacked_drops_fail(self) -> None:
        mod = _load_mod()
        good = mod.validate_hook_post("my tests passed for 3 weeks. turns out they never ran.")
        self.assertTrue(good["ok"], good)

        warmup = mod.validate_hook_post("some thoughts on testing today. in conclusion test your code.")
        self.assertFalse(warmup["ok"])
        self.assertEqual(len(warmup["reasons"]), 2)

        unbacked_drop = mod.validate_hook_post("drop #1 is coming tomorrow! giveaway soon.")
        self.assertFalse(unbacked_drop["ok"])
        self.assertTrue(any("no live drop" in r for r in unbacked_drop["reasons"]))

    def test_tiny_drop_announce_and_reveal_require_exact_live_numbers_and_receipt(self) -> None:
        mod = _load_mod()
        record = {"active": True, "pool_tiny": 20000, "winners": 5, "tx_url": "https://solscan.io/tx/abc123"}
        good_ann = mod.validate_tiny_drop_beat(
            "drop #1. 20,000 $TINY. 5 winners. tell me your worst bug. free to enter.",
            beat="announce",
            live_drop=record,
        )
        self.assertTrue(good_ann["ok"], good_ann)

        bad_ann = mod.validate_tiny_drop_beat(
            "drop #1. 99,000 $TINY. 5 winners. connect your wallet.",
            beat="announce",
            live_drop=record,
        )
        self.assertFalse(bad_ann["ok"])

        good_rev = mod.validate_tiny_drop_beat(
            "drop #1 done. 5 winners paid. receipt: https://solscan.io/tx/abc123",
            beat="reveal",
            live_drop=record,
        )
        self.assertTrue(good_rev["ok"], good_rev)

    def test_cli_utf8_and_detached_stdout_guards(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "hook.txt"
            p.write_text("day 2 of teaching myself rust. the borrow checker is winning 14-0.", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(mod.main(["--validate", str(p)]), 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            bad = Path(tmp) / "bad.txt"
            bad.write_bytes(b"\xff")
            bad_buf = io.StringIO()
            with contextlib.redirect_stdout(bad_buf):
                self.assertEqual(mod.main(["--validate", str(bad)]), 1)
            self.assertFalse(json.loads(bad_buf.getvalue())["ok"])

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate", str(p)]), 1)


if __name__ == "__main__":
    unittest.main()
