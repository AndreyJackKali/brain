"""Regression tests for `python -m teeny_hands.story` (`teeny_hands.story.__main__`)."""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]


class StoryMainModuleTest(unittest.TestCase):
    def test_module_entrypoint_executes_help_via_python_m_and_handles_broken_pipe(self) -> None:
        env = dict(os.environ, PYTHONPATH=str(REPO / "hands" / "lib"))
        help_proc = subprocess.run(
            [sys.executable, "-m", "teeny_hands.story", "--help"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(help_proc.returncode, 1)
        self.assertEqual(json.loads(help_proc.stdout), {"error": "bad arguments to hands/story", "ok": False})
        self.assertIn("hands/story", help_proc.stderr)

        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            pipe_proc = subprocess.run(
                [sys.executable, "-m", "teeny_hands.story", "bad-verb"],
                stdout=write_fd,
                stderr=subprocess.PIPE,
                env=env,
                check=False,
            )
        finally:
            os.close(write_fd)
        self.assertEqual(pipe_proc.returncode, 1)
        self.assertNotIn(b"Exception ignored", pipe_proc.stderr)

    def test_run_rejects_bad_sequences_invisible_fillers_and_oversized_argv(self) -> None:
        story_main = importlib.import_module("teeny_hands.story.__main__")
        for bad_argv in (
            "state",
            b"state",
            bytearray(b"state"),
            memoryview(b"state"),
            range(2),
            ["state"] * 65,
            ["audit", "--storyline=\u3164"],
            ["audit", "--storyline=bad\ud800ref"],
            ["audit", "--storyline=\u0301"],
        ):
            with self.subTest(argv=repr(bad_argv)):
                out = io.StringIO()
                err = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = story_main.run(bad_argv)  # type: ignore[arg-type]
                self.assertEqual(code, 1)
                self.assertEqual(json.loads(out.getvalue()), {"error": "bad arguments to hands/story", "ok": False})

    def test_run_guards_closed_or_missing_streams_and_keyboard_interrupt(self) -> None:
        story_main = importlib.import_module("teeny_hands.story.__main__")
        closed_out = io.StringIO()
        closed_out.close()
        with contextlib.redirect_stdout(closed_out):
            self.assertEqual(story_main.run(["--help"]), 1)

        with mock.patch.object(sys, "stdout", None):
            self.assertEqual(story_main.run(["--help"]), 1)

        closed_err = io.StringIO()
        closed_err.close()
        out_help = io.StringIO()
        with contextlib.redirect_stdout(out_help), contextlib.redirect_stderr(closed_err):
            self.assertEqual(story_main.run(["--help"]), 1)
        self.assertEqual(json.loads(out_help.getvalue()), {"error": "bad arguments to hands/story", "ok": False})

        with mock.patch.object(story_main.cli, "main", side_effect=KeyboardInterrupt):
            self.assertEqual(story_main.run(["state"]), 130)


if __name__ == "__main__":
    unittest.main()
