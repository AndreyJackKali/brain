"""Regression tests for chan.cli _ChanParser help/stderr contract, allow_abbrev=False, and strict bounds."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import unittest

from chan.support import Scratch, op
from teeny_hands.chan import cli


class _BrokenStderr(io.TextIOBase):
    def write(self, _s: str) -> int:
        raise BrokenPipeError("stderr pipe closed")

    def flush(self) -> None:
        raise BrokenPipeError("stderr pipe closed")


class ChanCliParserAndHelpTest(Scratch):
    def run_cli_streams(
        self,
        argv: list[str],
        *,
        stderr_stream: io.TextIOBase | None = None,
    ) -> tuple[int, dict, str]:
        out = io.StringIO()
        err = stderr_stream if stderr_stream is not None else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 1, f"expected single JSON line on stdout, got {out.getvalue()!r}")
        err_text = err.getvalue() if isinstance(err, io.StringIO) else ""
        return code, json.loads(lines[0]), err_text

    def test_help_flags_keep_stdout_single_line_json_and_exit_nonzero(self) -> None:
        for help_argv in (
            ["--help"],
            ["-h"],
            ["boards", "-h"],
            ["catalog", "--help"],
            ["thread", "-h"],
            ["sparks", "--help"],
        ):
            with self.subTest(argv=help_argv):
                code, payload, err_text = self.run_cli_streams(help_argv)
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/chan"})
                self.assertIn("usage:", err_text.lower())

    def test_broken_stderr_still_emits_single_json_error_line(self) -> None:
        for bad_argv in ([], ["--help"], ["--bogus"], ["catalog"], ["sparks", "--max", "0"]):
            with self.subTest(argv=bad_argv):
                code, payload, _ = self.run_cli_streams(bad_argv, stderr_stream=_BrokenStderr())
                self.assertEqual(code, 1)
                self.assertFalse(payload["ok"])

    def test_disables_prefix_flag_abbreviations_across_root_and_subparsers(self) -> None:
        self.catalog("x", op(1))
        for abbrev_argv in (
            ["--h"],
            ["sparks", "--b", "x"],
            ["sparks", "--m", "2"],
            ["sparks", "--s", "seed-1"],
            ["catalog", "x", "--m", "5"],
            ["thread", "x", "1", "--m", "5"],
        ):
            with self.subTest(argv=abbrev_argv):
                code, payload, _ = self.run_cli_streams(abbrev_argv)
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/chan"})

    def test_bounded_rejects_leading_zero_and_over_16_digit_integers(self) -> None:
        parse_max = cli._bounded(1, 50, "--max")
        for bad in ("01", "007", "0015", "0" * 17, "1" * 17):
            with self.subTest(bad=bad):
                with self.assertRaises(argparse.ArgumentTypeError):
                    parse_max(bad)

        parse_signed = cli._bounded(-10, 10, "--offset")
        for bad_signed in ("00", "-00", "-000", "-01", "-05"):
            with self.subTest(bad=bad_signed):
                with self.assertRaises(argparse.ArgumentTypeError):
                    parse_signed(bad_signed)
        self.assertEqual(parse_signed("0"), 0)
        self.assertEqual(parse_signed("-5"), -5)

    def test_positional_board_and_no_reject_empty_control_surrogate_and_non_printable_tokens(self) -> None:
        for bad_argv in (
            ["catalog", ""],
            ["catalog", "   "],
            ["catalog", "x\u200b"],
            ["catalog", "x\u2028"],
            ["catalog", "\ufeffx"],
            ["thread", "x", ""],
            ["thread", "x", "1\u200b"],
            ["thread", "x\n", "1"],
        ):
            with self.subTest(argv=repr(bad_argv)):
                code, payload, _ = self.run_cli_streams(bad_argv)
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/chan"})

        code_pol, payload_pol, _ = self.run_cli_streams(["catalog", "pol"])
        self.assertEqual(code_pol, 1)
        self.assertIn("not a board Teeny reads", payload_pol["error"])


if __name__ == "__main__":
    unittest.main()
