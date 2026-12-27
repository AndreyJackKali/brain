"""Regression tests for teeny_hands.chan package readers, negative-slice/bool guards, and python -m entrypoint."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import teeny_hands.chan as chan
from chan.support import Scratch, op
from teeny_hands import hand

LIBS_DIR = Path(__file__).resolve().parents[1] / "lib"


class ChanPackageAndMainTest(Scratch):
    def test_python_dash_m_teeny_hands_chan_runs_cli_contract(self) -> None:
        env = {**os.environ, "PYTHONPATH": str(LIBS_DIR), "TEENY_ROOT": str(self.root)}
        proc = subprocess.run(
            [sys.executable, "-m", "teeny_hands.chan", "boards"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), 1)
        payload = json.loads(lines[0])
        self.assertTrue(payload["ok"])
        self.assertTrue(any(item["board"] == "x" for item in payload["boards"]))

    def test_package_readers_reject_negative_zero_boolean_and_out_of_range_bounds(self) -> None:
        self.catalog("x", op(1), op(2, com="another long mysterious conspiracy under the city park"))
        self.thread("x", 1, op(1), {"no": 2, "resto": 1, "com": "first clean reply from the bureau"})

        for bad_max in (-1, -5, 0, True, False, 51, "5"):
            with self.subTest(fn="catalog", max_results=repr(bad_max)):
                with self.assertRaises(hand.HandError):
                    chan.catalog("x", bad_max)  # type: ignore[arg-type]

        for bad_posts in (-1, 0, True, False, 101, "10"):
            with self.subTest(fn="thread", max_posts=repr(bad_posts)):
                with self.assertRaises(hand.HandError):
                    chan.thread("x", 1, bad_posts)  # type: ignore[arg-type]

        for bad_sparks in (-1, 0, True, False, 21, "3"):
            with self.subTest(fn="sparks", max_results=repr(bad_sparks)):
                with self.assertRaises(hand.HandError):
                    chan.sparks("x", bad_sparks)  # type: ignore[arg-type]

        for bad_pool in (-1, 0, True, False, 201, "40"):
            with self.subTest(fn="sparks_pool", per_board=repr(bad_pool)):
                with self.assertRaises(hand.HandError):
                    chan.sparks("x", 2, per_board=bad_pool)  # type: ignore[arg-type]

    def test_package_sparks_validates_seed_and_boards_and_returns_valid_json(self) -> None:
        self.catalog("x", op(1), op(2, com="pigeons transmit coordinates from the clocktower at dusk"))
        self.thread("x", 1, op(1))
        for bad_seed in ("", "   ", "\ud800", "a\u2028b", "a\u200bb", "s" * 129, 123):
            with self.subTest(seed=repr(bad_seed)):
                with self.assertRaises(hand.HandError):
                    chan.sparks("x", 1, seed=bad_seed)  # type: ignore[arg-type]

        for bad_boards in ("", "   ", "x,,sci", "x\u200b", "x\ud800", 123):
            with self.subTest(boards=repr(bad_boards)):
                with self.assertRaises(hand.HandError):
                    chan.sparks(bad_boards, 1)  # type: ignore[arg-type]

        got_boards = chan.boards()
        self.assertTrue(got_boards["boards"])
        got_cat = chan.catalog("x", 1)
        self.assertEqual(len(got_cat["threads"]), 1)
        got_thr = chan.thread("x", 1, 1)
        self.assertEqual(len(got_thr["posts"]), 1)
        got_sparks = chan.sparks("x", 1, seed="seed-806")
        self.assertEqual(got_sparks["seed"], "seed-806")
        self.assertEqual(len(got_sparks["sparks"]), 1)
        json.dumps(got_sparks, ensure_ascii=False).encode("utf-8")


if __name__ == "__main__":
    unittest.main()
