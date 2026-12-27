"""Regression tests for brain/skills/own-model/__main__.py CLI entrypoint, sibling module isolation, and fd1 guards."""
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

REPO = Path(__file__).resolve().parents[2]
OWN_MODEL_DIR = REPO / "brain" / "skills" / "own-model"
OWN_MODEL_MAIN = OWN_MODEL_DIR / "__main__.py"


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


def _load_own_model_main():
    assert OWN_MODEL_MAIN.is_file(), f"missing {OWN_MODEL_MAIN}"
    spec = importlib.util.spec_from_file_location("own_model_main_entrypoint_test", OWN_MODEL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class OwnModelMainEntrypointTest(unittest.TestCase):
    def test_directory_cli_lists_and_checks_shipped_embryo_stages(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(OWN_MODEL_DIR), "--list"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        stages = proc.stdout.splitlines()
        for expected in ("clean", "make_release", "sample", "story", "train"):
            self.assertIn(expected, stages)

        chk = subprocess.run(
            [sys.executable, str(OWN_MODEL_DIR), "--check", "make-release"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr)
        self.assertTrue(chk.stdout.strip().endswith("make_release.py"))

    def test_symlink_containment_negative_cache_preservation_and_guarded_stages(self) -> None:
        mod = _load_own_model_main()
        for bad_argv in ("clean", b"clean", range(0), memoryview(b""), [42], ["clean\x00"]):
            self.assertEqual(mod.run(bad_argv), 1)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            embryo_dir = Path(tmp) / "embryo"
            outside = Path(tmp) / "outside"
            embryo_dir.mkdir(parents=True)
            outside.mkdir(parents=True)

            (embryo_dir / "clean.py").write_text("VOICE = 'teeny-local'\n", encoding="utf-8")
            (embryo_dir / "probe_stage.py").write_text(
                "import clean, io, os, sys\n"
                "def main():\n"
                "    os.environ['OWN_MODEL_STAGE_MUTATED'] = '1'\n"
                "    print(clean.VOICE, '|', ','.join(sys.argv[1:]))\n"
                "    sys.stdout = io.StringIO()\n"
                "    return 0\n\n"
                "if __name__ == '__main__':\n"
                "    raise SystemExit(main())\n",
                encoding="utf-8",
            )
            (embryo_dir / "err_stage.py").write_text(
                "def main(argv):\n    return 'stage failed'\n",
                encoding="utf-8",
            )
            (embryo_dir / "bin_stage.py").write_text(
                "import sys\ndef main():\n    sys.stdout.buffer.write(b'bytes')\n    return 0\n",
                encoding="utf-8",
            )
            (outside / "secret.py").write_text("def main(): return 0\n", encoding="utf-8")
            (embryo_dir / "linked.py").symlink_to(outside / "secret.py")

            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(mod.run(["linked"], root=embryo_dir), 2)
                self.assertEqual(mod.run(["--check", "../secret"], root=embryo_dir), 2)

            had_clean = "clean" in sys.modules
            prev_clean = sys.modules.get("clean")
            sys.modules["clean"] = None  # type: ignore[assignment]
            os.environ.pop("OWN_MODEL_STAGE_MUTATED", None)
            try:
                out_buf = io.StringIO()
                with contextlib.redirect_stdout(out_buf):
                    rc = mod.run(["run", "probe-stage", "a1", "a2"], root=embryo_dir)
                    self.assertIs(sys.stdout, out_buf)
                self.assertEqual(rc, 0)
                self.assertEqual(out_buf.getvalue().strip(), "teeny-local | a1,a2")
                self.assertIn("clean", sys.modules)
                self.assertIsNone(sys.modules["clean"])
                self.assertNotIn("OWN_MODEL_STAGE_MUTATED", os.environ)
            finally:
                if had_clean:
                    sys.modules["clean"] = prev_clean  # type: ignore[assignment]
                else:
                    sys.modules.pop("clean", None)

            err_buf = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err_buf):
                self.assertEqual(mod.run(["err-stage"], root=embryo_dir), 1)
            self.assertIn("stage failed", err_buf.getvalue())

            with contextlib.redirect_stdout(_BinaryBufferStdout()):  # type: ignore[arg-type]
                self.assertEqual(mod.run(["bin_stage"], root=embryo_dir), 1)

    def test_preclosed_fd1_and_rlimit_fsize_cli_shutdown_return_one(self) -> None:
        code = (
            "import importlib.util, os, sys; "
            f"p = {str(OWN_MODEL_MAIN)!r}; "
            "s = importlib.util.spec_from_file_location('om_fd1', p); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "called = []; m._execute_stage = lambda *a, **k: (called.append(1), 0)[1]; "
            "os.close(1); rc = m.run(['clean']); "
            "sys.exit(0 if (rc == 1 and not called) else 9)"
        )
        proc = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "fsize.out"
            fsize_code = (
                "import resource, runpy, sys; "
                "resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0)); "
                "sys.argv = ['own-model', '--list']; "
                f"runpy.run_path({str(OWN_MODEL_MAIN)!r}, run_name='__main__')"
            )
            with out_file.open("wb") as fh:
                fsize_proc = subprocess.run(
                    [sys.executable, "-c", fsize_code], cwd=str(REPO), stdout=fh, stderr=subprocess.PIPE, check=False
                )
            self.assertEqual(fsize_proc.returncode, 1, fsize_proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
