"""Regression tests for home/__main__.py CLI entrypoint, symlink containment, env isolation, and fd1 guards."""
from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
HOME_DIR = REPO / "home"
HOME_MAIN = HOME_DIR / "__main__.py"


class _EagainFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")


def _load_home_main():
    assert HOME_MAIN.is_file(), f"missing {HOME_MAIN}"
    spec = importlib.util.spec_from_file_location("home_main_entrypoint_test", HOME_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HomeMainEntrypointTest(unittest.TestCase):
    def test_module_and_directory_execution_list_and_run_shipped_tools(self) -> None:
        for cmd in (
            [sys.executable, "-m", "home", "--list"],
            [sys.executable, str(HOME_DIR), "--list"],
        ):
            proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            listed = proc.stdout.splitlines()
            self.assertIn("hello", listed)
            self.assertIn("check-offer", listed)

        run_proc = subprocess.run(
            [sys.executable, "-m", "home", "hello", "alpha"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(run_proc.returncode, 0, run_proc.stderr)
        self.assertIn("hello from the box", run_proc.stdout)

    def test_symlink_containment_env_snapshot_system_exit_and_stdio_guards(self) -> None:
        mod = _load_home_main()
        for bad_argv in ("hello", b"hello", range(0), memoryview(b""), [123], ["hello\x00bad"]):
            self.assertEqual(mod.run(bad_argv), 1)  # type: ignore[arg-type]

        for bad_tool in ("", "../bin", "UPPER", "-leading", "trailing-", "hello/run.py"):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.run(["--check", bad_tool]), 2)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tools"
            outside = Path(tmp) / "outside"
            (root / "echo-env").mkdir(parents=True)
            (root / "fail-exit").mkdir(parents=True)
            outside.mkdir(parents=True)
            (root / "echo-env" / "run.py").write_text(
                "import os, sys\n"
                "def main(argv):\n"
                "    print(os.environ.get('HOME_MAIN_TEST_VAR', 'missing'), '|', ','.join(argv))\n"
                "    return 0\n",
                encoding="utf-8",
            )
            (root / "fail-exit" / "run.py").write_text(
                "import sys\ndef main(argv):\n    raise SystemExit('tool aborted')\n",
                encoding="utf-8",
            )
            (outside / "run.py").write_text("def main(argv): return 0\n", encoding="utf-8")
            (root / "escape-dir").symlink_to(outside, target_is_directory=True)
            (root / "escape-file").mkdir()
            (root / "escape-file" / "run.py").symlink_to(outside / "run.py")

            list_buf = io.StringIO()
            with contextlib.redirect_stdout(list_buf):
                self.assertEqual(mod.run(["--list"], root=root), 0)
            self.assertEqual(list_buf.getvalue().splitlines(), ["echo-env", "fail-exit"])

            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.run(["escape-dir"], root=root), 2)
                self.assertEqual(mod.run(["escape-file"], root=root), 2)

            sentinel_argv = ["caller-prog", "--stay"]
            saved_var = os.environ.get("HOME_MAIN_TEST_VAR")
            try:
                os.environ["HOME_MAIN_TEST_VAR"] = "kept_from_live_environ"
                out_buf = io.StringIO()
                with mock.patch.object(sys, "argv", list(sentinel_argv)), contextlib.redirect_stdout(out_buf):
                    rc = mod.run(["run", "echo-env", "w1", "w2"], root=root, env=os.environ)
                    self.assertEqual(sys.argv, sentinel_argv)
                self.assertEqual(rc, 0)
                self.assertEqual(out_buf.getvalue().strip(), "kept_from_live_environ | w1,w2")
            finally:
                if saved_var is None:
                    os.environ.pop("HOME_MAIN_TEST_VAR", None)
                else:
                    os.environ["HOME_MAIN_TEST_VAR"] = saved_var

            for bad_env in ({"": "v"}, {"K=V": "v"}, {"K": "v\x00"}):
                self.assertEqual(mod.run(["echo-env"], root=root, env=bad_env), 1)

            err_buf = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err_buf):
                self.assertEqual(mod.run(["fail-exit"], root=root), 1)
            self.assertIn("tool aborted", err_buf.getvalue())

            with contextlib.redirect_stdout(_EagainFlushStdout()):
                self.assertEqual(mod.run(["echo-env"], root=root), 1)

    def test_preclosed_os_fd1_short_circuits_before_running_tool(self) -> None:
        code = (
            "import importlib.util, os, sys; "
            f"p = {str(HOME_MAIN)!r}; "
            "s = importlib.util.spec_from_file_location('hm_fd1', p); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "called = []; m._execute_tool = lambda *a, **k: (called.append(1), 0)[1]; "
            "os.close(1); rc = m.run(['hello']); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
