"""Regression tests for teeny_hands.chart draw trailing-slash/special-file guards and main argv validation."""
from __future__ import annotations

from collections.abc import Sequence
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


class _BrokenSeq(Sequence[str]):
    def __getitem__(self, index: int) -> str:  # type: ignore[override]
        raise RuntimeError("broken sequence iterator")

    def __len__(self) -> int:
        return 1


class ChartInitSpecialFilesAndArgvTest(unittest.TestCase):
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

    def test_draw_refuses_trailing_slashes_fifos_device_nodes_and_relative_symlink_traversals(self) -> None:
        chart_pkg.fetch()
        stored = chart_pkg.rows()

        fifo_path = self.root / "pipe_out.png"
        os.mkfifo(fifo_path)
        import socket
        sock_dir = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(sock_dir.cleanup)
        sock_path = Path(sock_dir.name) / "s.png"
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(srv.close)
        srv.bind(str(sock_path))
        real_dir = self.root / "real_sub"
        real_dir.mkdir()
        sym_dir = self.root / "sym_sub"
        sym_dir.symlink_to(real_dir)
        non_existent_dir = f"{self.root / 'brand_new_dir'}/"

        old_cwd = Path.cwd()
        os.chdir(self.root)
        try:
            for bad_path in (
                non_existent_dir,
                f"{self.root / 'dot_dir'}/.",
                f"{self.root / 'parent_dir'}/..",
                fifo_path,
                sock_path,
                "sym_sub/../escaped.png",
            ):
                with self.subTest(path=repr(bad_path)):
                    with self.assertRaises(hand.Refused):
                        chart_pkg.draw(stored, bad_path)
        finally:
            os.chdir(old_cwd)

        self.assertFalse((self.root / "brand_new_dir").exists())
        self.assertFalse((self.root / "escaped.png").exists())

    def test_main_rejects_non_string_items_invisible_fillers_and_broken_sequences_without_crashing(self) -> None:
        for bad_argv in (
            [123],
            ["read", "--days", 7],
            ["read\u3164"],
            ["read", "--coin", "btc\x00"],
            _BrokenSeq(),
        ):
            with self.subTest(argv=repr(bad_argv)):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    rc = chart_pkg.main(bad_argv)  # type: ignore[arg-type]
                self.assertEqual(rc, 1)
                payload = json.loads(out.getvalue().strip())
                self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
