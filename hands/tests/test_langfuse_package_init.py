"""Regression tests for scripts.langfuse package runner, stdout boundary guards, and NUL-safe SQL quoting."""
from __future__ import annotations

import contextlib
import errno
import importlib
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]


class _EfbigStdout(io.StringIO):
    def write(self, s: str) -> int:
        raise OSError(errno.EFBIG, "File too large")


class LangfusePackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "scripts" or k.startswith("scripts.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("scripts.langfuse")
        finally:
            sys.path[:] = saved_path

    def test_quote_escapes_valid_strings_and_rejects_nul_surrogates_and_non_strings(self) -> None:
        pkg = self._import_pkg()
        self.assertIsNotNone(getattr(pkg, "__file__", None))
        self.assertEqual(pkg.quote("mind's\\run"), "'mind\\'s\\\\run'")
        for bad in ("bad\x00agent", "surrogate\ud800", None, 123):
            with self.assertRaises(ValueError):
                pkg.quote(bad)  # type: ignore[arg-type]

    def test_run_validates_argv_isolates_caller_errors_and_handles_stdout_efbig_and_sigint(self) -> None:
        pkg = self._import_pkg()
        for bad in ("cost", b"cost", range(0), memoryview(b""), [1]):
            self.assertEqual(pkg.run(bad), 1)  # type: ignore[arg-type]

        fake_lf = pkg.load_lf()
        fake_lf.run_sql = mock.Mock(return_value="mind\t0.42\n")
        out_buf = io.StringIO()
        with mock.patch.object(pkg, "load_lf", return_value=fake_lf), contextlib.redirect_stdout(out_buf):
            self.assertEqual(pkg.run(["cost", "--tsv", "--hours", "1"]), 0)
        self.assertEqual(out_buf.getvalue(), "mind\t0.42\n")

        with mock.patch.object(pkg, "load_lf", return_value=fake_lf), contextlib.redirect_stdout(_EfbigStdout()):
            self.assertEqual(pkg.run(["cost", "--tsv"]), 1)

        err_lf = pkg.load_lf()
        err_lf.main = mock.Mock(side_effect=BrokenPipeError("docker socket"))
        with mock.patch.object(pkg, "load_lf", return_value=err_lf), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(BrokenPipeError):
                pkg.run(["cost"])

        exit_lf = pkg.load_lf()
        exit_lf.run_sql = mock.Mock(side_effect=SystemExit("clickhouse down"))
        err_buf = io.StringIO()
        with (
            mock.patch.object(pkg, "load_lf", return_value=exit_lf),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err_buf),
        ):
            self.assertEqual(pkg.run(["cost"]), 1)
        self.assertEqual(err_buf.getvalue(), "clickhouse down\n")

        with mock.patch.object(pkg, "load_lf", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run(["cost"]), 130)


if __name__ == "__main__":
    unittest.main()
