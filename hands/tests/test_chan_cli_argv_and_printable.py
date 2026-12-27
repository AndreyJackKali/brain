"""Regression tests for hands/lib/teeny_hands/chan/cli.py argv contract, strict UTF-8 stderr, and printable boards."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import unittest

from chan.support import Scratch, op
from teeny_hands.chan import cli


class ChanCliArgvAndPrintableTest(Scratch):
    def run_raw(self, argv: object, *, strict_stderr: bool = False) -> tuple[int, dict]:
        out = io.StringIO()
        raw_err = io.BytesIO()
        err = io.TextIOWrapper(raw_err, encoding="utf-8", errors="strict") if strict_stderr else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)  # type: ignore[arg-type]
        if strict_stderr:
            err.flush()
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 1, f"expected one JSON line, got {out.getvalue()!r}")
        return code, json.loads(lines[0])

    def test_main_rejects_non_sequence_or_non_string_argv_and_strict_stderr_surrogates(self) -> None:
        for bad_argv in ("boards", None, 42, [None], ["catalog", 123], ["\udcff"], ["sparks", "\ud800"]):
            with self.subTest(argv=repr(bad_argv)):
                code, payload = self.run_raw(bad_argv, strict_stderr=True)
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/chan"})

        code, payload = self.run_raw(("boards",))
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])

    def test_bounded_rejects_non_strings_and_overlong_zero_padded_digits(self) -> None:
        parse_max = cli._bounded(1, 50, "--max")
        for bad in (None, 15, True, "0" * 100 + "15"):
            with self.subTest(bad=repr(bad)[:40]):
                with self.assertRaises(argparse.ArgumentTypeError):
                    parse_max(bad)  # type: ignore[arg-type]

    def test_boards_flag_rejects_unicode_separators_zero_width_and_non_strings(self) -> None:
        self.catalog("x", op(1))
        with self.assertRaises(argparse.ArgumentTypeError):
            cli._boards(None)  # type: ignore[arg-type]
        with self.assertRaises(argparse.ArgumentTypeError):
            cli._seed(None)  # type: ignore[arg-type]

        for bad in ("\u2028x", "x\u2029", "x\u200b", "x\ufeff", "x,\u200bsci"):
            with self.subTest(bad=repr(bad)):
                code, payload = self.run_raw(["sparks", "--boards", bad])
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/chan"})


if __name__ == "__main__":
    unittest.main()
