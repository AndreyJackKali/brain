"""Regression tests for make_release.py bundle target symlink/file guards, UTF-8 BOM records, and extreme PNG spans."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MOD_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "make_release.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("embryo_make_release_811", MOD_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_run(run_dir: Path, *, bom: bool = False) -> None:
    prefix = "\ufeff" if bom else ""
    rel = run_dir / "release"
    rel.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.json").write_text(prefix + json.dumps({"fingerprint": "fp-811"}), encoding="utf-8")
    (run_dir / "loss.csv").write_text(
        prefix + "stage,step,train_loss,eval_loss\nbooks,50,2.2,2.0\nchat,100,1.9,1.7\n",
        encoding="utf-8",
    )
    (run_dir / "evals.json").write_text(
        prefix + json.dumps({
            "base_books": 3.1,
            "final_books": 2.0,
            "base_chat": {"voice": 4.2},
            "final_chat": {"voice": 3.3},
        }),
        encoding="utf-8",
    )
    (run_dir / "gen.json").write_text(
        prefix + json.dumps({"gm": {"embryo": ["still running"], "base": ["hello"]}}),
        encoding="utf-8",
    )
    (rel / "model.safetensors").write_bytes(b"weights-811")
    (rel / "generation_config.json").write_text(prefix + json.dumps({"temperature": 0.8}), encoding="utf-8")
    (rel / "tokenizer_config.json").write_text(prefix + json.dumps({"model_max_length": 512}), encoding="utf-8")
    (rel / "chat_template.jinja").write_text(prefix + "{{ messages[0]['content'] }}", encoding="utf-8")
    (rel / "tokenizer.json").write_text(
        prefix + json.dumps({"model": {"vocab": {"hello": 1, "@teeny": 9}}}),
        encoding="utf-8",
    )


class MakeReleaseBundleAndBomTest(unittest.TestCase):
    def setUp(self) -> None:
        self.mr = load_mod()

    def test_main_refuses_symlinked_or_non_directory_bundle_and_data_targets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "run"
            write_run(run_dir)

            outside = root / "outside_bundle"
            outside.mkdir()
            keep = outside / "model.safetensors"
            keep.write_bytes(b"protected-weights")

            sym_bundle = root / "sym_bundle"
            sym_bundle.symlink_to(outside)
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_dir), str(sym_bundle))
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_dir), str(sym_bundle) + "/")
            self.assertEqual(keep.read_bytes(), b"protected-weights")

            file_bundle = root / "file_bundle"
            file_bundle.write_text("not-a-dir", encoding="utf-8")
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_dir), str(file_bundle))

            bundle_sym_data = root / "bundle_sym_data"
            bundle_sym_data.mkdir()
            (bundle_sym_data / "data").symlink_to(outside)
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_dir), str(bundle_sym_data))

            bundle_file_data = root / "bundle_file_data"
            bundle_file_data.mkdir()
            (bundle_file_data / "data").write_text("not-a-dir", encoding="utf-8")
            with self.assertRaises(SystemExit):
                self.mr.main(str(run_dir), str(bundle_file_data))

    def test_bom_prefixed_records_and_release_configs_preserve_series_and_at_bans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "run_bom"
            write_run(run_dir, bom=True)
            rows, samples, made = self.mr.read_records(str(run_dir))
            series = self.mr.held_out_series(rows)
            self.assertEqual(series["books"], [(50.0, 2.0)])
            self.assertEqual(series["voice"], [(150.0, 1.7)])
            self.assertEqual(made, {"fingerprint": "fp-811"})
            self.assertIn("still running", samples)

            bundle = root / "bundle_ok"
            with contextlib.redirect_stdout(io.StringIO()):
                self.mr.main(str(run_dir), str(bundle))
            gen_cfg = json.loads((bundle / "generation_config.json").read_text(encoding="utf-8"))
            self.assertIn([9], gen_cfg["bad_words_ids"])
            tok_cfg = json.loads((bundle / "tokenizer_config.json").read_text(encoding="utf-8"))
            self.assertEqual(tok_cfg["chat_template"], "{{ messages[0]['content'] }}")

    def test_png_handles_extreme_finite_coordinate_spans_without_overflow_nan(self) -> None:
        chart = self.mr.png({"books": [(0.0, -1e308), (1e308, 1e308)]}, width=64, height=32)
        self.assertTrue(chart.startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()
