"""Regression tests for home/tools/changed-since/__main__.py directory execution and stdio guards."""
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
TOOL_DIR = REPO / "home" / "tools" / "changed-since"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    assert TOOL_MAIN.is_file(), f"missing {TOOL_MAIN}"
    spec = importlib.util.spec_from_file_location("changed_since_main_818b", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ChangedSinceMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_runs_due_check_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_dir = str(Path(tmp) / "state")
            proc = subprocess.run(
                [sys.executable, str(TOOL_DIR), "queue", "--due", "--state-dir", state_dir, "--now", "2026-12-03T06:00:00Z"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout.strip())
            self.assertIs(payload["due"], True)

    def test_run_validates_argv_supports_stringio_and_handles_sigint(self) -> None:
        mod = _load_main()
        for bad in ("queue", b"queue", range(2), [123]):
            self.assertEqual(mod.run(bad), 1)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.run(["queue", "--due", "--state-dir", str(Path(tmp) / "s"), "--now", "2026-12-03T06:00:00Z"])
            self.assertEqual(rc, 0)
            self.assertIs(json.loads(buf.getvalue().strip())["due"], True)

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["queue", "--due"]), 130)


if __name__ == "__main__":
    unittest.main()
