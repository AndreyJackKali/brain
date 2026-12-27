"""Regression tests for make_release.py nested bundle overlap, malformed loss rows, token bans, and PNG bounds."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "brain" / "skills" / "own-model" / "embryo" / "make_release.py"


def load_release():
    spec = importlib.util.spec_from_file_location("embryo_make_release_overlap_rows", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_run(run_dir: Path) -> None:
    (run_dir / "release").mkdir(parents=True, exist_ok=True)
    (run_dir / "release" / "model.safetensors").write_bytes(b"weights-v1")
    (run_dir / "release" / "tokenizer.json").write_text(
        json.dumps({"model": {"vocab": {"hi": 0, "@": 5}}}),
        encoding="utf-8",
    )
    (run_dir / "loss.csv").write_text(
        "stage,step,train_loss,eval_loss\nbase,0,,2.9\nbooks,50,2.8,2.7\nchat,50,4.2,4.0\n",
        encoding="utf-8",
    )
    (run_dir / "gen.json").write_text(
        json.dumps({"prompt\nline": {"embryo": ["first\n\nsecond\n"], "base": ["ok\n"]}}),
        encoding="utf-8",
    )
    (run_dir / "evals.json").write_text(
        json.dumps({
            "base_books": 2.9,
            "final_books": 2.7,
            "base_chat": {"voice": 4.5},
            "final_chat": {"voice": 4.0},
        }),
        encoding="utf-8",
    )
    (run_dir / "run.json").write_text(json.dumps({"fingerprint": "abc"}), encoding="utf-8")


class MakeReleaseOverlapAndRowsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.release = load_release()

    def test_refuses_nested_bundle_inside_run_or_run_inside_bundle_and_stale_target_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "parent_bundle" / "run"
            write_run(run_dir)
            for bad_bundle in (run_dir / "sub_bundle", run_dir / "release" / "sub", root / "parent_bundle"):
                with self.subTest(bundle=str(bad_bundle)):
                    with self.assertRaises(SystemExit):
                        self.release.main(str(run_dir), str(bad_bundle))
            self.assertEqual((run_dir / "release" / "model.safetensors").read_bytes(), b"weights-v1")

            clean_bundle = root / "clean_bundle"
            (clean_bundle / "samples.txt").mkdir(parents=True)
            with self.assertRaises(SystemExit):
                self.release.main(str(run_dir), str(clean_bundle))

    def test_held_out_series_skips_malformed_or_negative_rows_and_pops_interleaved_replays(self) -> None:
        rows = [
            {"stage": "base", "step": "0", "eval_loss": "3.0"},
            {"stage": " books ", "step": "50", "eval_loss": "2.8"},
            {"stage": "books", "step": "100", "eval_loss": "2.6"},
            {"stage": "books", "step": "", "eval_loss": "2.5"},
            {"stage": "books", "step": "bad", "eval_loss": "2.5"},
            {"stage": "books", "step": "120", "eval_loss": "n/a"},
            {"stage": "books", "step": "-10", "eval_loss": "2.1"},
            {"stage": None, "step": "150", "eval_loss": "2.4"},
            {"stage": "chat", "step": "50", "eval_loss": "4.5"},
            # Re-ran books from step 100 after chat row already existed in loss.csv:
            {"stage": "books", "step": "100", "eval_loss": "2.65"},
        ]
        got = self.release.held_out_series(rows)
        self.assertEqual(got["books"], [(0.0, 3.0), (50.0, 2.8), (100.0, 2.65)])
        self.assertEqual(got["voice"], [(150.0, 4.5)])

    def test_block_at_handles_null_model_negative_ids_and_malformed_bad_words(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tok_null = Path(tmp) / "tok_null.json"
            tok_null.write_text(
                json.dumps({
                    "model": None,
                    "added_tokens": [
                        {"id": -1, "content": "@neg"},
                        {"id": True, "content": "@bool"},
                        {"id": 12, "content": "@ok"},
                    ],
                }),
                encoding="utf-8",
            )
            cfg = self.release.block_at({"bad_words_ids": [3, [12], [], None, [True], [-4]]}, str(tok_null))
            self.assertEqual(cfg["bad_words_ids"], [[3], [12]])

    def test_png_scales_margin_for_small_canvases_rejects_bad_dims_and_formats_samples(self) -> None:
        import struct
        import zlib

        for bad_w, bad_h in ((3, 120), (120, 3), (0, 200), (-10, 200), (True, 200), (200, False)):
            with self.subTest(w=bad_w, h=bad_h):
                with self.assertRaises(ValueError):
                    self.release.png({"books": [(0.0, 1.0)]}, bad_w, bad_h)

        # On a 64x32 canvas, a fixed 40px margin put the X-axis at y = -8 (off-canvas) and inverted scaling.
        small = self.release.png({"books": [(0.0, 3.0), (50.0, 2.5)]}, 64, 32)
        idat = small.index(b"IDAT")
        idat_len = struct.unpack(">I", small[idat - 4:idat])[0]
        raw = zlib.decompress(small[idat + 4:idat + 4 + idat_len])
        stride = 1 + 64 * 3
        rows_rgb = [raw[r * stride + 1:(r + 1) * stride] for r in range(32)]
        # Horizontal X-axis must appear inside the 32-row canvas as a contiguous run of black pixels.
        self.assertTrue(any(b"\x00\x00\x00" * 20 in row for row in rows_rgb))
        self.assertTrue(any(bytes((37, 99, 235)) in row for row in rows_rgb))

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            bundle_dir = Path(tmp) / "bundle"
            write_run(run_dir)
            self.release.main(str(run_dir), str(bundle_dir))
            samples = (bundle_dir / "samples.txt").read_text(encoding="utf-8")
            self.assertIn("=== prompt line\n", samples)
            self.assertIn(" 1. first / second\n", samples)
            self.assertIn(" 1. ok\n", samples)

        with mock.patch("sys.argv", ["make_release.py", "only_one"]):
            with self.assertRaises(SystemExit):
                self.release.cli()


if __name__ == "__main__":
    unittest.main()
