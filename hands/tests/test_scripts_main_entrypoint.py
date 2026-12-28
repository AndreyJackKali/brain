"""Regression tests for scripts/__main__.py CLI entrypoint, symlink containment, import/env isolation, and fd1 guards."""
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
SCRIPTS_DIR = REPO / "scripts"
SCRIPTS_MAIN = SCRIPTS_DIR / "__main__.py"


class _BrokenBinaryBuffer:
    def write(self, _data: bytes) -> int:
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")

    def flush(self) -> None:
        return None


class _BinaryBufferStdout:
    closed = False

    def __init__(self) -> None:
        self.buffer = _BrokenBinaryBuffer()

    def write(self, data: str) -> int:
        return len(data)

    def flush(self) -> None:
        return None


def _load_scripts_main():
    assert SCRIPTS_MAIN.is_file(), f"missing {SCRIPTS_MAIN}"
    spec = importlib.util.spec_from_file_location("scripts_main_entrypoint_test", SCRIPTS_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ScriptsMainEntrypointTest(unittest.TestCase):
    def test_module_and_directory_execution_discover_and_run_langfuse_help(self) -> None:
        for cmd in (
            [sys.executable, "-m", "scripts", "--list"],
            [sys.executable, str(SCRIPTS_DIR), "--list"],
        ):
            proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("langfuse", proc.stdout.splitlines())

        help_proc = subprocess.run(
            [sys.executable, "-m", "scripts", "langfuse", "--help"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("cost", help_proc.stdout)

    def test_symlink_containment_guarded_scripts_helper_isolation_and_stdio_guards(self) -> None:
        mod = _load_scripts_main()
        for bad_argv in ("langfuse", b"langfuse", range(0), memoryview(b""), [1], ["a\x00b"]):
            self.assertEqual(mod.run(bad_argv), 1)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "scripts"
            outside = Path(tmp) / "outside"
            for name in ("guarded-one", "helper-a", "helper-b", "str-err", "bin-out", "nonexec", "sigint-sh"):
                (root / name).mkdir(parents=True)
            outside.mkdir(parents=True)

            (root / "guarded-one" / "run.py").write_text(
                "import os\n"
                "def main():\n"
                "    os.environ['TEENY_SCRIPTS_LEAK'] = '1'\n"
                "    print('guarded-once')\n\n"
                "if __name__ == '__main__':\n"
                "    main()\n",
                encoding="utf-8",
            )
            (root / "helper-a" / "shared_util.py").write_text("TAG = 'alpha'\n", encoding="utf-8")
            (root / "helper-a" / "run.py").write_text(
                "import shared_util\ndef main(argv):\n    print(shared_util.TAG, ','.join(argv))\n    return 0\n",
                encoding="utf-8",
            )
            (root / "helper-b" / "shared_util.py").write_text("TAG = 'beta'\n", encoding="utf-8")
            (root / "helper-b" / "run.py").write_text(
                "import shared_util\ndef main(argv):\n    print(shared_util.TAG, ','.join(argv))\n    return 0\n",
                encoding="utf-8",
            )
            (root / "str-err" / "run.py").write_text(
                "def main():\n    return 'script failed'\n",
                encoding="utf-8",
            )
            (root / "bin-out" / "run.py").write_text(
                "import io, sys\ndef main():\n    sys.stdout.buffer.write(b'ok')\n    sys.stdout = io.StringIO()\n    return 0\n",
                encoding="utf-8",
            )
            nonexec = root / "nonexec" / "run"
            nonexec.write_text("#!/usr/bin/env bash\necho hi\n", encoding="utf-8")
            nonexec.chmod(0o644)
            (root / "sigint-sh" / "run.sh").write_text("kill -INT $$\n", encoding="utf-8")

            (outside / "run.py").write_text("def main(): return 0\n", encoding="utf-8")
            (root / "escape-dir").symlink_to(outside, target_is_directory=True)

            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.run(["escape-dir"], root=root), 2)

            os.environ.pop("TEENY_SCRIPTS_LEAK", None)
            g_buf = io.StringIO()
            with contextlib.redirect_stdout(g_buf):
                self.assertEqual(mod.run(["guarded-one"], root=root), 0)
            self.assertEqual(g_buf.getvalue().splitlines(), ["guarded-once"])
            self.assertNotIn("TEENY_SCRIPTS_LEAK", os.environ)

            a_buf, b_buf = io.StringIO(), io.StringIO()
            sentinel_argv = ["caller", "--keep"]
            with mock.patch.object(sys, "argv", list(sentinel_argv)):
                with contextlib.redirect_stdout(a_buf):
                    self.assertEqual(mod.run(["run", "helper-a", "x"], root=root), 0)
                with contextlib.redirect_stdout(b_buf):
                    self.assertEqual(mod.run(["helper-b", "y"], root=root), 0)
                self.assertEqual(sys.argv, sentinel_argv)
            self.assertEqual(a_buf.getvalue().strip(), "alpha x")
            self.assertEqual(b_buf.getvalue().strip(), "beta y")
            self.assertNotIn("shared_util", sys.modules)

            err_buf = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err_buf):
                self.assertEqual(mod.run(["str-err"], root=root), 1)
            self.assertIn("script failed", err_buf.getvalue())

            with contextlib.redirect_stdout(_BinaryBufferStdout()) as target_out:  # type: ignore[arg-type]
                self.assertEqual(mod.run(["bin-out"], root=root), 1)
                self.assertIs(sys.stdout, target_out)

            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.run(["nonexec"], root=root), 1)
                self.assertEqual(mod.run(["sigint-sh"], root=root), 130)

    def test_preclosed_fd1_and_rlimit_fsize_cli_shutdown_return_one(self) -> None:
        code = (
            "import importlib.util, os, sys; "
            f"p = {str(SCRIPTS_MAIN)!r}; "
            "s = importlib.util.spec_from_file_location('sm_fd1', p); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "called = []; m._execute_script = lambda *a, **k: (called.append(1), 0)[1]; "
            "os.close(1); rc = m.run(['langfuse']); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "fsize.out"
            fsize_code = (
                "import resource, runpy, sys; "
                "resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0)); "
                "sys.argv = ['scripts', '--list']; "
                f"runpy.run_path({str(SCRIPTS_MAIN)!r}, run_name='__main__')"
            )
            with out_file.open("wb") as fh:
                fsize_proc = subprocess.run(
                    [sys.executable, "-c", fsize_code], cwd=str(REPO), stdout=fh, stderr=subprocess.PIPE, check=False
                )
            self.assertEqual(fsize_proc.returncode, 1, fsize_proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
