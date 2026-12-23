"""Edge-case regression tests for hands/lib/teeny_hands/chart/cli.py."""
from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands.chart import cli


class ChartCliEdgeTest(unittest.TestCase):
    def test_coin_refuses_non_ascii_unicode_letters_and_digits(self) -> None:
        for bad in ("t\u00efny", "coin\u0661", "\u65e5\u672c\u8a9e", "tiny\u00b2"):
            with self.assertRaises(argparse.ArgumentTypeError, msg=repr(bad)):
                cli._coin(bad)
        self.assertEqual(cli._coin("tiny-humans_ai"), "tiny-humans_ai")

    def test_days_refuses_non_ascii_digits_underscores_and_non_ints_with_argument_type_error(self) -> None:
        for bad in ("\u0667", "1_4", "+7", " 7 ", "abc", "", "3"):
            with self.assertRaises(argparse.ArgumentTypeError, msg=repr(bad)):
                cli._days(bad)
        for ok in (1, 7, 14, 30, 90, 180, 365):
            self.assertEqual(cli._days(str(ok)), ok)


if __name__ == "__main__":
    unittest.main()
