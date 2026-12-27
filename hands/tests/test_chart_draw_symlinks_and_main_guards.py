"""Regression tests for teeny_hands.chart draw symlink/directory/PathLike guards and main Sequence support."""
from __future__ import annotations

import collections
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

TESTS_DIR = Path(__file__).resolve().parent
LIB = TESTS_DIR.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import teeny_hands.chart as chart_pkg  # noqa: E402
from teeny_hands import hand  # noqa: E402
from test_chart import FakeChart, T0  # noqa: E402


class _RaisingPathLike(os.PathLike[str]):
    def __fspath__(self) -> str:
        raise TypeError("broken fspath")


class _BytesPathLike:
    def __fspath__(self) -> bytes:
        return b"/tmp/out.png"


class ChartDrawSymlinksAndMainGuardsTest(unittest.TestCase):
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

    def test_draw_refuses_directories_symlinks_broken_pathlikes_and_invisible_fillers(self) -> None:
        chart_pkg.fetch()
        stored = chart_pkg.rows()

        out_dir = self.root / "existing_dir"
        out_dir.mkdir()
        real_file = self.root / "victim.txt"
        real_file.write_text("keep", encoding="utf-8")
        sym_file = self.root / "link.png"
        sym_file.symlink_to(real_file)
        sym_dir = self.root / "sym_dir"
        sym_dir.symlink_to(out_dir)

        for bad_target in (
            out_dir,
            sym_file,
            sym_dir / "nested.png",
            _RaisingPathLike(),
            _BytesPathLike(),
            str(self.root / "bad\u3164.png"),
            str(self.root / "bad\u200b.png"),
        ):
            with self.subTest(target=repr(bad_target)):
                with self.assertRaises(hand.Refused):
                    chart_pkg.draw(stored, bad_target)  # type: ignore[arg-type]

        self.assertEqual(real_file.read_text(encoding="utf-8"), "keep")

    def test_main_accepts_general_sequences_and_rejects_byte_buffers_and_overflow(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = chart_pkg.main(collections.deque(["read", "--days", "7"]))  # type: ignore[arg-type]
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue().strip())
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["candles"], 6)

        oversized = ["read"] + ["--days", "7"] * 20
        for bad_argv in (bytearray(), memoryview(b""), range(0), oversized):
            err_out = io.StringIO()
            with contextlib.redirect_stdout(err_out), contextlib.redirect_stderr(io.StringIO()):
                bad_code = chart_pkg.main(bad_argv)  # type: ignore[arg-type]
            self.assertEqual(bad_code, 1)


if __name__ == "__main__":
    unittest.main()
