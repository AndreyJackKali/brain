"""Regression tests for brain/skills/own-model/embryo/__main__.py dispatching and fd guards."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import types
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
EMBRYO_DIR = REPO / "brain" / "skills" / "own-model" / "embryo"
EMBRYO_MAIN = EMBRYO_DIR / "__main__.py"


def _load_main():
    spec = importlib.util.spec_from_file_location("embryo_main_818", EMBRYO_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoMainEntrypointTest(unittest.TestCase):
    def test_directory_and_module_help_and_unknown_subcommand_exit_codes(self) -> None:
        self.assertTrue(EMBRYO_MAIN.is_file(), "brain/skills/own-model/embryo/__main__.py must exist")

        help_proc = subprocess.run(
            [sys.executable, str(EMBRYO_DIR), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_proc.returncode, 0, msg=help_proc.stderr)
        self.assertIn("usage: embryo <sample|story|make-release|train>", help_proc.stdout)

        mod_proc = subprocess.run(
            [sys.executable, "-m", "embryo", "--help"],
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": str(EMBRYO_DIR.parent)},
            check=False,
        )
        self.assertEqual(mod_proc.returncode, 0, msg=mod_proc.stderr)
        self.assertIn("sample|story|make-release|train", mod_proc.stdout)

        bad_proc = subprocess.run(
            [sys.executable, str(EMBRYO_DIR), "bogus"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad_proc.returncode, 2)
        self.assertIn("unknown command", bad_proc.stderr)

    def test_dispatches_subcommands_handles_sigint_and_repairs_preclosed_fd1(self) -> None:
        mod = _load_main()
        self.assertEqual(mod.run("bad-argv"), 2)  # type: ignore[arg-type]
        self.assertEqual(mod.run(["train", "--unexpected"]), 2)

        fake_sample = types.SimpleNamespace(main=mock.Mock(return_value=0))
        with mock.patch.object(mod, "_load_submodule", return_value=fake_sample) as loader:
            self.assertEqual(mod.run(["sample", "doom"]), 0)
            loader.assert_called_once_with("sample.py")
            fake_sample.main.assert_called_once_with(["doom"])

        fake_release = types.SimpleNamespace(cli=mock.Mock(side_effect=SystemExit("usage: make_release")))
        with mock.patch.object(mod, "_load_submodule", return_value=fake_release):
            self.assertEqual(mod.run(["make-release"]), 1)

        fake_sigint = types.SimpleNamespace(main=mock.Mock(side_effect=KeyboardInterrupt))
        with mock.patch.object(mod, "_load_submodule", return_value=fake_sigint):
            self.assertEqual(mod.run(["story", "beat"]), 130)

        probe = (
            "import importlib.util, os, sys\n"
            f"spec = importlib.util.spec_from_file_location('em', {str(EMBRYO_MAIN)!r})\n"
            "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
            "os.close(1)\n"
            "rc = mod.run(['--help'])\n"
            "assert rc in (0, 1), f'unexpected rc={rc}'\n"
            "os.fstat(1)\n"
            "sys.exit(0)\n"
        )
        proc = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stderr, "")


if __name__ == "__main__":
    unittest.main()
