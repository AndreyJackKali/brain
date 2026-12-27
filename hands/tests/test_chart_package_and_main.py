"""Regression tests for teeny_hands.chart package helpers and python -m teeny_hands.chart."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
LIB = TESTS_DIR.parent / "lib"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(TESTS_DIR))

import teeny_hands.chart as chart_pkg  # noqa: E402
from teeny_hands import hand  # noqa: E402
from test_chart import FakeChart, T0  # noqa: E402


class ChartPackageAndMainTest(unittest.TestCase):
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

    def test_package_helpers_reject_bool_days_invalid_days_and_unsafe_coins(self) -> None:
        for name in ("fetch", "rows", "path_for", "read"):
            fn = getattr(chart_pkg, name)
            for bad_days in (True, False, 0, -7, 3, 999, "7", None):
                with self.subTest(fn=name, days=bad_days):
                    with self.assertRaises(hand.HandError):
                        fn("tiny-humans-ai", bad_days)
            for bad_coin in ("", "../etc", "tiny?x=1", "tiny/usd", "a" * 65, "t\u00efny", 123, None):
                with self.subTest(fn=name, coin=bad_coin):
                    with self.assertRaises(hand.HandError):
                        fn(bad_coin, 7)

    def test_package_read_fetch_rows_and_pathlike_render_work_end_to_end(self) -> None:
        fetched = chart_pkg.fetch()
        self.assertEqual(fetched, {"coin": "tiny-humans-ai", "days": 7, "candles": 6})
        stored = chart_pkg.rows()
        self.assertEqual(len(stored), 6)

        target = chart_pkg.path_for("tiny-humans-ai", 7)
        drawn = chart_pkg.draw(stored, target)
        self.assertTrue(Path(drawn["path"]).is_file())

        summary = chart_pkg.read("tiny-humans-ai", 14)
        self.assertEqual((summary["coin"], summary["days"], summary["candles"]), ("tiny-humans-ai", 14, 6))

        for bad_path in (None, 123, "", "bad\x00.png", "bad\n.png"):
            with self.subTest(bad_path=bad_path):
                with self.assertRaises(hand.Refused):
                    chart_pkg.draw(stored, bad_path)

    def test_python_m_teeny_hands_chart_dispatches_cli(self) -> None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(LIB)
        done = subprocess.run(
            [sys.executable, "-m", "teeny_hands.chart", "read", "--days", "7"],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        payload = json.loads(done.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["candles"], 6)


if __name__ == "__main__":
    unittest.main()
