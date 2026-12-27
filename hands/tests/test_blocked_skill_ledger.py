"""Regression tests for brain/skills/blocked/__init__.py ledger validator and wake guards."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "blocked" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("blocked_skill_ledger_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class BlockedSkillLedgerTest(unittest.TestCase):
    def test_seed_pruning_own_entry_merge_and_default_six_hour_window(self) -> None:
        mod = _load_mod()
        seeded = mod.prune_and_merge_blocked(
            None,
            now_iso="2026-11-30T04:00:00Z",
            update={"what": "wallet check", "why": "no new tx"},
        )
        self.assertEqual(len(seeded), 2)
        self.assertEqual(seeded[1]["until"], "2026-11-30T10:00:00Z")

        after_expiry = mod.prune_and_merge_blocked(
            seeded,
            now_iso="2026-11-30T06:00:00Z",
            update={"what": "wallet check", "why": "still quiet", "until": "2026-11-30T12:30:00Z"},
        )
        self.assertEqual(len(after_expiry), 1)
        self.assertEqual(after_expiry[0]["what"], "wallet check")
        self.assertEqual(after_expiry[0]["until"], "2026-11-30T12:30:00Z")

    def test_rejects_impossible_dates_duplicates_and_early_wake_schedules(self) -> None:
        mod = _load_mod()
        bad = mod.validate_blocked_ledger(
            [
                {"what": "check a", "why": "cached", "until": "2026-02-30T00:00:00Z"},
                {"what": "Check  A", "why": "dup", "until": "2026-12-28T00:00:00Z"},
                {"what": "bad\u200bchar", "why": "bidi", "until": "2026-12-28T00:00:00Z"},
            ]
        )
        self.assertFalse(bad["ok"])
        self.assertEqual(len(bad["reasons"]), 3)

        ledger = [
            {"what": "pr queue", "why": "waiting review", "until": "2026-12-27T23:00:00Z"},
            {"what": "pulse cache", "why": "1h ttl", "until": "2026-12-27T22:00:00Z"},
        ]
        now = "2026-12-27T21:15:00Z"
        self.assertEqual(mod.soonest_until(ledger, now_iso=now), "2026-12-27T22:00:00Z")
        self.assertEqual(mod.idle_wake_summary(ledger, now_iso=now), "nothing to do: 2026-12-27T22:00:00Z")
        self.assertFalse(mod.can_schedule_wake_at("2026-12-27T21:45:00Z", ledger, now_iso=now))
        self.assertTrue(mod.can_schedule_wake_at("2026-12-27T22:00:00Z", ledger, now_iso=now))
        self.assertTrue(
            mod.can_schedule_wake_at("2026-12-27T21:20:00Z", ledger, now_iso=now, has_new_stimulus=True)
        )

    def test_cli_validation_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            ledger_file = Path(tmp) / "blocked.json"
            ledger_file.write_text(
                json.dumps([{"what": "upstream", "why": "cached", "until": "2026-12-28T01:00:00Z"}]),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.main(["--validate", str(ledger_file), "--now", "2026-12-28T00:00:00Z"])
            self.assertEqual(rc, 0)
            out = json.loads(buf.getvalue())
            self.assertTrue(out["ok"])
            self.assertEqual(out["soonest_until"], "2026-12-28T01:00:00Z")

            detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            detached.detach()
            with contextlib.redirect_stdout(detached):
                self.assertEqual(mod.main(["--validate", str(ledger_file)]), 1)


if __name__ == "__main__":
    unittest.main()
