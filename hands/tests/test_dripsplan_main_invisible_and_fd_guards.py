"""Regression tests for dripsplan.__main__ invisible/NUL/surrogate argv guards, healthy stdout preservation, and pre-closed fd 1 cleanup."""
from __future__ import annotations

import importlib
import io
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
LIB_DIR = TESTS_DIR.parent / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))


class DripsplanMainInvisibleAndFdGuardsTest(unittest.TestCase):
    def test_run_rejects_invisible_filler_nul_and_surrogate_arguments_with_exit_2(self) -> None:
        mod = importlib.import_module("teeny_hands.dripsplan.__main__")
        for bad_argv in (["\u200b"], ["validate", " \ufeff\u2060 "], ["validate", "cfg\x00.yaml"], ["validate", "\ud800"]):
            with self.subTest(argv=repr(bad_argv)):
                err_buf = io.StringIO()
                with mock.patch.object(sys, "stderr", err_buf):
                    self.assertEqual(mod.run(bad_argv), 2)
                self.assertIn("usage: dripsplan", err_buf.getvalue())

    def test_cli_value_error_does_not_redirect_healthy_stdout_to_devnull(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                f"import sys\nsys.path.insert(0, {str(LIB_DIR)!r})\n"
                "from unittest import mock\n"
                "import teeny_hands.dripsplan.__main__ as m\n"
                "with mock.patch('teeny_hands.dripsplan.cli.main', side_effect=ValueError('boom')):\n"
                "    rc = m.run(['--help'])\n"
                "assert rc == 1, rc\n"
                "sys.stdout.write('STDOUT_INTACT\\n'); sys.stdout.flush()\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, b"STDOUT_INTACT\n")

    def test_preclosed_stdout_fd_stays_silenced_on_devnull_without_reclosing_fd_1(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                f"import os, sys; sys.path.insert(0, {str(LIB_DIR)!r}); "
                "import teeny_hands.dripsplan.__main__ as m; "
                "os.close(1); rc = m.run(['--help']); "
                "os.fstat(1); sys.exit(rc)",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr.decode("utf-8", "replace"))
        self.assertNotIn(b"Exception ignored", proc.stderr)


if __name__ == "__main__":
    unittest.main()
