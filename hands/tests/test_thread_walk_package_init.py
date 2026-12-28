"""Regression tests for home/tools/thread-walk package facade, env/argv isolation, and closed-fd1 guard."""
from __future__ import annotations

import contextlib
import errno
import importlib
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
SAMPLE_UUID = "11111111-2222-3333-4444-555555555555"


class _EfbigStdout(io.StringIO):
    def write(self, s: str) -> int:
        raise OSError(errno.EFBIG, "File too large")


class _EagainFlushStdout(io.StringIO):
    def flush(self) -> None:
        raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")


class ThreadWalkPackageInitTest(unittest.TestCase):
    def _import_pkg(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "home" or k.startswith("home.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(REPO))
        try:
            return importlib.import_module("home.tools.thread-walk")
        finally:
            sys.path[:] = saved_path

    def test_package_run_normalizes_system_exit_isolates_argv_and_env_and_guards_stdout(self) -> None:
        pkg = self._import_pkg()
        self.assertIsNotNone(getattr(pkg, "__file__", None))

        err_buf = io.StringIO()
        out_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = pkg.run(["short-id"])
        self.assertEqual(rc, 1)
        self.assertIn("SHORT-ID", out_buf.getvalue())
        self.assertIn("no walkable thread ids", err_buf.getvalue())

        with tempfile.TemporaryDirectory() as tmp:
            fake_cli = Path(tmp) / "fake_teeny.py"
            fake_cli.write_text(
                "import json, sys\n"
                "print(json.dumps({'status': 'ok', 'result': {'json': {"
                "'comments': [{'id': 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee', "
                "'author': {'name': 'teenydroid'}, 'content': 'hello world', 'replies': []}], "
                "'count': 1, 'has_more': False}}}))\n",
                encoding="utf-8",
            )
            wrapper = Path(tmp) / "teeny_cli"
            wrapper.write_text(f"#!{sys.executable}\nimport runpy; runpy.run_path({str(fake_cli)!r})\n", encoding="utf-8")
            os.chmod(wrapper, 0o755)
            out_json = Path(tmp) / "out.json"

            real_mod = pkg.load_run_module()
            real_mod.time.sleep = lambda _s: None
            with mock.patch.object(pkg, "load_run_module", return_value=real_mod):
                with mock.patch.dict(os.environ, {"TEENY_CLI": str(wrapper)}, clear=False):
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        self.assertEqual(pkg.run([SAMPLE_UUID, "--quiet", "--json", str(out_json)], env=os.environ), 0)
                    saved = json.loads(out_json.read_text(encoding="utf-8"))
                    self.assertEqual(len(saved[SAMPLE_UUID]["rows"]), 1)

            real_mod2 = pkg.load_run_module()
            real_mod2.time.sleep = lambda _s: None
            with mock.patch.object(pkg, "load_run_module", return_value=real_mod2), \
                    contextlib.redirect_stdout(_EagainFlushStdout()):
                self.assertEqual(pkg.run([SAMPLE_UUID, "--quiet"], env={"TEENY_CLI": str(wrapper)}), 1)

        for bad in ("--quiet", b"--quiet", range(0), [123], ["a\x00b"]):
            self.assertEqual(pkg.run(bad), 1)  # type: ignore[arg-type]
        for bad_env in ({"": "x"}, {"A=B": "x"}, {"K": "x\x00"}):
            self.assertEqual(pkg.run([SAMPLE_UUID], env=bad_env), 1)

        with contextlib.redirect_stdout(_EfbigStdout()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pkg.run(["short-id"]), 1)

        with mock.patch.object(pkg, "load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(pkg.run([]), 130)

    def test_preclosed_os_fd1_short_circuits_before_loading_run_module(self) -> None:
        code = (
            "import importlib, os, sys; "
            f"sys.path.insert(0, {str(REPO)!r}); "
            "p = importlib.import_module('home.tools.thread-walk'); "
            "called = []; p.load_run_module = lambda: called.append(1); "
            "os.close(1); rc = p.run([]); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
