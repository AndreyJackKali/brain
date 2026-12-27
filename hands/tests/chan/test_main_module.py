"""Regression tests for teeny_hands.chan.__main__.run argv bounds and closed/missing stream guards."""
from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parents[1]
LIB_DIR = TESTS_DIR.parent / "lib"
for p in (str(LIB_DIR), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import teeny_hands.chan.__main__ as chan_main  # noqa: E402
from chan.support import Scratch  # noqa: E402


class ChanMainModuleTest(Scratch):
    def test_run_rejects_non_sequences_oversized_argv_and_invisible_fillers(self) -> None:
        self.assertTrue(hasattr(chan_main, "run"), "chan.__main__ must expose run(argv)")
        bad_cases = (
            "boards",
            b"boards",
            bytearray(b"boards"),
            range(2),
            ["boards"] * 33,
            [123],
            ["catalog", "x\u200b"],
            ["sparks", "--seed", "s\u3164"],
        )
        for bad in bad_cases:
            with self.subTest(argv=repr(bad)):
                out = io.StringIO()
                with mock.patch.object(sys, "stdout", out):
                    code = chan_main.run(bad)  # type: ignore[arg-type]
                self.assertEqual(code, 1)
                payload = json.loads(out.getvalue().strip())
                self.assertFalse(payload["ok"])

    def test_run_handles_closed_or_missing_stdio_streams_and_keyboard_interrupt(self) -> None:
        self.assertTrue(hasattr(chan_main, "run"), "chan.__main__ must expose run(argv)")
        out = io.StringIO()
        with mock.patch.object(sys, "stdout", out):
            self.assertEqual(chan_main.run(["boards"]), 0)
        self.assertTrue(json.loads(out.getvalue().strip())["ok"])

        closed_out = io.StringIO()
        closed_out.close()
        closed_err = io.StringIO()
        closed_err.close()
        with mock.patch.object(sys, "stdout", closed_out), mock.patch.object(sys, "stderr", closed_err):
            self.assertEqual(chan_main.run(["boards"]), 1)
            self.assertEqual(chan_main.run([]), 1)

        with mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
            self.assertEqual(chan_main.run(["boards"]), 1)
            self.assertEqual(chan_main.run([]), 1)

        with mock.patch.object(chan_main, "main", side_effect=KeyboardInterrupt):
            self.assertEqual(chan_main.run(["boards"]), 130)


if __name__ == "__main__":
    unittest.main()
