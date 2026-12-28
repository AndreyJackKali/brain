"""Regression tests for teeny_hands.story.__main__ exception isolation, fd-1 repair guard, and SIGINT handling."""
from __future__ import annotations

from collections.abc import Sequence
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
LIB = REPO / "hands" / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands.story import __main__ as story_main  # noqa: E402
from teeny_hands.story import cli  # noqa: E402


class _InterruptingArgs(Sequence[str]):
    def __len__(self) -> int:
        return 1

    def __getitem__(self, index: int) -> str:  # type: ignore[override]
        raise KeyboardInterrupt


class StoryMainIsolationAndFdGuardTest(unittest.TestCase):
    def test_unrelated_caller_exceptions_propagate_without_silencing_healthy_stdout(self) -> None:
        probe = (
            "import sys\n"
            "from unittest import mock\n"
            f"sys.path.insert(0, {str(LIB)!r})\n"
            "from teeny_hands.story import __main__ as story_main, cli\n"
            "for err in (OSError('sqlite disk error'), ValueError('corrupt row')):\n"
            "    caught = False\n"
            "    try:\n"
            "        with mock.patch.object(cli, 'main', side_effect=err):\n"
            "            story_main.run(['state'])\n"
            "    except type(err):\n"
            "        caught = True\n"
            "    assert caught, f'expected {type(err).__name__} to propagate'\n"
            "print('STORY_MAIN_STDOUT_INTACT', flush=True)\n"
        )
        proc = subprocess.run([sys.executable, "-c", probe], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, b"STORY_MAIN_STDOUT_INTACT\n")

    def test_silence_broken_stdout_preserves_reallocated_same_fd_without_closing_it(self) -> None:
        fake_stream = mock.Mock()
        fake_stream.fileno.return_value = 1
        with (
            mock.patch("os.fstat", side_effect=OSError(9, "Bad file descriptor")),
            mock.patch("os.open", return_value=1) as open_mock,
            mock.patch("os.dup2") as dup2_mock,
            mock.patch("os.close") as close_mock,
        ):
            story_main._silence_broken_stdout(fake_stream)
        open_mock.assert_called_once()
        dup2_mock.assert_not_called()
        close_mock.assert_not_called()

    def test_sigint_during_argv_iteration_returns_130_and_stringio_stdout_succeeds(self) -> None:
        self.assertEqual(story_main.run(_InterruptingArgs()), 130)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), mock.patch.object(cli, "main", return_value=0) as main_mock:
            self.assertEqual(story_main.run(["state"]), 0)
        main_mock.assert_called_once_with(["state"])


if __name__ == "__main__":
    unittest.main()
