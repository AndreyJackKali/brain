"""Tests for embryo make_release.py edge cases: non-finite loss points, added_tokens/list vocab, and stale symlinks."""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EMBRYO = REPO / "brain" / "skills" / "own-model" / "embryo"


def load_release():
    spec = importlib.util.spec_from_file_location("embryo_make_release_edge", EMBRYO / "make_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MakeReleaseEdgeTest(unittest.TestCase):
    def test_png_skips_non_finite_loss_points_instead_of_crashing(self):
        release = load_release()
        data = release.png(
            {"books": [(0.0, float("nan")), (25.0, 3.0), (50.0, float("inf")), (100.0, 2.5)]},
            160, 120,
        )
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        only_nan = release.png({"books": [(0.0, float("nan"))]}, 160, 120)
        self.assertTrue(only_nan.startswith(b"\x89PNG\r\n\x1a\n"))
        expected = release.png({"books": [(25.0, 3.0), (100.0, 2.5)]}, 160, 120)
        self.assertEqual(data, expected)
        self.assertNotEqual(data, only_nan)

    def test_block_at_bans_added_tokens_and_list_shaped_vocab(self):
        release = load_release()
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "tok_added.json"
            p1.write_text(json.dumps({
                "model": {"vocab": {"hi": 0, "@": 7}},
                "added_tokens": [{"id": 99, "content": "<@user>"}, {"id": 100, "content": "<pad>"}],
            }), encoding="utf-8")
            cfg = release.block_at({}, str(p1))
            self.assertEqual(cfg["bad_words_ids"], [[7], [99]])

            p2 = Path(tmp) / "tok_unigram.json"
            p2.write_text(json.dumps({
                "model": {"vocab": [["hi", -1.0], ["@", -2.0], ["x@y", -3.0]]},
            }), encoding="utf-8")
            cfg2 = release.block_at({}, str(p2))
            self.assertEqual(cfg2["bad_words_ids"], [[1], [2]])

    def test_main_removes_broken_symlink_in_bundle_before_copying(self):
        release = load_release()
        with tempfile.TemporaryDirectory() as tmp:
            run_dir, bundle = Path(tmp) / "run", Path(tmp) / "bundle"
            (run_dir / "release").mkdir(parents=True)
            (run_dir / "release" / "model.safetensors").write_bytes(b"weights")
            (run_dir / "loss.csv").write_text("stage,step,train_loss,eval_loss\nbase,0,,2.5\n", encoding="utf-8")
            (run_dir / "gen.json").write_text(json.dumps({"p": {"embryo": ["ok \u2014 hi"], "base": ["ok"]}}), encoding="utf-8")
            (run_dir / "evals.json").write_text(json.dumps({
                "base_books": 2.5, "final_books": 2.4, "base_chat": {"voice": 3.0}, "final_chat": {"voice": 2.8}
            }), encoding="utf-8")
            (run_dir / "run.json").write_text('{"fingerprint": "x"}', encoding="utf-8")
            bundle.mkdir()
            dangling = bundle / "model.safetensors"
            os.symlink(str(Path(tmp) / "nonexistent_dir" / "target"), str(dangling))
            release.main(str(run_dir), str(bundle))
            self.assertFalse(dangling.is_symlink())
            self.assertEqual(dangling.read_bytes(), b"weights")


if __name__ == "__main__":
    unittest.main()
