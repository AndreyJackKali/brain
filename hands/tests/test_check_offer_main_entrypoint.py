"""Regression tests for home/tools/check-offer/__main__.py directory execution and stdio guards."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "home" / "tools" / "check-offer"
TOOL_MAIN = TOOL_DIR / "__main__.py"


def _load_main():
    spec = importlib.util.spec_from_file_location("check_offer_main_818", TOOL_MAIN)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CheckOfferMainEntrypointTest(unittest.TestCase):
    def test_directory_execution_validates_offer_page_and_reports_missing_sections(self) -> None:
        self.assertTrue(TOOL_MAIN.is_file(), "home/tools/check-offer/__main__.py must exist")

        ok_proc = subprocess.run(
            [sys.executable, str(TOOL_DIR)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ok_proc.returncode, 0, msg=ok_proc.stderr)
        self.assertEqual(json.loads(ok_proc.stdout.strip()), {"missing": [], "ok": True})

        with tempfile.TemporaryDirectory() as tmp:
            bad_page = Path(tmp) / "incomplete.md"
            bad_page.write_text("# Offer\n", encoding="utf-8")
            bad_readme = Path(tmp) / "README.md"
            bad_readme.write_text("no link here\n", encoding="utf-8")
            bad_proc = subprocess.run(
                [sys.executable, str(TOOL_DIR), "--page", str(bad_page), "--readme", str(bad_readme)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad_proc.returncode, 1)
            report = json.loads(bad_proc.stdout.strip())
            self.assertFalse(report["ok"])
            self.assertIn("README does not link to docs/offer.md", report["missing"])

    def test_argv_guards_sigint_and_preclosed_fd1_repair(self) -> None:
        mod = _load_main()
        self.assertEqual(mod.run("bad"), 1)  # type: ignore[arg-type]
        self.assertEqual(mod.run([None]), 1)  # type: ignore[list-item]

        with mock.patch.object(mod, "_load_run_module", side_effect=KeyboardInterrupt):
            self.assertEqual(mod.run([]), 130)

        probe = (
            "import importlib.util, os, sys\n"
            f"spec = importlib.util.spec_from_file_location('com', {str(TOOL_MAIN)!r})\n"
            "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
            "os.close(1)\n"
            "rc = mod.run([])\n"
            "assert rc in (0, 1), f'unexpected rc={rc}'\n"
            "os.fstat(1)\n"
            "sys.exit(0)\n"
        )
        proc = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stderr, "")


if __name__ == "__main__":
    unittest.main()
