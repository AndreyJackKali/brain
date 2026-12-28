"""Regression tests for scripts/langfuse/__main__.py directory execution, stdio guards, and exit codes."""
from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "scripts" / "langfuse"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    assert TOOL_MAIN.is_file(), f"missing {TOOL_MAIN}"
    spec = importlib.util.spec_from_file_location("langfuse_main_819", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class LangfuseMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_supports_help_and_rejects_bad_hours_cleanly(self) -> None:
        proc_help = subprocess.run(
            [sys.executable, str(TOOL_DIR), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_help.returncode, 0, proc_help.stderr)
        self.assertIn("usage: lf", proc_help.stdout)

        proc_bad = subprocess.run(
            [sys.executable, str(TOOL_DIR), "cost", "--hours", "nan"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_bad.returncode, 2)
        self.assertNotIn("Traceback", proc_bad.stderr)

    def test_run_validates_argv_normalizes_string_system_exit_and_handles_broken_pipe_and_sigint(self) -> None:
        mod = _load_main()
        for bad in ("cost", b"cost", range(2), memoryview(b"ab"), [123]):
            self.assertEqual(mod.run(bad), 1)  # type: ignore[arg-type]

        lf_mod = mod._load_lf_module()
        lf_mod.run_sql = lambda sql, fmt: "agent\tcost\nmind\t1.25\n"
        out_buf = io.StringIO()
        with mock.patch.object(mod, "_load_lf_module", return_value=lf_mod), contextlib.redirect_stdout(out_buf):
            self.assertEqual(mod.run(["cost", "--tsv", "--hours", "2"]), 0)
        self.assertIn("mind\t1.25", out_buf.getvalue())

        lf_fail = mod._load_lf_module()
        lf_fail.run_sql = mock.Mock(side_effect=SystemExit("clickhouse-client exited 1"))
        err_buf = io.StringIO()
        with (
            mock.patch.object(mod, "_load_lf_module", return_value=lf_fail),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err_buf),
        ):
            self.assertEqual(mod.run(["cost"]), 1)
        self.assertIn("clickhouse-client exited 1", err_buf.getvalue())

        lf_pipe = mod._load_lf_module()
        lf_pipe.main = mock.Mock(side_effect=BrokenPipeError)
        with mock.patch.object(mod, "_load_lf_module", return_value=lf_pipe), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(mod.run(["cost"]), 1)

        with mock.patch.object(mod, "_load_lf_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["cost"]), 130)


if __name__ == "__main__":
    unittest.main()
