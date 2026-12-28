"""Regression tests for teeny_hands.chart.__main__ detached wrappers, boolean fds, boundary isolation, and SystemExit normalization."""
from __future__ import annotations

import contextlib
import errno
import importlib
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
LIB_DIR = TESTS_DIR.parent / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))


class _BoolFilenoStdout:
    closed = False

    def __init__(self, fd_val: bool) -> None:
        self._fd_val = fd_val

    def fileno(self) -> bool:
        return self._fd_val

    def write(self, s: str) -> int:
        return len(s)

    def flush(self) -> None:
        return None


class _BinaryBufferStdout:
    closed = False

    class _BrokenBuf:
        def write(self, _b: bytes) -> int:
            raise OSError(errno.EFBIG, "File too large")

        def flush(self) -> None:
            return None

    buffer = _BrokenBuf()

    def write(self, s: str) -> int:
        return len(s)

    def flush(self) -> None:
        return None


class _SigintFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise KeyboardInterrupt


class ChartMainBoundaryAndDetachedGuardsTest(unittest.TestCase):
    def test_detached_text_wrappers_and_closed_stdout_return_one_without_calling_cli(self) -> None:
        mod = importlib.import_module("teeny_hands.chart.__main__")

        detached_out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached_out.detach()
        with contextlib.redirect_stdout(detached_out), mock.patch.object(
            mod, "main", return_value=0
        ) as m_cli:
            self.assertEqual(mod.run(["read"]), 1)
            m_cli.assert_not_called()

        closed_out = io.StringIO()
        closed_out.close()
        with contextlib.redirect_stdout(closed_out), mock.patch.object(
            mod, "main", return_value=0
        ) as m_cli:
            self.assertEqual(mod.run(["read"]), 1)
            m_cli.assert_not_called()

        detached_err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached_err.detach()
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(detached_err),
            mock.patch.object(mod, "main", side_effect=SystemExit("chart config error")),
        ):
            self.assertEqual(mod.run(["read"]), 1)

    def test_boolean_fileno_is_rejected_without_calling_dup2(self) -> None:
        mod = importlib.import_module("teeny_hands.chart.__main__")
        for bool_fd in (False, True):
            with (
                contextlib.redirect_stdout(_BoolFilenoStdout(bool_fd)),  # type: ignore[arg-type]
                mock.patch("os.dup2") as m_dup2,
                mock.patch.object(mod, "main", return_value=0) as m_cli,
            ):
                self.assertEqual(mod.run(["read"]), 1)
                m_dup2.assert_not_called()
                m_cli.assert_not_called()

    def test_system_exit_messages_binary_boundary_flush_sigint_and_stream_restoration(self) -> None:
        mod = importlib.import_module("teeny_hands.chart.__main__")
        exit_cases: tuple[tuple[object, int, str], ...] = (
            (None, 0, ""),
            (False, 0, ""),
            (True, 1, ""),
            (2, 2, ""),
            ("invalid chart window", 1, "invalid chart window\n"),
        )
        for code_arg, expected_rc, expected_err in exit_cases:
            err_buf = io.StringIO()
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(err_buf),
                mock.patch.object(mod, "main", side_effect=SystemExit(code_arg)),
            ):
                self.assertEqual(mod.run(["read"]), expected_rc)
            self.assertEqual(err_buf.getvalue(), expected_err)

        with contextlib.redirect_stdout(_BinaryBufferStdout()), mock.patch.object(  # type: ignore[arg-type]
            mod, "main", side_effect=lambda _a: (sys.stdout.buffer.write(b"{}\n"), 0)[1]
        ):
            self.assertEqual(mod.run(["read"]), 1)

        with contextlib.redirect_stdout(_SigintFlushStdout()), mock.patch.object(
            mod, "main", return_value=0
        ):
            self.assertEqual(mod.run(["read"]), 130)

        caller_out = io.StringIO()
        with contextlib.redirect_stdout(caller_out), mock.patch.object(
            mod, "main", side_effect=lambda _a: (setattr(sys, "stdout", io.StringIO()), None)[1]
        ):
            self.assertEqual(mod.run(["read"]), 0)
            self.assertIs(sys.stdout, caller_out)


if __name__ == "__main__":
    unittest.main()
