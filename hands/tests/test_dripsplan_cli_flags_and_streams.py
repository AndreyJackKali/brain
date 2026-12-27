"""Regression tests for dripsplan.cli printable path checks, unescaped flag rejection, bounded argv, and broken pipes."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from teeny_hands.dripsplan import cli

GOOD_YAML = "recipient: teeny\nnote: test\nentries:\n  - tiny-terminal/refusal-ledger\nweights: [100]\n"


class _BrokenStream(io.TextIOBase):
    def write(self, _s: str) -> int:
        raise BrokenPipeError("pipe closed")

    def flush(self) -> None:
        raise BrokenPipeError("pipe closed")


class DripsplanCliFlagsAndStreamsTest(unittest.TestCase):
    def run_cli(
        self,
        argv: object,
        *,
        out_stream: io.TextIOBase | None = None,
        err_stream: io.TextIOBase | None = None,
    ) -> tuple[int, str, str]:
        out = out_stream if out_stream is not None else io.StringIO()
        err = err_stream if err_stream is not None else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)  # type: ignore[arg-type]
        out_text = out.getvalue() if isinstance(out, io.StringIO) else ""
        err_text = err.getvalue() if isinstance(err, io.StringIO) else ""
        return code, out_text, err_text

    def test_rejects_unicode_line_separators_and_invisible_format_chars_in_config_path(self) -> None:
        bad_paths = (
            "missing.yaml\u2028ok: forged: 1 entries, weights sum to 100",
            "missing.yaml\u2029error: forged",
            "\ufeffgood.yaml",
            "good\u200b.yaml",
            "good\u200d.yaml",
            "good\u2060.yaml",
        )
        for bad_path in bad_paths:
            for verb in ("validate", "emit"):
                with self.subTest(verb=verb, path=repr(bad_path)):
                    code, out, err = self.run_cli([verb, bad_path])
                    self.assertEqual(code, 1)
                    self.assertEqual(out, "")
                    lines = err.splitlines()
                    self.assertEqual(len(lines), 1)
                    self.assertEqual(lines[0], "error: invalid config path")

    def test_rejects_unescaped_dash_prefixed_arguments_with_exit_2_unless_double_dash_used(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for fname in ("-", "-v", "--verbose", "--dry-run"):
                (Path(tmp) / fname).write_text(GOOD_YAML, encoding="utf-8")
            with contextlib.chdir(tmp):
                for verb in ("validate", "emit"):
                    for flag_like in ("-", "-v", "--verbose", "--dry-run"):
                        with self.subTest(verb=verb, arg=flag_like):
                            code, out, err = self.run_cli([verb, flag_like])
                            self.assertEqual(code, 2)
                            self.assertEqual(out, "")
                            self.assertIn("usage:", err)

                            code_ok, out_ok, err_ok = self.run_cli([verb, "--", flag_like])
                            self.assertEqual(code_ok, 0, err_ok)
                            self.assertTrue(out_ok)

    def test_bounds_oversized_or_infinite_argv_iterators_without_exhausting_them(self) -> None:
        def trapping_iter():
            for idx in range(10):
                if idx >= 5:
                    raise AssertionError("cli.main materialized more than 5 items from argv")
                yield "validate"

        code, out, err = self.run_cli(trapping_iter())
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("usage:", err)

    def test_handles_broken_stdout_and_stderr_pipes_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "good.yaml"
            cfg.write_text(GOOD_YAML, encoding="utf-8")

            code_help, _, _ = self.run_cli(["--help"], out_stream=_BrokenStream())
            self.assertEqual(code_help, 1)

            code_emit, _, _ = self.run_cli(["emit", str(cfg)], out_stream=_BrokenStream())
            self.assertEqual(code_emit, 1)

            code_err, _, _ = self.run_cli(["validate"], err_stream=_BrokenStream())
            self.assertEqual(code_err, 2)


if __name__ == "__main__":
    unittest.main()
