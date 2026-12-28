"""Regression tests for home/tools/followers-true/__main__.py directory execution and stdio guards."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "home" / "tools" / "followers-true"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    assert TOOL_MAIN.is_file(), f"missing {TOOL_MAIN}"
    spec = importlib.util.spec_from_file_location("followers_true_main_818b", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FollowersTrueMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_runs_stats_with_isolated_state_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "followers-true.jsonl"
            state_file.write_text("", encoding="utf-8")
            env = dict(os.environ, FOLLOWERS_TRUE_FILE=str(state_file))
            proc = subprocess.run(
                [sys.executable, str(TOOL_DIR), "stats", "--days", "7"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout.strip())
            self.assertEqual(payload["readings"], 0)

    def test_run_validates_argv_supports_stringio_and_handles_sigint(self) -> None:
        mod = _load_main()
        for bad in ("stats", b"stats", range(2), [123]):
            self.assertEqual(mod.run(bad), 1)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "followers.jsonl"
            state_file.write_text("", encoding="utf-8")
            buf = io.StringIO()
            with mock.patch.dict(os.environ, {"FOLLOWERS_TRUE_FILE": str(state_file)}), contextlib.redirect_stdout(buf):
                rc = mod.run(["stats", "--days", "3"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue().strip())["readings"], 0)

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run(["stats"]), 130)


if __name__ == "__main__":
    unittest.main()
