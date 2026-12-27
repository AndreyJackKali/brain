"""Regression tests for embryo sample.py device placement, pad_token_id, and prompt/env guards."""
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
    spec = importlib.util.spec_from_file_location("embryo_sample_device_pad", SAMPLE_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoSampleDeviceAndPadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = load_sample()

    def test_ask_rejects_unknown_mode_and_blank_text_and_strips_leading_whitespace(self) -> None:
        with self.assertRaises(ValueError):
            self.sample.ask("unknown", "hello")
        for mode in ("rewrite", "summarize", "theory", "ask"):
            for blank in ("", "   ", "\n\t "):
                with self.subTest(mode=mode, blank=blank):
                    with self.assertRaises(ValueError):
                        self.sample.ask(mode, blank)
        self.assertEqual(
            self.sample.ask("rewrite", "  \nThe meeting moved.  \n"),
            "rewrite this in your voice: The meeting moved.",
        )
        self.assertEqual(self.sample.ask("doom", "   "), "post something doomer")

    def test_candidates_moves_inputs_to_model_device_and_handles_list_eos_and_blank_lines(self) -> None:
        moved_to: list[str] = []
        seen_kwargs: dict[str, object] = {}

        class FakeIds:
            shape = (1, 3)

            def to(self, device):
                moved_to.append(str(device))
                return self

        class FakeTok:
            pad_token_id = None
            eos_token_id = [2, 32000]

            def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=True):
                return "chat-prompt"

            def __call__(self, text, return_tensors="pt", add_special_tokens=False):
                return types.SimpleNamespace(input_ids=FakeIds())

            def decode(self, tokens, skip_special_tokens=True):
                return "first paragraph\n\n   \nsecond paragraph"

        class FakeParam:
            device = "cuda:0"

        class FakeModel:
            def parameters(self):
                yield FakeParam()

            def generate(self, x, **kwargs):
                seen_kwargs.update(kwargs)
                return [[10, 11, 12, 99]]

        class FakeNoGrad:
            def __enter__(self):
                return None

            def __exit__(self, *args):
                return False

        fake_torch = types.SimpleNamespace(no_grad=FakeNoGrad)
        with mock.patch.dict(sys.modules, {"torch": fake_torch}):
            out = self.sample.candidates(FakeModel(), FakeTok(), "say hi", 1)

        self.assertEqual(moved_to, ["cuda:0"])
        self.assertEqual(seen_kwargs.get("pad_token_id"), 2)
        self.assertEqual(out, ["first paragraph / second paragraph"])

    def test_load_rejects_blank_model_and_non_ascii_or_underscored_threads(self) -> None:
        fake_torch = types.SimpleNamespace(set_num_threads=mock.Mock())
        fake_tf = types.SimpleNamespace(AutoModelForCausalLM=mock.Mock(), AutoTokenizer=mock.Mock())
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}):
            for bad_threads in ("1_6", "+4", "\u0664"):
                with mock.patch.dict(os.environ, {"THREADS": bad_threads}, clear=False):
                    with self.assertRaises(ValueError, msg=repr(bad_threads)):
                        self.sample.load()
            for bad_model in ("", "   "):
                with mock.patch.dict(os.environ, {"THREADS": "4", "MODEL": bad_model}, clear=False):
                    with self.assertRaises(ValueError, msg=repr(bad_model)):
                        self.sample.load()
            fake_tf.AutoModelForCausalLM.from_pretrained.assert_not_called()


if __name__ == "__main__":
    unittest.main()
