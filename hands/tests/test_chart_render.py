"""Tests for chart.render edge cases: overflowing/bool/malformed candles and path_for validation."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand
from teeny_hands.chart import render

T0 = 1789369200.0


class ChartRenderEdgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_render_refuses_overflowing_ints_booleans_and_bad_rows(self) -> None:
        cases = [
            [(1, 10**310, 10**310, 10**310, 10**310)],
            [(1, True, True, False, True)],
            [(1, "1.0", 2.0, 0.5, 1.5)],
            [(1, 1.0, 2.0)],
        ]
        for bad in cases:
            path = render.path_for("tiny", 7)
            with self.assertRaises(hand.Refused, msg=repr(bad)):
                render.render(bad, path)
            self.assertFalse(path.exists())

    def test_path_for_refuses_path_traversal_and_invalid_days(self) -> None:
        for bad_coin in ("", "../escape", "a/b", "a\\b", "..", "tiny.png"):
            with self.assertRaises(hand.Refused, msg=bad_coin):
                render.path_for(bad_coin, 7)
        for bad_days in (True, False, 0, -1):
            with self.assertRaises(hand.Refused, msg=repr(bad_days)):
                render.path_for("tiny", bad_days)
        valid = render.path_for("tiny-humans_1", 7)
        self.assertEqual(valid.parent, self.root / "state" / "media" / "chart")


if __name__ == "__main__":
    unittest.main()
