"""Edge-case tests for brain/skills/own-model/embryo/sample.py."""
from __future__ import annotations

import importlib.util
import io
import os
import sys
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
EMBRYO = REPO / "brain" / "skills" / "own-model" / "embryo"


def load_sample():
    spec = importlib.util.spec_from_file_location("embryo_sample_edge", EMBRYO / "sample.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoSampleEdgeTest(unittest.TestCase):
    def test_main_rejects_non_positive_n_before_loading_model(self) -> None:
        sample = load_sample()
        with mock.patch.object(sample, "load") as m_load:
            for bad_n in ("0", "-3"):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    sample.main(["doom", "-n", bad_n])
                self.assertEqual(ctx.exception.code, 2)
            m_load.assert_not_called()

    def test_candidates_guards_bounds_and_normalizes_crlf(self) -> None:
        sample = load_sample()
        for bad_n in (0, -1, True, False):
            with self.assertRaises(ValueError, msg=repr(bad_n)):
                sample.candidates(object(), object(), "hi", bad_n)
        for bad_max in (0, -5, False):
            with self.assertRaises(ValueError, msg=repr(bad_max)):
                sample.candidates(object(), object(), "hi", 1, max_new_tokens=bad_max)

        class FakeTensor:
            shape = (1, 2)

        class FakeTok:
            eos_token_id = 0
            def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=True):
                return "prompt"
            def __call__(self, text, return_tensors="pt", add_special_tokens=False):
                return types.SimpleNamespace(input_ids=FakeTensor())
            def decode(self, tokens, skip_special_tokens=True):
                return "line one\r\nline two\rline three"

        class FakeModel:
            def generate(self, *args, **kwargs):
                return [[0, 0, 1]]

        class FakeNoGrad:
            def __enter__(self): return None
            def __exit__(self, *a): return False

        fake_torch = types.SimpleNamespace(no_grad=FakeNoGrad)
        with mock.patch.dict(sys.modules, {"torch": fake_torch}):
            out = sample.candidates(FakeModel(), FakeTok(), "hi", 1)
        self.assertEqual(out, ["line one / line two / line three"])

    def test_load_rejects_invalid_threads_env(self) -> None:
        sample = load_sample()
        fake_torch = types.SimpleNamespace(set_num_threads=mock.Mock())
        fake_tf = types.SimpleNamespace(AutoModelForCausalLM=mock.Mock(), AutoTokenizer=mock.Mock())
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}):
            for bad in ("0", "-4", "abc"):
                with mock.patch.dict(os.environ, {"THREADS": bad}):
                    with self.assertRaises(ValueError, msg=repr(bad)):
                        sample.load()
            fake_torch.set_num_threads.assert_not_called()


if __name__ == "__main__":
    unittest.main()
