"""Regression tests for make_release.py generation_config creation, self-overwrite guards, and NaN/multiline handling."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "brain" / "skills" / "own-model" / "embryo" / "make_release.py"


def load_release():
    spec = importlib.util.spec_from_file_location("embryo_make_release_bundle", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_finished_run(run_dir: Path, *, with_gen_config: bool = False) -> None:
    (run_dir / "release").mkdir(parents=True, exist_ok=True)
    (run_dir / "release" / "model.safetensors").write_bytes(b"trained-weights")
    (run_dir / "release" / "tokenizer.json").write_text(
        json.dumps({"model": {"vocab": {"hello": 0, "@": 4, "user@": 8}}}),
        encoding="utf-8",
    )
    if with_gen_config:
        (run_dir / "release" / "generation_config.json").write_text(
            json.dumps({"eos_token_id": 2}),
            encoding="utf-8",
        )
    (run_dir / "loss.csv").write_text(
        "stage,step,train_loss,eval_loss\nbase,0,,2.9\nbooks,50,2.8,2.7\nchat,50,4.2,4.0\n",
        encoding="utf-8",
    )
    (run_dir / "gen.json").write_text(
        json.dumps({"prompt:": {"embryo": ["first line\r\nsecond line"], "base": ["plain\rline"]}}),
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


class MakeReleaseBundleSafetyTest(unittest.TestCase):
    def test_writes_generation_config_defaults_and_at_bans_when_release_lacks_one(self) -> None:
        release = load_release()
        with tempfile.TemporaryDirectory() as tmp:
            run_dir, bundle_dir = Path(tmp) / "run", Path(tmp) / "bundle"
            write_finished_run(run_dir, with_gen_config=False)
            release.main(str(run_dir), str(bundle_dir))
            gpath = bundle_dir / "generation_config.json"
            self.assertTrue(gpath.exists(), "generation_config.json must be created even if absent in release/")
            cfg = json.loads(gpath.read_text(encoding="utf-8"))
            self.assertEqual(cfg["repetition_penalty"], 1.1)
            self.assertEqual(cfg["no_repeat_ngram_size"], 4)
            self.assertTrue(cfg["do_sample"])
            self.assertEqual(cfg["bad_words_ids"], [[4], [8]])

            samples = (bundle_dir / "samples.txt").read_text(encoding="utf-8")
            self.assertIn(" 1. first line / second line\n", samples)
            self.assertIn(" 1. plain / line\n", samples)

    def test_refuses_in_place_bundle_matching_run_or_release_without_deleting_files(self) -> None:
        release = load_release()
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            write_finished_run(run_dir, with_gen_config=True)
            for bad_bundle in (run_dir, run_dir / "release", Path(tmp) / "run" / "." / "release"):
                with self.assertRaises(SystemExit):
                    release.main(str(run_dir), str(bad_bundle))
                self.assertEqual((run_dir / "release" / "model.safetensors").read_bytes(), b"trained-weights")
                self.assertTrue((run_dir / "loss.csv").exists())

    def test_held_out_series_ignores_nan_eval_loss_for_voice_offset_while_popping_replayed_steps(self) -> None:
        release = load_release()
        rows = [
            {"stage": "base", "step": "0", "train_loss": "", "eval_loss": "3.0"},
            {"stage": "books", "step": "50", "train_loss": "", "eval_loss": "2.8"},
            {"stage": "books", "step": "100", "train_loss": "", "eval_loss": "nan"},
            {"stage": "chat", "step": "50", "train_loss": "", "eval_loss": "4.6"},
            {"stage": "chat", "step": "100", "train_loss": "", "eval_loss": "4.4"},
            # Killed after 100, resumed from 60, step 100 hit an empty/NaN eval, then step 150 succeeded:
            {"stage": "chat", "step": "100", "train_loss": "", "eval_loss": "nan"},
            {"stage": "chat", "step": "150", "train_loss": "", "eval_loss": "4.2"},
        ]
        got = release.held_out_series(rows)
        self.assertEqual(got["books"], [(0.0, 3.0), (50.0, 2.8)])
        # Voice starts after the last finite books point (50.0), and lost step 100 (4.4) was popped by replay.
        self.assertEqual(got["voice"], [(100.0, 4.6), (200.0, 4.2)])


if __name__ == "__main__":
    unittest.main()
