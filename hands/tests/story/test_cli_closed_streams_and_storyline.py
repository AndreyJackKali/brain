"""Regression tests for story.cli closed stdio streams, subprocess broken-pipe shutdown, and storyline guards."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from gh.support import Scratch
from teeny_hands.story import cli

REPO_SEEDS = Path(__file__).resolve().parents[3] / "brain" / "narrative" / "STORYLINES.toml"


class StoryCliClosedStreamsAndStorylineTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        os.environ.pop("OPENHUMAN_WORKSPACE", None)
        dest = self.root / "brain" / "narrative" / "STORYLINES.toml"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_SEEDS, dest)

    def test_closed_stderr_and_closed_stdout_return_error_without_raising(self) -> None:
        for argv in (["--help"], ["--bogus"], ["due", "--days", "0"]):
            closed_err = io.StringIO()
            closed_err.close()
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(closed_err):
                code = cli.main(argv)
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue().strip()), {"ok": False, "error": "bad arguments to hands/story"})

        for argv in (["state"], ["--help"], "not-a-list"):
            closed_out = io.StringIO()
            closed_out.close()
            closed_err = io.StringIO()
            closed_err.close()
            with contextlib.redirect_stdout(closed_out), contextlib.redirect_stderr(closed_err):
                self.assertEqual(cli.main(argv), 1)  # type: ignore[arg-type]

    def test_subprocess_closed_stdout_pipe_exits_one_without_shutdown_diagnostic(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        env = os.environ.copy()
        env["PYTHONPATH"] = str(repo_root / "hands" / "lib")
        env["TEENY_ROOT"] = str(self.root)
        r_fd, w_fd = os.pipe()
        os.close(r_fd)
        try:
            proc = subprocess.Popen(
                [sys.executable, "-c", "import sys; from teeny_hands.story import cli; sys.exit(cli.main(['state']))"],
                stdout=w_fd,
                stderr=subprocess.PIPE,
                env=env,
            )
        finally:
            os.close(w_fd)
        _, stderr_bytes = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(b"BrokenPipeError", stderr_bytes)
        self.assertNotIn(b"Exception ignored", stderr_bytes)

    def test_rejects_memoryview_range_and_blank_or_filler_storyline_args(self) -> None:
        for bad_argv in (memoryview(b"state"), range(3)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = cli.main(bad_argv)  # type: ignore[arg-type]
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue().strip()), {"ok": False, "error": "bad arguments to hands/story"})

        for bad_key in ("", "   ", "\u3164", "\ufe0f", "\u0301", "key\x00"):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = cli.main(["audit", "--storyline", bad_key])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue().strip()), {"ok": False, "error": "bad arguments to hands/story"})


if __name__ == "__main__":
    unittest.main()
