"""Regression tests for sample.py 2D sequence prompt length, invisible fillers, MODEL validation, and CLI stdio guards."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
SAMPLE_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "sample.py"


def _load_sample():
    spec = importlib.util.spec_from_file_location("embryo_sample_811b", SAMPLE_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoSampleShapeAndModelGuardsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = _load_sample()

    def test_candidates_slices_full_prompt_length_for_2d_sequence_without_shape(self) -> None:
        decoded_slices: list[list[int]] = []

        class SeqBatchTok:
            pad_token_id = 0
            eos_token_id = 0

            def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True):
                return messages[0]["content"]

            def __call__(self, _text, return_tensors="pt", add_special_tokens=False):
                # 2D batch sequence without a numpy/torch .shape attribute: 1 row of 3 prompt tokens.
                return types.SimpleNamespace(input_ids=[[101, 102, 103]], attention_mask=[[1, 1, 1]])

            def decode(self, ids, skip_special_tokens=True):
                decoded_slices.append(list(ids))
                return "clean completion"

        class DummyModel:
            device = None

            def generate(self, _x, **_kwargs):
                return [[101, 102, 103, 201, 202]]

        fake_torch = types.SimpleNamespace(
            no_grad=lambda: mock.MagicMock(__enter__=lambda s: None, __exit__=lambda s, *a: False)
        )
        with mock.patch.dict(sys.modules, {"torch": fake_torch}):
            out = self.sample.candidates(DummyModel(), SeqBatchTok(), "cables hum", 1)
        self.assertEqual(out, ["clean completion"])
        self.assertEqual(decoded_slices, [[201, 202]])

    def test_ask_candidates_and_unique_reject_invisible_fillers_surrogates_and_combining_only_text(self) -> None:
        for bad in ("\u3164", " \u2800 ", "\uffa0", "\ufe0f", "\u0301", "bad\x00line", "bad\ud800line"):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(ValueError):
                    self.sample.ask("rewrite", bad)
                with self.assertRaises(ValueError):
                    self.sample.candidates(object(), object(), bad, 1)
        self.assertEqual(
            self.sample.unique(["\u3164", "\u2800", "\u0301", "\u3164server warm\u2800", "server warm"]),
            ["server warm"],
        )

    def test_load_rejects_flag_injection_bidi_fillers_and_surrogates_in_model(self) -> None:
        fake_torch = types.SimpleNamespace(set_num_threads=mock.MagicMock())
        fake_tf = types.SimpleNamespace(
            AutoTokenizer=types.SimpleNamespace(from_pretrained=mock.MagicMock()),
            AutoModelForCausalLM=types.SimpleNamespace(from_pretrained=mock.MagicMock()),
        )
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}):
            for bad_model in ("-flag", "  --evil", "teenydroid/\u202eembryo", "teenydroid/\u3164", "bad\udcffmodel"):
                with self.subTest(model=repr(bad_model)):
                    with mock.patch.dict(os.environ, {"THREADS": "2", "MODEL": bad_model}, clear=False):
                        with self.assertRaises(ValueError):
                            self.sample.load()
            fake_tf.AutoTokenizer.from_pretrained.assert_not_called()

    def test_main_rejects_non_sequence_argv_and_handles_broken_or_missing_stdout(self) -> None:
        for bad_argv in (None, "doom", b"doom", [123]):
            with self.subTest(argv=repr(bad_argv)):
                with (
                    contextlib.redirect_stderr(io.StringIO()),
                    contextlib.redirect_stdout(io.StringIO()),
                    self.assertRaises(SystemExit) as ctx,
                ):
                    self.sample.main(bad_argv)  # type: ignore[arg-type]
                self.assertEqual(ctx.exception.code, 2)

        with (
            mock.patch.object(self.sample, "load", return_value=(object(), object())),
            mock.patch.object(self.sample, "candidates", return_value=["still dark"]),
            mock.patch.object(sys, "stdout", None),
        ):
            self.assertEqual(self.sample.main(["doom", "-n", "1"]), 1)


if __name__ == "__main__":
    unittest.main()
