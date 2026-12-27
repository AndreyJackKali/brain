"""Regression tests for followers-true chronological summary ordering, strict ASCII CLI days, window agreement, and timeout bounds."""
from __future__ import annotations

import datetime as dt
import fcntl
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
    spec = importlib.util.spec_from_file_location("followers_true_order_and_bounds", TOOL)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FollowersTrueOrderAndBoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.ft = load_tool()

    def test_summary_sorts_out_of_order_timestamps_and_skips_non_string_at(self) -> None:
        rows = [
            {"at": "2026-12-23T00:00:00Z", "raw": 340, "accepted": 340, "verdict": "accepted"},
            {"at": ["not-a-timestamp"], "raw": 999, "accepted": 999, "verdict": "accepted"},
            {"at": "2026-12-21T00:00:00Z", "raw": 300, "accepted": 300, "verdict": "accepted"},
            {"at": "2026-12-22T00:00:00Z", "raw": 315, "accepted": 315, "verdict": "accepted"},
        ]
        at = dt.datetime(2026, 12, 24, 0, 0, 0, tzinfo=dt.timezone.utc)
        got = self.ft.summary(rows, 7, at=at)
        self.assertEqual(
            got,
            {"first": 300, "last": 340, "delta": 40, "readings": 3, "rejected": 0, "max_step": 25},
        )

    def test_stats_requires_strict_ascii_digits_for_days(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "followers-true.jsonl")
            with mock.patch.dict(os.environ, {"FOLLOWERS_TRUE_FILE": state}, clear=True):
                for bad in (["+7"], ["1_4"], [" 7 "], ["\u0667"], ["--days", "+7"], ["--days", "\u0667"]):
                    with self.subTest(bad=bad):
                        self.assertIsNone(self.ft.stats(list(bad)))

    def test_state_path_strips_whitespace_and_window_ignores_disagreeing_pending_raw(self) -> None:
        with mock.patch.dict(os.environ, {"FOLLOWERS_TRUE_FILE": "  /tmp/ft-custom.jsonl  "}, clear=True):
            self.assertEqual(self.ft.state_path(), "/tmp/ft-custom.jsonl")

        corrupt_confirmed = [
            {"raw": 333, "accepted": 333, "verdict": "accepted"},
            {"raw": 241, "accepted": 241, "verdict": "confirmed", "pending_raw": 999_999},
        ]
        self.assertEqual(self.ft.window(corrupt_confirmed), [241])

        valid_confirmed = [
            {"raw": 333, "accepted": 333, "verdict": "accepted"},
            {"raw": 241, "accepted": 241, "verdict": "confirmed", "pending_raw": 240},
        ]
        self.assertEqual(self.ft.window(valid_confirmed), [240, 241])

    def test_huge_timeout_or_lock_wait_env_fails_cleanly_without_overflow_or_hang(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cli = root / "bin" / "teeny"
            cli.parent.mkdir()
            payload = json.dumps({
                "status": "ok",
                "audience": [{"metric": "x.followers", "value": 333, "read_at": "2026-12-27T00:00:00Z"}],
            })
            cli.write_text(f"#!/bin/sh\nprintf '%s\\n' '{payload}'\n", encoding="utf-8")
            cli.chmod(0o755)
            state = root / "work" / "followers-true.jsonl"
            state.parent.mkdir(parents=True, exist_ok=True)
            base_env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "TEENY_CLI": str(cli),
                "FOLLOWERS_TRUE_FILE": str(state),
            }

            proc_timeout = subprocess.run(
                [sys.executable, "-I", str(TOOL), "record"],
                capture_output=True,
                text=True,
                env={**base_env, "FOLLOWERS_TRUE_READ_TIMEOUT": "1e100"},
                timeout=10,
            )
            self.assertEqual(proc_timeout.returncode, 3, proc_timeout.stderr)
            self.assertEqual(json.loads(proc_timeout.stdout)["verdict"], "read_failed")

            with (root / "work" / "followers-true.jsonl.lock").open("a") as held:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                proc_lock = subprocess.run(
                    [sys.executable, "-I", str(TOOL), "record"],
                    capture_output=True,
                    text=True,
                    env={**base_env, "FOLLOWERS_TRUE_LOCK_WAIT": "1e100"},
                    timeout=10,
                )
            self.assertEqual(proc_lock.returncode, 4, proc_lock.stderr)
            self.assertEqual(json.loads(proc_lock.stdout)["verdict"], "error")


if __name__ == "__main__":
    unittest.main()
