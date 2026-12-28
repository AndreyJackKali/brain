"""Regression tests for teeny_hands.dripsplan 4096-char emit paths, closed-fd1 guard, and SIGINT handling."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
LIB = str(REPO / "hands" / "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import teeny_hands.dripsplan as dripsplan  # noqa: E402
from teeny_hands.dripsplan import config  # noqa: E402


class DripsplanPackageFd1AndSigintTest(unittest.TestCase):
    def test_emit_accepts_deep_paths_over_1024_chars_up_to_4096_while_capping_source_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cur = Path(tmp)
            while len(str(cur / "drips.json")) <= 1150:
                cur = cur / ("segment_" + "a" * 80)
            cur.mkdir(parents=True, exist_ok=True)
            cfg = cur / "drips.json"
            cfg.write_text('{"entries":["alice/repo"],"weights":[100]}\n', encoding="utf-8")
            self.assertGreater(len(str(cfg)), 1150)

            plan = dripsplan.emit(cfg)
            self.assertEqual(len(plan["steps"]), 3)
            self.assertEqual(plan["config"], "<config>")

            with self.assertRaises(config.ConfigError):
                dripsplan.emit(cfg, source="s" * 1025)

            with self.assertRaises(config.ConfigError):
                dripsplan.emit("p" * 4097)

    def test_main_returns_130_on_keyboard_interrupt(self) -> None:
        with mock.patch("teeny_hands.dripsplan.cli.main", side_effect=KeyboardInterrupt):
            self.assertEqual(dripsplan.main(["--help"]), 130)

    def test_preclosed_os_fd1_short_circuits_before_reading_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "drips.json"
            cfg.write_text('{"entries":["alice/repo"],"weights":[100]}\n', encoding="utf-8")
            code = (
                "import os, sys; "
                f"sys.path.insert(0, {LIB!r}); "
                "import teeny_hands.dripsplan as dp; "
                "from teeny_hands.dripsplan import config as cfg_mod; "
                "called = []; "
                "cfg_mod.main = lambda args: (called.append(args), 0)[1]; "
                f"os.close(1); rc = dp.main(['validate', {str(cfg)!r}]); "
                "sys.exit(0 if (rc == 1 and not called) else 9)"
            )
            proc = subprocess.run(
                [sys.executable, "-c", code],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
