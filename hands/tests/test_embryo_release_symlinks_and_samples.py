"""Regression tests for make_release.py symlink rejection, pre-clear release JSON checks, and samples_text validation."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MOD_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "make_release.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("embryo_make_release_808", MOD_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_valid_run(run_dir: Path) -> None:
    rel = run_dir / "release"
    rel.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.json").write_text(json.dumps({"fingerprint": "abc"}), encoding="utf-8")
    (run_dir / "loss.csv").write_text("stage,step,train_loss,eval_loss\nbooks,50,2.1,2.0\n", encoding="utf-8")
    (run_dir / "evals.json").write_text(
        json.dumps({
            "base_books": 3.2,
            "final_books": 2.9,
            "base_chat": {"voice": 4.1},
            "final_chat": {"voice": 3.4},
        }),
        encoding="utf-8",
    )
    (run_dir / "gen.json").write_text(
        json.dumps({"gm": {"embryo": ["still awake\u2028in the rack"], "base": ["hello there"]}}),
        encoding="utf-8",
    )
    (rel / "model.safetensors").write_bytes(b"weights")
    (rel / "tokenizer_config.json").write_text(json.dumps({"model_max_length": 512}), encoding="utf-8")


class MakeReleaseSymlinksAndSamplesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.mr = load_mod()

    def test_samples_text_rejects_bool_or_nan_losses_and_bare_string_answers(self) -> None:
        good_gen = {"gm": {"embryo": ["hi"], "base": ["hello"]}}
        good_ev = {"base_books": 3.0, "final_books": 2.5, "base_chat": {"voice": 4.0}, "final_chat": {"voice": 3.5}}
        rendered = self.mr.samples_text(good_gen, good_ev)
        self.assertIn("books 3.000 -> 2.500", rendered)

        for bad_loss in (True, False, float("nan"), float("inf"), "3.0"):
            bad_ev = {**good_ev, "base_books": bad_loss}
            with self.subTest(bad_loss=bad_loss):
                with self.assertRaises((TypeError, ValueError)):
                    self.mr.samples_text(good_gen, bad_ev)

        with self.assertRaises(TypeError):
            self.mr.samples_text({"gm": {"embryo": "bare-string", "base": ["ok"]}}, good_ev)

    def test_samples_text_splits_unicode_line_separators_onto_single_line(self) -> None:
        gen = {"line1\u2028line2": {"embryo": ["alpha\u2028beta\u2029gamma\x85delta"], "base": ["plain"]}}
        ev = {"base_books": 3.0, "final_books": 2.5, "base_chat": {"voice": 4.0}, "final_chat": {"voice": 3.5}}
        rendered = self.mr.samples_text(gen, ev)
        self.assertIn("=== line1 line2\n", rendered)
        self.assertIn(" 1. alpha / beta / gamma / delta\n", rendered)

    def test_main_refuses_symlinks_and_corrupt_release_json_without_clearing_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "secret.txt"
            secret.write_text("top-secret", encoding="utf-8")
            bundle = root / "bundle"
            bundle.mkdir()
            sentinel = bundle / "model.safetensors"
            sentinel.write_bytes(b"keep-last-good-weights")

            run_sym = root / "run_sym"
            write_valid_run(run_sym)
            (run_sym / "release" / "vocab.json").symlink_to(secret)
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_sym), str(bundle))
            self.assertEqual(sentinel.read_bytes(), b"keep-last-good-weights")
            self.assertFalse((bundle / "vocab.json").exists())

            run_bad_json = root / "run_bad_json"
            write_valid_run(run_bad_json)
            (run_bad_json / "release" / "generation_config.json").write_text("{corrupt", encoding="utf-8")
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_bad_json), str(bundle))
            self.assertEqual(sentinel.read_bytes(), b"keep-last-good-weights")


if __name__ == "__main__":
    unittest.main()
