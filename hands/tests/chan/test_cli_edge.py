"""Edge-case regression tests for hands/lib/teeny_hands/chan/cli.py."""
from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from teeny_hands.chan import cli


class ChanCliEdgeTest(unittest.TestCase):
    def test_bounded_rejects_non_ascii_digits_underscores_and_non_ints_with_argument_type_error(self) -> None:
        parse = cli._bounded(1, 50, "--max")
        for bad in ("\u0665", "1_0", "+5", " 5 ", "abc", "", "0", "51", "-1"):
            with self.assertRaisesRegex(argparse.ArgumentTypeError, r"^--max is 1\.\.50$", msg=repr(bad)):
                parse(bad)
        self.assertEqual(parse("1"), 1)
        self.assertEqual(parse("50"), 50)


if __name__ == "__main__":
    unittest.main()
