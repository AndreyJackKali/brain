"""Security and validation tests for teeny_hands.rent.settings."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parent.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.rent import settings  # noqa: E402


class RentSettingsSafetyTest(unittest.TestCase):
    def test_rejects_non_mapping_and_non_string_values_including_zero_and_bool(self) -> None:
        for bad_env in (None, [], "RENT_OPEN_MAX=1", 42):
            with self.subTest(env=bad_env), self.assertRaises(settings.SettingsError):
                settings.load(bad_env)  # type: ignore[arg-type]

        # Previously integer 0 or False fell through `or ""` into non-zero defaults.
        for key, bad_val in (
            ("RENT_MAX_PER_DAY_USD", 0),
            ("RENT_MAX_PER_MONTH_USD", 0),
            ("RENT_MAX_PER_BOUNTY_USD", 20),
            ("RENT_OPEN_MAX", False),
            ("RENT_OPEN_MAX", True),
            ("RENT_AUTO_ACCEPT_HOURS", 0),
        ):
            with self.subTest(key=key, val=bad_val), self.assertRaises(settings.SettingsError):
                settings.load({key: bad_val})  # type: ignore[dict-item]

        with self.assertRaises(settings.SettingsError):
            settings.check({"RENTAHUMAN_API_KEY": True})  # type: ignore[dict-item]

    def test_amount_rejects_scientific_notation_underscores_unicode_negzero_and_dos(self) -> None:
        base_env = {
            "RENT_MAX_PER_BOUNTY_USD": "1",
            "RENT_MAX_PER_DAY_USD": "50",
            "RENT_MAX_PER_MONTH_USD": "100",
        }
        format_bad = (
            "1e10000000",
            "0e9999999",
            "1e2",
            "1E+1",
            "1_0",
            "+10",
            "NaN",
            "Infinity",
            "٥",
            "1" + "0" * 40,
            "1.",
            ".",
        )
        for bad in format_bad:
            with self.subTest(raw=bad), self.assertRaises(settings.SettingsError) as caught:
                settings.load({**base_env, "RENT_MAX_PER_DAY_USD": bad})
            self.assertIn("is not a number", str(caught.exception))

        for bad in ("-0", "-0.00", "-5"):
            with self.subTest(raw=bad), self.assertRaises(settings.SettingsError) as caught:
                settings.load({**base_env, "RENT_MAX_PER_DAY_USD": bad})
            self.assertIn("above zero", str(caught.exception))

        with self.assertRaises(settings.SettingsError) as caught:
            settings.load({**base_env, "RENT_MAX_PER_DAY_USD": "10.001"})
        self.assertIn("more than two decimals", str(caught.exception))

        found = settings.load({"RENT_MAX_PER_DAY_USD": "0", "RENT_MAX_PER_MONTH_USD": "0.00"})
        self.assertFalse(found.on)
        found2 = settings.load({"RENT_MAX_PER_BOUNTY_USD": ".50", "RENT_MAX_PER_DAY_USD": "10.25",
                                "RENT_MAX_PER_MONTH_USD": "20"})
        self.assertEqual((found2.per_bounty_cents, found2.per_day_cents, found2.per_month_cents), (50, 1025, 2000))

    def test_count_rejects_oversized_digit_strings_underscores_unicode_and_plus(self) -> None:
        for bad in ("1_0", "+3", "٥", "3.0"):
            with self.subTest(raw=bad), self.assertRaises(settings.SettingsError) as caught:
                settings.load({"RENT_OPEN_MAX": bad})
            self.assertIn("whole number", str(caught.exception))

        for bad in ("-1", "0"):
            with self.subTest(raw=bad), self.assertRaises(settings.SettingsError) as caught:
                settings.load({"RENT_OPEN_MAX": bad})
            self.assertIn("above zero", str(caught.exception))

        with self.assertRaises(settings.SettingsError) as caught:
            settings.load({"RENT_OPEN_MAX": "9" * 5000})
        self.assertIn("ceiling", str(caught.exception))

        # Zero is allowed for RENT_AUTO_ACCEPT_HOURS (never auto-accept).
        found = settings.load({"RENT_AUTO_ACCEPT_HOURS": "0000"})
        self.assertEqual(found.auto_accept_hours, 0)
        with self.assertRaises(settings.SettingsError) as caught:
            settings.load({"RENT_AUTO_ACCEPT_HOURS": "9" * 5000})
        self.assertIn("ceiling", str(caught.exception))

    def test_day_cap_above_month_cap_is_rejected_when_on(self) -> None:
        with self.assertRaises(settings.SettingsError) as caught:
            settings.load({
                "RENT_MAX_PER_BOUNTY_USD": "10",
                "RENT_MAX_PER_DAY_USD": "100",
                "RENT_MAX_PER_MONTH_USD": "50",
            })
        self.assertIn("RENT_MAX_PER_DAY_USD", str(caught.exception))
        self.assertIn("RENT_MAX_PER_MONTH_USD", str(caught.exception))

        # Off switches still work regardless of the other cap.
        off_day = settings.load({"RENT_MAX_PER_DAY_USD": "0", "RENT_MAX_PER_MONTH_USD": "50"})
        self.assertFalse(off_day.on)
        off_month = settings.load({"RENT_MAX_PER_DAY_USD": "100", "RENT_MAX_PER_MONTH_USD": "0"})
        self.assertFalse(off_month.on)


if __name__ == "__main__":
    unittest.main()
