"""Regression tests for sample.py word-joiner/Unicode-linebreak normalization, prompt setup trimming, and system template wiring."""
from __future__ import annotations

import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
SAMPLE_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "sample.py"


def load_sample():
    spec = importlib.util.spec_from_file_location("embryo_sample_808", SAMPLE_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeTensor:
    def __init__(self, rows):
        self.rows = rows
        self.shape = (len(rows), len(rows[0]) if rows else 0)

    def to(self, _dev):
        return self

    def __iter__(self):
        return iter(self.rows)


class EmbryoSampleInvisibleAndTemplateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = load_sample()

    def test_unique_and_ask_strip_word_joiner_soft_hyphen_and_unicode_separators(self) -> None:
        with self.assertRaises(ValueError):
            self.sample.ask("rewrite", " \u2060\u00ad\u2028 ")
        deduped = self.sample.unique(["\u2060", "gm.", "gm.\u2060 ", "\u00adgm.", "still awake"])
        self.assertEqual(deduped, ["gm.", "still awake"])

    def test_candidates_rejects_word_joiner_blank_trims_trailing_space_and_splits_unicode_breaks(self) -> None:
        seen_messages = []

        class DummyTok:
            pad_token_id = 0
            eos_token_id = 0

            def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True):
                seen_messages.append(messages)
                return messages[0]["content"]

            def __call__(self, _text, return_tensors="pt", add_special_tokens=False):
                return types.SimpleNamespace(input_ids=FakeTensor([[1, 2]]), attention_mask=FakeTensor([[1, 1]]))

            def decode(self, ids, skip_special_tokens=True):
                return "first\u2028second\u2029third\x85fourth"

        class DummyModel:
            device = "cpu"

            def generate(self, x, **_kwargs):
                return [[1, 2, 3, 4]]

        fake_torch = types.SimpleNamespace(no_grad=lambda: mock.MagicMock(__enter__=lambda s: None, __exit__=lambda s, *a: False))
        with mock.patch.dict(sys.modules, {"torch": fake_torch}):
            with self.assertRaises(ValueError):
                self.sample.candidates(DummyModel(), DummyTok(), " \u2060\u00ad ", 1)
            out = self.sample.candidates(DummyModel(), DummyTok(), "gm.   \u2060", 1)
        self.assertEqual(seen_messages[0][0]["content"], "gm.")
        self.assertEqual(out, ["first / second / third / fourth"])

    def test_load_applies_with_system_caps_threads_and_rejects_control_chars_in_model(self) -> None:
        smol_tpl = "{% set system_message = 'You are a helpful AI assistant named SmolLM, trained by Hugging Face' %}"
        fake_tok = types.SimpleNamespace(chat_template=smol_tpl)
        fake_model = mock.MagicMock()
        fake_model.eval.return_value = "eval-model"
        fake_torch = types.SimpleNamespace(set_num_threads=mock.MagicMock())
        fake_tf = types.SimpleNamespace(
            AutoTokenizer=types.SimpleNamespace(from_pretrained=mock.MagicMock(return_value=fake_tok)),
            AutoModelForCausalLM=types.SimpleNamespace(from_pretrained=mock.MagicMock(return_value=fake_model)),
        )
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}):
            with mock.patch.dict(os.environ, {"THREADS": "2048", "MODEL": "teenydroid/embryo"}, clear=False):
                with self.assertRaises(ValueError):
                    self.sample.load()
            with mock.patch.dict(os.environ, {"THREADS": "4", "MODEL": "teenydroid/embryo\n"}, clear=False):
                with self.assertRaises(ValueError):
                    self.sample.load()
            with mock.patch.dict(os.environ, {"THREADS": "4", "MODEL": "teenydroid/embryo"}, clear=False):
                loaded_model, loaded_tok = self.sample.load()
        self.assertEqual(loaded_model, "eval-model")
        self.assertIn("you are teeny.", loaded_tok.chat_template)


if __name__ == "__main__":
    unittest.main()
