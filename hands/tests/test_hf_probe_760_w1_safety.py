"""Safety regression tests for hands/lib/teeny_hands/hf/probe.py."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from teeny_hands.hf import probe


class _FakeIds:
    def __init__(self, tokens: list[int]) -> None:
        self._tokens = tokens
        self.shape = (1, len(tokens))

    def to_list(self) -> list[int]:
        return list(self._tokens)


class _FakeBatch:
    def __init__(self, tokens: list[int]) -> None:
        self.input_ids = _FakeIds(tokens)


class _FakeTokenizer:
    pad_token_id = None
    eos_token_id = 2

    @classmethod
    def from_pretrained(cls, staged: str, **kwargs) -> "_FakeTokenizer":
        assert kwargs == {"trust_remote_code": False, "local_files_only": True}
        return cls()

    def __call__(self, prompt: str, return_tensors: str = "pt") -> _FakeBatch:
        return _FakeBatch([ord(c) for c in prompt])

    def decode(self, tokens: list[int], skip_special_tokens: bool = True) -> str:
        return "".join(chr(t) for t in tokens)


class _FakeModel:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    @classmethod
    def from_pretrained(cls, staged: str, **kwargs) -> "_FakeModel":
        assert kwargs == {"trust_remote_code": False, "use_safetensors": True, "local_files_only": True}
        return cls()

    def eval(self) -> None:
        return None

    def generate(self, ids: _FakeIds, **kwargs) -> list[list[int]]:
        kwargs["mutated"] = True
        self.calls.append(dict(kwargs))
        return [ids.to_list() + [ord("o"), ord("k")]]


class HfProbe760SafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.staged = str(Path(self.tmp.name) / "staged")
        os.makedirs(self.staged)
        self._env = dict(os.environ)

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        self.tmp.cleanup()

    def run_probe(self, argv: list[str], stdin_text: str) -> tuple[int, str, str, list[int]]:
        threads_seen: list[int] = []
        fake_torch = types.ModuleType("torch")
        fake_torch.set_num_threads = lambda n: threads_seen.append(n)
        fake_torch.manual_seed = lambda seed: None
        fake_torch.no_grad = contextlib.nullcontext

        fake_tf = types.ModuleType("transformers")
        fake_tf.AutoTokenizer = _FakeTokenizer
        fake_tf.AutoModelForCausalLM = _FakeModel

        out = io.StringIO()
        err = io.StringIO()
        with (
            mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}),
            mock.patch("sys.stdin", io.StringIO(stdin_text)),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = probe.main(argv)
        return code, out.getvalue(), err.getvalue(), threads_seen

    def test_valid_probe_clamps_bounds_and_handles_bad_probe_threads_env(self) -> None:
        for env_val, expected_threads in (("", 8), ("bad", 8), ("\u0668", 8), ("0", 1), ("99", 32), ("1" * 5000, 8)):
            os.environ["PROBE_THREADS"] = env_val
            payload = json.dumps({"prompts": ["hi", ""], "samples": None, "max_new_tokens": 500})
            code, stdout, stderr, threads_seen = self.run_probe(["probe.py", self.staged], payload)
            self.assertEqual(code, 0, stderr)
            self.assertEqual(threads_seen, [expected_threads])
            got = json.loads(stdout)
            self.assertEqual(len(got["outputs"]), 4)
            self.assertTrue(all(item == {"prompt": "hi", "text": "ok"} for item in got["outputs"]))

    def test_rejects_bad_argv_and_non_directory_staged_path(self) -> None:
        file_path = str(Path(self.tmp.name) / "file.txt")
        Path(file_path).write_text("x")
        for bad_argv in (
            ["probe.py"],
            ["probe.py", self.staged, "extra"],
            ["probe.py", ""],
            ["probe.py", self.staged + "\x00"],
            ["probe.py", self.staged + "\ud800"],
            ["probe.py", file_path],
            ["probe.py", str(Path(self.tmp.name) / "missing")],
        ):
            code, stdout, stderr, threads_seen = self.run_probe(bad_argv, '{"prompts": ["hi"]}')
            self.assertEqual(code, 2, bad_argv)
            self.assertEqual(stdout, "")
            self.assertIn("probe:", stderr)
            self.assertEqual(threads_seen, [])

    def test_rejects_malformed_json_prompts_and_numeric_params(self) -> None:
        bad_payloads = (
            "not-json",
            "[]",
            "{}",
            '{"prompts": "hello"}',
            '{"prompts": [123]}',
            '{"prompts": [null]}',
            '{"prompts": ["bad\\u0000prompt"]}',
            '{"prompts": ["bad\\ud800prompt"]}',
            '{"prompts": ["hi"], "samples": true}',
            '{"prompts": ["hi"], "samples": 1.5}',
            '{"prompts": ["hi"], "samples": "\\u0663"}',
            '{"prompts": ["hi"], "samples": "' + ("1" * 5000) + '"}',
            '{"prompts": ["hi"], "max_new_tokens": false}',
            '{"prompts": ["hi"], "max_new_tokens": "abc"}',
        )
        for raw in bad_payloads:
            code, stdout, stderr, threads_seen = self.run_probe(["probe.py", self.staged], raw)
            self.assertEqual(code, 2, raw[:60])
            self.assertEqual(stdout, "")
            self.assertIn("probe:", stderr)
            self.assertEqual(threads_seen, [])


if __name__ == "__main__":
    unittest.main()
