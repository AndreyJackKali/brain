"""Regression tests for home.tools.hello package entrypoint, closed-fd1 short-circuit, and SIGINT handling."""
from __future__ import annotations

import contextlib
import errno
import importlib
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]


class _EfbigStdout(io.StringIO):
    def write(self, s: str) -> int:
        raise OSError(errno.EFBIG, "File too large")


class HelloToolPackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.hello")
        finally:
            sys.path[:] = saved_path

    def test_package_run_formats_output_validates_argv_and_handles_efbig_and_sigint(self) -> None:
        hello = self._import_pkg()
        self.assertIsNotNone(getattr(hello, "__file__", None))

        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf):
            rc = hello.run(["one", "two"], env={"TEENY_TOOL_DIR": "/box/hello"})
        self.assertEqual(rc, 0)
        lines = out_buf.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[2], "my arguments: ['one', 'two']")
        self.assertEqual(lines[3], "my own code is in: /box/hello")

        for bad in ("abc", b"abc", range(0), memoryview(b"")):
            self.assertEqual(hello.run(bad), 2)  # type: ignore[arg-type]

        with contextlib.redirect_stdout(_EfbigStdout()):
            self.assertEqual(hello.run(["one"], env={}), 1)

        with mock.patch.object(hello, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(hello.run(["one"]), 130)

    def test_preclosed_os_fd1_short_circuits_before_loading_run_module(self) -> None:
        code = (
            "import importlib, os, sys; "
            f"sys.path.insert(0, {str(REPO)!r}); "
            "h = importlib.import_module('home.tools.hello'); "
            "called = []; h.load_run_module = lambda: called.append(1); "
            "os.close(1); rc = h.run(['probe']); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
