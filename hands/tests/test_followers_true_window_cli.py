"""Regression tests for followers-true summary upper-bound cutoff, bare TEENY_CLI state_path, and pulse exit codes."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "home" / "tools" / "followers-true" / "run.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("followers_true_window_cli", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FollowersTrueWindowCliTest(unittest.TestCase):
    def test_summary_excludes_readings_after_reference_at_timestamp(self) -> None:
        ft = load_tool()
        rows = [
            {"at": "2026-12-20T00:00:00Z", "raw": 300, "accepted": 300, "verdict": "accepted"},
            {"at": "2026-12-22T00:00:00Z", "raw": 320, "accepted": 320, "verdict": "accepted"},
            # Future readings relative to at=2026-12-23 must not leak into historical grading:
            {"at": "2026-12-25T00:00:00Z", "raw": 10, "accepted": 320, "verdict": "rejected"},
            {"at": "2026-12-26T00:00:00Z", "raw": 500, "accepted": 500, "verdict": "accepted"},
        ]
        at = dt.datetime(2026, 12, 23, 0, 0, 0, tzinfo=dt.timezone.utc)
        got = ft.summary(rows, 7, at=at)
        self.assertEqual(
            got,
            {"first": 300, "last": 320, "delta": 20, "readings": 2, "rejected": 0, "max_step": 20},
        )

    def test_state_path_keeps_work_inside_cwd_when_teeny_cli_has_no_directory_and_ignores_blank_override(self) -> None:
        ft = load_tool()
        with mock.patch.dict(os.environ, {"TEENY_CLI": "teeny", "FOLLOWERS_TRUE_FILE": "   "}, clear=True):
            path = ft.state_path()
        self.assertEqual(path, os.path.join("work", "followers-true.jsonl"))

        with mock.patch.dict(os.environ, {"TEENY_CLI": "/opt/box/bin/teeny"}, clear=True):
            boxed = ft.state_path()
        self.assertEqual(os.path.normpath(boxed), os.path.normpath("/opt/box/work/followers-true.jsonl"))

    def test_nonzero_pulse_exit_code_fails_even_if_stdout_printed_ok_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cli = root / "bin" / "teeny"
            cli.parent.mkdir()
            payload = json.dumps({
                "status": "ok",
                "audience": [{"metric": "x.followers", "value": 999, "read_at": "2026-12-27T00:00:00Z"}],
            })
            cli.write_text(f"#!/bin/sh\nprintf '%s\\n' '{payload}'\nexit 1\n", encoding="utf-8")
            cli.chmod(0o755)
            state = root / "work" / "followers-true.jsonl"
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "TEENY_CLI": str(cli),
                "FOLLOWERS_TRUE_FILE": str(state),
            }
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOL), "record"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 3)
            out = json.loads(proc.stdout)
            self.assertEqual(out["verdict"], "read_failed")
            self.assertFalse(state.exists())

    def test_judge_requires_boolean_pending_on_rejected_last_row_before_confirming(self) -> None:
        ft = load_tool()
        base = [{"raw": 333, "accepted": 333, "verdict": "accepted"} for _ in range(5)]
        stale_accepted = base + [{"raw": 240, "accepted": 333, "verdict": "accepted", "pending": True}]
        self.assertEqual(ft.judge(stale_accepted, 241)["verdict"], "rejected")

        string_pending = base + [{"raw": 240, "accepted": 333, "verdict": "rejected", "pending": "false"}]
        self.assertEqual(ft.judge(string_pending, 241)["verdict"], "rejected")


if __name__ == "__main__":
    unittest.main()
