"""Fail-closed safety and state-corruption tests for teeny_hands.runway."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))

from teeny_hands import hand, runway  # noqa: E402

T0 = 1_789_369_200.0
DAY = 86400.0


class RunwaySafetyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "secrets").mkdir()
        (self.root / "state").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("RUNWAY=1\n", encoding="utf-8")
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None

    def write_state(self, raw: str | dict) -> None:
        text = raw if isinstance(raw, str) else json.dumps(raw)
        (self.root / "state" / "runway.json").write_text(text, encoding="utf-8")

    def test_tiers_rejects_nan_inf_and_malformed_tables(self):
        for body in (
            "[tiers.low]\nbelow_days = nan\n",
            "[tiers.low]\nbelow_days = inf\n",
            "[tiers.low]\nbelow_days = -inf\n",
            'tiers = "not-a-table"\n',
            '[tiers]\nlow = "not-a-table"\n',
            "not valid toml [\n",
        ):
            with self.subTest(body=body):
                cfg = self.root / "bad.toml"
                cfg.write_text(body, encoding="utf-8")
                with self.assertRaises(hand.HandError):
                    runway.tiers(cfg)
        with self.assertRaises(hand.HandError):
            runway.tiers(self.root / "missing.toml")

    def test_tier_for_fails_closed_on_nan_inf_and_bad_types(self):
        table = runway.tiers()
        for bad in (float("nan"), float("inf"), float("-inf"), True, "10"):
            with self.subTest(days=bad):
                got = runway.tier_for(bad, table)  # type: ignore[arg-type]
                self.assertIsNotNone(got)
                self.assertEqual(got["name"], "low")

    def test_corrupt_or_non_finite_state_fails_closed_without_crashing(self):
        bad_states = (
            '{"at": NaN, "days": 500, "tier": null}',
            '{"at": Infinity, "days": 500, "tier": null}',
            '{"at": "corrupt", "days": 500, "tier": null}',
            json.dumps({"at": str(T0), "days": 500, "tier": None}),
            json.dumps({"at": T0}),
            json.dumps({"at": T0, "tier": None}),
            json.dumps({"at": T0, "days": "500", "tier": None}),
            json.dumps({"at": T0 + 10 * DAY, "days": 500, "tier": None}),
            json.dumps({"at": T0, "days": "bad", "tier": "low"}),
            json.dumps({"at": T0, "days": True, "tier": None}),
        )
        for raw in bad_states:
            with self.subTest(raw=raw):
                self.write_state(raw)
                lim = runway.limits()
                self.assertEqual(lim["tier"], "low")
                self.assertFalse(lim["media"])
                self.assertIsNotNone(runway.header_line())

    def test_explicit_null_days_for_zero_burn_week_stays_uncut(self):
        self.write_state({"at": T0, "days": None, "tier": None})
        lim = runway.limits()
        self.assertIsNone(lim["tier"])
        self.assertTrue(lim["media"])
        self.assertIsNone(lim["evolve_candidates"])

    def test_unknown_or_tampered_tier_never_fails_open(self):
        # Unknown tier name in runway.json must fail closed, never return UNCUT.
        self.write_state({"at": T0, "days": 500.0, "tier": "removed_tier"})
        lim = runway.limits()
        self.assertEqual(lim["tier"], "low")
        self.assertFalse(lim["media"])
        self.assertIn("invalid", lim["why"])

        # Null tier with days in critical territory must enforce critical.
        self.write_state({"at": T0, "days": 2.0, "tier": None})
        lim = runway.limits()
        self.assertEqual(lim["tier"], "critical")
        self.assertEqual(lim["evolve_candidates"], 1)

        # Stored 'low' tier with days in critical territory must pick stricter critical.
        self.write_state({"at": T0, "days": 2.0, "tier": "low"})
        lim = runway.limits()
        self.assertEqual(lim["tier"], "critical")

    def test_cap_candidates_rejects_bool_and_negative(self):
        for bad in (True, False, -1, "2"):
            with self.assertRaises(hand.HandError):
                runway.cap_candidates(bad)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
