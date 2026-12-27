"""Regression tests for hands/bounty SystemExit handling, closed-fd1 guard, and stdout boundary tracking."""
from __future__ import annotations

import contextlib
import errno
import importlib.machinery
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
SHIM_PATH = REPO / "hands" / "bounty"


class _EfbigOnWriteStdout(io.StringIO):
    def write(self, s: str) -> int:
        raise OSError(errno.EFBIG, "File too large")


class _EagainOnFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")


class _DetachedStdout:
    closed = False

    def fileno(self) -> int:
        raise ValueError("underlying buffer has been detached")

    def write(self, s: str) -> int:
        return len(s)

    def flush(self) -> None:
        return None


class _SigintOnFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise KeyboardInterrupt


def _load_shim():
    loader = importlib.machinery.SourceFileLoader("hands_bounty_shim_test", str(SHIM_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class BountyShimFdAndBoundaryTest(unittest.TestCase):
    def test_system_exit_codes_and_messages_are_normalized_without_raising(self) -> None:
        mod = _load_shim()
        cases: tuple[tuple[object, int, str], ...] = (
            (None, 0, ""),
            (False, 0, ""),
            (True, 1, ""),
            (0, 0, ""),
            (2, 2, ""),
            ("invalid bounty flag", 1, "invalid bounty flag\n"),
        )
        for exit_arg, expected, expected_err in cases:
            err_buf = io.StringIO()
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(err_buf),
                mock.patch.object(mod, "main", side_effect=SystemExit(exit_arg)),
            ):
                self.assertEqual(mod.run(["list"]), expected)
            self.assertEqual(err_buf.getvalue(), expected_err)

    def test_caller_exceptions_propagate_while_stdout_boundary_errors_return_one(self) -> None:
        mod = _load_shim()
        for exc in (
            ValueError("bad bounty payload"),
            FileNotFoundError("missing store"),
            BrokenPipeError("unrelated rpc pipe"),
            OSError(errno.EFBIG, "unrelated ledger file limit"),
        ):
            with self.subTest(exc=repr(exc)):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), mock.patch.object(mod, "main", side_effect=exc):
                    with self.assertRaises(type(exc)):
                        mod.run(["list"])
                buf.write("ok")
                self.assertEqual(buf.getvalue(), "ok")

        with contextlib.redirect_stdout(_EfbigOnWriteStdout()), mock.patch.object(
            mod, "main", side_effect=lambda _argv: (sys.stdout.write("{}\n"), 0)[1]
        ):
            self.assertEqual(mod.run(["list"]), 1)

        with contextlib.redirect_stdout(_EagainOnFlushStdout()), mock.patch.object(mod, "main", return_value=0):
            self.assertEqual(mod.run(["list"]), 1)

    def test_detached_stdout_range_argv_flush_sigint_and_preclosed_fd1(self) -> None:
        mod = _load_shim()
        with mock.patch.object(mod, "main", return_value=0) as m_main:
            self.assertEqual(mod.run(range(0)), 1)  # type: ignore[arg-type]
            self.assertEqual(mod.run(memoryview(b"")), 1)  # type: ignore[arg-type]
            with contextlib.redirect_stdout(_DetachedStdout()):  # type: ignore[arg-type]
                self.assertEqual(mod.run(["list"]), 1)
            m_main.assert_not_called()

        with contextlib.redirect_stdout(_SigintOnFlushStdout()), mock.patch.object(mod, "main", return_value=0):
            self.assertEqual(mod.run(["list"]), 130)

        code = (
            "import importlib.machinery, importlib.util, os, sys; "
            f"p = {str(SHIM_PATH)!r}; "
            "l = importlib.machinery.SourceFileLoader('bounty_fd1', p); "
            "s = importlib.util.spec_from_loader(l.name, l); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "called = []; m.main = lambda a: (called.append(a), 0)[1]; "
            "os.close(1); rc = m.run(['list']); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
