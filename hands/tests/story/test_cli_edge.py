"""Edge-case regression tests for hands/lib/teeny_hands/story/cli.py."""
from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from teeny_hands.story import cli


class StoryCliEdgeTest(unittest.TestCase):
    def test_bounded_rejects_non_ascii_digits_underscores_and_non_ints_with_argument_type_error(self) -> None:
        parse = cli._bounded(1, 168, "--hours")
        for bad in ("\u0662\u0664", "2_4", "+24", " 24 ", "abc", "", "0", "169", "-1"):
            with self.assertRaises(argparse.ArgumentTypeError, msg=repr(bad)):
                parse(bad)
        self.assertEqual(parse("1"), 1)
        self.assertEqual(parse("168"), 168)


if __name__ == "__main__":
    unittest.main()
