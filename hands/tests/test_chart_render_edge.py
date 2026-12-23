"""Edge-case regression tests for hands/lib/teeny_hands/chart/render.py."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand
from teeny_hands.chart import render

T0 = 1789369200.0


class ChartRenderAdditionalEdgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_render_refuses_empty_generator_and_non_iterable_candles(self) -> None:
        path = render.path_for("tiny", 7)
        with self.assertRaises(hand.Refused):
            render.render((row for row in ()), path)
        with self.assertRaises(hand.Refused):
            render.render(123, path)  # type: ignore[arg-type]
        with self.assertRaises(hand.Refused):
            render.render("abc", path)  # type: ignore[arg-type]
        self.assertFalse(path.exists())

    def test_fmt_handles_negative_and_extreme_magnitudes_with_valid_glyphs(self) -> None:
        self.assertEqual(render._fmt(-5.0), "-5.00000")
        huge = render._fmt(1e300)
        self.assertLessEqual(len(huge), 16)
        self.assertIn("e+", huge)
        for ch in huge:
            self.assertIsNotNone(render._glyph(ch), f"missing glyph for {ch!r}")

    def test_render_writes_png_atomically_and_rejects_nul_path(self) -> None:
        candles = [(1, 1.0, 2.0, 0.5, 1.5)]
        with self.assertRaises(hand.Refused):
            render.render(candles, Path(str(self.root) + "/bad\x00.png"))
        path = render.path_for("tiny", 7)
        out = render.render(candles, path)
        self.assertTrue(path.exists())
        self.assertTrue(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(out["candles"], 1)
        # No leftover temporary files in chart directory
        leftovers = [p.name for p in path.parent.iterdir() if p != path]
        self.assertEqual(leftovers, [])



    def test_render_atomic_failure_preserves_existing_file_and_cleans_temp(self) -> None:
        candles = [(1, 1.0, 2.0, 0.5, 1.5)]
        path = render.path_for("tiny", 7)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"ORIGINAL_PNG")
        with mock.patch.object(render.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(hand.Refused):
                render.render(candles, path)
        self.assertEqual(path.read_bytes(), b"ORIGINAL_PNG")
        leftovers = [p.name for p in path.parent.iterdir() if p != path]
        self.assertEqual(leftovers, [])

    def test_render_supports_long_destination_filename(self) -> None:
        candles = [(1, 1.0, 2.0, 0.5, 1.5)]
        long_path = self.root / ("a" * 245 + ".png")
        out = render.render(candles, long_path)
        self.assertTrue(long_path.exists())
        self.assertEqual(out["candles"], 1)


if __name__ == "__main__":
    unittest.main()
