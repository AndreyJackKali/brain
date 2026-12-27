"""Regression tests for dripsplan.cli healthy-stdout preservation, pre-closed fd 1, and SIGINT exit 130."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

LIB_DIR = Path(__file__).resolve().parents[1] / "lib"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

from teeny_hands.dripsplan import cli  # noqa: E402

GOOD_YAML = "recipient: teeny\nnote: test\nentries:\n  - tiny-terminal/refusal-ledger\nweights: [100]\n"


class DripsplanCliFdAndSigintGuardsTest(unittest.TestCase):
    def test_keyboard_interrupt_returns_130_and_system_exit_normalizes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "good.yaml"
            cfg.write_text(GOOD_YAML, encoding="utf-8")
            with mock.patch.object(cli.config, "main", side_effect=KeyboardInterrupt):
                self.assertEqual(cli.main(["validate", str(cfg)]), 130)
            with mock.patch.object(cli.config, "main", side_effect=SystemExit(2)):
                self.assertEqual(cli.main(["validate", str(cfg)]), 2)

    def test_config_value_or_os_error_does_not_silence_healthy_stdout_fd(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys, tempfile\n"
                "from pathlib import Path\n"
                "from unittest import mock\n"
                f"sys.path.insert(0, {str(LIB_DIR)!r})\n"
                "from teeny_hands.dripsplan import cli\n"
                "with tempfile.TemporaryDirectory() as tmp:\n"
                "    p = Path(tmp) / 'c.yaml'; p.write_text('recipient: teeny\\n', encoding='utf-8')\n"
                "    with mock.patch.object(cli.config, 'main', side_effect=ValueError('bad yaml')):\n"
                "        assert cli.main(['validate', str(p)]) == 1\n"
                "    with mock.patch.object(cli.config, 'main', side_effect=OSError('unreadable')):\n"
                "        assert cli.main(['validate', str(p)]) == 1\n"
                "sys.stdout.write('DRIPSPLAN_STDOUT_OK\\n'); sys.stdout.flush()\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout, b"DRIPSPLAN_STDOUT_OK\n")

    def test_preclosed_fd_1_stays_bound_to_devnull_without_reclosing(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import os, sys\n"
                f"sys.path.insert(0, {str(LIB_DIR)!r})\n"
                "from teeny_hands.dripsplan import cli\n"
                "os.close(1)\n"
                "rc = cli.main(['--help'])\n"
                "os.fstat(1)\n"
                "sys.exit(rc)\n",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr.decode("utf-8", "replace"))
        self.assertNotIn(b"Exception ignored", proc.stderr)


if __name__ == "__main__":
    unittest.main()
