"""Regression tests for teeny_hands.chart.__main__.run argv bounds and closed/missing stream guards."""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
LIB_DIR = TESTS_DIR.parent / "lib"
for p in (str(LIB_DIR), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import teeny_hands.chart.__main__ as chart_main  # noqa: E402
from teeny_hands import hand  # noqa: E402
from test_chart import FakeChart, T0  # noqa: E402


class ChartMainModuleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        self.fake = FakeChart()
        self.addCleanup(self.fake.close)
        (self.root / "secrets" / "teeny.env").write_text(
            f"CHART_API_BASE={self.fake.base}\nDRY_RUN=1\n",
            encoding="utf-8",
        )
        hand._ENV_CACHE = None
        self.fake.candles(6)

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_run_rejects_non_sequences_oversized_argv_and_invisible_fillers(self) -> None:
        self.assertTrue(hasattr(chart_main, "run"), "chart.__main__ must expose run(argv)")
        bad_cases = (
            "read",
            b"read",
            bytearray(b"read"),
            range(3),
            ["read"] * 33,
            [123],
            ["read", "--coin", "tiny\u200b"],
            ["read", "--coin", "tiny\u3164"],
        )
        for bad in bad_cases:
            with self.subTest(argv=repr(bad)):
                out = io.StringIO()
                with mock.patch.object(sys, "stdout", out):
                    code = chart_main.run(bad)  # type: ignore[arg-type]
                self.assertEqual(code, 1)
                payload = json.loads(out.getvalue().strip())
                self.assertFalse(payload["ok"])

    def test_run_handles_closed_or_missing_stdio_streams_and_keyboard_interrupt(self) -> None:
        self.assertTrue(hasattr(chart_main, "run"), "chart.__main__ must expose run(argv)")
        out = io.StringIO()
        with mock.patch.object(sys, "stdout", out):
            self.assertEqual(chart_main.run(["read", "--days", "7"]), 0)
        self.assertTrue(json.loads(out.getvalue().strip())["ok"])

        closed_out = io.StringIO()
        closed_out.close()
        closed_err = io.StringIO()
        closed_err.close()
        with mock.patch.object(sys, "stdout", closed_out), mock.patch.object(sys, "stderr", closed_err):
            self.assertEqual(chart_main.run(["read", "--days", "7"]), 1)
            self.assertEqual(chart_main.run([]), 1)

        with mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
            self.assertEqual(chart_main.run(["read", "--days", "7"]), 1)
            self.assertEqual(chart_main.run([]), 1)

        with mock.patch.object(chart_main, "main", side_effect=KeyboardInterrupt):
            self.assertEqual(chart_main.run(["read"]), 130)


if __name__ == "__main__":
    unittest.main()
