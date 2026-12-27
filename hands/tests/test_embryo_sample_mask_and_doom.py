"""sample.py hands generate() the prompt's own attention mask, and doom refuses a text it would drop."""
from __future__ import annotations

import importlib.util
import io
import sys
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "brain" / "skills" / "own-model" / "embryo" / "sample.py"


def load_sample():
    spec = importlib.util.spec_from_file_location("embryo_sample_mask", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeTensor:
    shape = (1, 3)

    def __init__(self, name: str, device: str = "cpu") -> None:
        self.name, self.device = name, device

    def to(self, device: str) -> "FakeTensor":
        return FakeTensor(self.name, device)


class FakeTok:
    pad_token_id = 0
    eos_token_id = 2

    def __init__(self, **encoded) -> None:
        self.encoded = encoded

    def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=True):
        return "prompt"

    def __call__(self, text, return_tensors="pt", add_special_tokens=False):
        return types.SimpleNamespace(**self.encoded)

    def decode(self, tokens, skip_special_tokens=True):
        return "a line"


class FakeModel:
    device = "cuda:0"

    def __init__(self) -> None:
        self.seen: dict = {}

    def generate(self, x, **kwargs):
        self.seen = {"input_ids": x, **kwargs}
        return [[0, 0, 0, 1]]


class FakeNoGrad:
    def __enter__(self):
        return None

    def __exit__(self, *a):
        return False


class SampleMaskAndDoomTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = load_sample()

    def generate(self, **encoded) -> dict:
        model = FakeModel()
        with mock.patch.dict(sys.modules, {"torch": types.SimpleNamespace(no_grad=FakeNoGrad)}):
            self.assertEqual(self.sample.candidates(model, FakeTok(**encoded), "hi", 1), ["a line"])
        return model.seen

    def test_generate_gets_the_tokenizers_mask_on_the_models_device(self) -> None:
        seen = self.generate(input_ids=FakeTensor("ids"), attention_mask=FakeTensor("mask"))
        self.assertIn("attention_mask", seen)
        self.assertEqual((seen["attention_mask"].name, seen["attention_mask"].device), ("mask", "cuda:0"))
        self.assertEqual((seen["input_ids"].name, seen["input_ids"].device), ("ids", "cuda:0"))

    def test_a_tokenizer_that_gives_no_mask_still_generates(self) -> None:
        self.assertNotIn("attention_mask", self.generate(input_ids=FakeTensor("ids")))

    def test_doom_refuses_a_text_before_loading_and_still_runs_without_one(self) -> None:
        asked: list[str] = []
        with mock.patch.object(self.sample, "load", return_value=(None, None)) as m_load, \
                mock.patch.object(self.sample, "candidates", lambda model, tok, user, n: asked.append(user) or ["a line"]):
            for text in (["the moon"], ["the moon", "the sun"]):
                err = io.StringIO()
                with self.subTest(text=text), redirect_stderr(err), redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as ctx:
                        self.sample.main(["doom", *text])
                    self.assertEqual(ctx.exception.code, 2)
                    self.assertIn("doom takes no text", err.getvalue())
            m_load.assert_not_called()
            with redirect_stdout(io.StringIO()):
                self.assertEqual(self.sample.main(["doom", "-n", "2"]), 0)
        self.assertEqual(asked, ["post something doomer"])


if __name__ == "__main__":
    unittest.main()
