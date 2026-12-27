"""Regression tests for home/tools/hello/run.py pre-closed fd 1 repair, narrow stdout encodings, and SIGINT."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
HELLO_PATH = REPO / "home" / "tools" / "hello" / "run.py"


def _load_hello():
    spec = importlib.util.spec_from_file_location("hello_run_817", HELLO_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HelloToolFd1AndEncodingGuardsTest(unittest.TestCase):
    def test_preclosed_fd1_repairs_descriptor_without_exit_120_or_ebadf(self) -> None:
        code = (
            "import importlib.util, os, sys\n"
            f"spec = importlib.util.spec_from_file_location('h', {str(HELLO_PATH)!r})\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(mod)\n"
            "os.close(1)\n"
            "rc = mod.main(['ping'], env={})\n"
            "assert rc == 1, f'expected rc=1, got {rc}'\n"
            "os.fstat(1)\n"
            "sys.exit(0)\n"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr!r}")
        self.assertEqual(proc.stderr, "")

    def test_narrow_ascii_stdout_escapes_unicode_without_clobbering_healthy_fd(self) -> None:
        mod = _load_hello()
        raw = io.BytesIO()
        ascii_out = io.TextIOWrapper(raw, encoding="ascii", errors="strict")
        with (
            mock.patch.object(mod.os, "getcwd", return_value="/work/café"),
            contextlib.redirect_stdout(ascii_out),
        ):
            rc = mod.main(["naïve", "🚀"], env={"TEENY_TOOL_DIR": "/opt/tëst"})
        self.assertEqual(rc, 0)
        rendered = raw.getvalue().decode("ascii")
        self.assertIn("\\xe9", rendered)
        self.assertIn("\\xef", rendered)
        self.assertIn("\\U0001f680", rendered)

    def test_sigint_during_flush_returns_130(self) -> None:
        mod = _load_hello()

        class _InterruptFlushStdout(io.StringIO):
            def flush(self) -> None:
                raise KeyboardInterrupt()

        with contextlib.redirect_stdout(_InterruptFlushStdout()):
            self.assertEqual(mod.main(["hi"], env={}), 130)


if __name__ == "__main__":
    unittest.main()
