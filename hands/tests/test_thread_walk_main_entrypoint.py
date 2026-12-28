"""Regression tests for home/tools/thread-walk/__main__.py directory execution, argv isolation, and stdio guards."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "home" / "tools" / "thread-walk"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    assert TOOL_MAIN.is_file(), f"missing {TOOL_MAIN}"
    spec = importlib.util.spec_from_file_location("thread_walk_main_819", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ThreadWalkMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_reports_usage_and_short_ids_without_traceback(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(TOOL_DIR), "--find", "missing-comma"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("--find", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

        proc_short = subprocess.run(
            [sys.executable, str(TOOL_DIR), "12345678"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_short.returncode, 1)
        self.assertIn("SHORT-ID 12345678", proc_short.stdout)
        self.assertIn("no walkable thread ids", proc_short.stderr)

    def test_run_validates_argv_restores_sys_argv_supports_stringio_and_handles_sigint(self) -> None:
        mod = _load_main()
        for bad in ("12345678", b"12345678", range(2), memoryview(b"ab"), [123]):
            self.assertEqual(mod.run(bad), 1)  # type: ignore[arg-type]

        sentinel_argv = ["sentinel-prog", "--keep"]
        real_run = mod._load_run_module()
        tid = "11111111-2222-3333-4444-555555555555"
        with tempfile.TemporaryDirectory() as tmp:
            out_json = Path(tmp) / "walk.json"
            real_run.walk = lambda thread_id, sort: ([{"id": "c1", "depth": 0}], {"pages": 1, "count": 1}, [])
            real_run.time.sleep = lambda _s: None
            out_buf = io.StringIO()
            with (
                mock.patch.object(sys, "argv", list(sentinel_argv)),
                mock.patch.object(mod, "_load_run_module", return_value=real_run),
                contextlib.redirect_stdout(out_buf),
            ):
                rc = mod.run([tid, "--quiet", "--json", str(out_json)])
                self.assertEqual(sys.argv, sentinel_argv)
            self.assertEqual(rc, 0)
            self.assertIn(tid[:8], out_buf.getvalue())
            saved = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(saved[tid]["meta"]["count"], 1)

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run([tid]), 130)


if __name__ == "__main__":
    unittest.main()
