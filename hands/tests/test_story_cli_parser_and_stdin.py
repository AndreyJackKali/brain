"""Regression tests for story.cli _bounded zero/length rules, allow_abbrev=False, and --help/broken-stderr JSON contract."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands.story import cli  # noqa: E402


class _BrokenStderr(io.TextIOBase):
    def write(self, _s: str) -> int:
        raise BrokenPipeError("stderr pipe closed")

    def flush(self) -> None:
        raise BrokenPipeError("stderr pipe closed")


class StoryCliParserAndStdinTest(unittest.TestCase):
    def _run_main(self, argv: list[str], stderr_stream: io.TextIOBase | None = None) -> tuple[int, dict]:
        out = io.StringIO()
        err = stderr_stream if stderr_stream is not None else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 1, f"expected single JSON line on stdout, got {out.getvalue()!r}")
        return code, json.loads(lines[0])

    def test_bounded_rejects_negative_zero_runs_and_leading_zero_numbers(self) -> None:
        parse_hours = cli._bounded(1, 168, "--hours")
        for bad in ("01", "007", "0" * 4000 + "1", "0" * 20 + "24"):
            with self.subTest(bad=bad[:24]):
                with self.assertRaises(argparse.ArgumentTypeError):
                    parse_hours(bad)

        parse_signed = cli._bounded(-10, 10, "offset")
        self.assertEqual(parse_signed("0"), 0)
        self.assertEqual(parse_signed("-5"), -5)
        for bad_signed in ("-00", "-000", "00", "01", "-01"):
            with self.subTest(bad=bad_signed):
                with self.assertRaises(argparse.ArgumentTypeError):
                    parse_signed(bad_signed)

    def test_parser_disables_flag_prefix_abbreviations(self) -> None:
        for argv in (
            ["due", "--d", "5"],
            ["desk", "--h", "12"],
            ["audit", "--s", "rent"],
            ["runs", "--l", "5"],
            ["runs", "--f"],
        ):
            with self.subTest(argv=argv):
                code, payload = self._run_main(argv)
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/story"})

    def test_help_keeps_stdout_single_line_json_and_exits_nonzero(self) -> None:
        for argv in (["--help"], ["-h"], ["due", "--help"]):
            with self.subTest(argv=argv):
                err = io.StringIO()
                code, payload = self._run_main(argv, stderr_stream=err)
                self.assertEqual(code, 1)
                self.assertEqual(payload, {"ok": False, "error": "bad arguments to hands/story"})
                self.assertIn("usage:", err.getvalue())

    def test_broken_stderr_still_emits_single_json_error_on_stdout(self) -> None:
        for argv in ([], ["--unknown"], ["due", "--days", "0"]):
            with self.subTest(argv=argv):
                code, payload = self._run_main(argv, stderr_stream=_BrokenStderr())
                self.assertEqual(code, 1)
                self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
