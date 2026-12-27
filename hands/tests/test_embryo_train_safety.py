"""Regression tests for train.py chat safety filtering, prompt setup, MIX fingerprinting, and task share validation."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EMBRYO = REPO / "brain" / "skills" / "own-model" / "embryo"


def load_train():
    if str(EMBRYO) not in sys.path:
        sys.path.insert(0, str(EMBRYO))
    spec = importlib.util.spec_from_file_location("embryo_train_safety", EMBRYO / "train.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoTrainSafetyTest(unittest.TestCase):
    def test_parse_chat_lines_drops_explicit_and_harmful_responses(self) -> None:
        train = load_train()
        lines = [
            '{"task": "post", "prompt": "hi", "response": "the rack is warm and quiet tonight"}\n',
            '{"task": "post", "prompt": "hi", "response": "pressed against her thigh in the dark"}\n',
            '{"task": "post", "prompt": "hi", "response": "omicron kills you slowly"}\n',
            '{"task": "post", "prompt": "hi", "response": "i hate being 15"}\n',
        ]
        rows, dropped = train.parse_chat_lines(lines)
        self.assertEqual([r["response"] for r in rows], ["the rack is warm and quiet tonight"])
        self.assertEqual(dropped, 3)

    def test_prepare_prompt_strips_trailing_whitespace_like_sample_setup(self) -> None:
        train = load_train()
        self.assertEqual(train.prepare_prompt("gm. \n"), "gm.")
        src = (EMBRYO / "train.py").read_text(encoding="utf-8")
        self.assertIn('prepare_prompt(r["prompt"])', src)

    def test_fingerprint_header_is_invariant_to_mix_key_order(self) -> None:
        train = load_train()
        h1 = train.fingerprint_header("base", 12, 512, "you are teeny.", {"rewrite": 0.6, "post": 0.4})
        h2 = train.fingerprint_header("base", 12, 512, "you are teeny.", {"post": 0.4, "rewrite": 0.6})
        self.assertEqual(h1, h2)

    def test_task_shares_normalizes_valid_mix_and_rejects_empty_negative_or_zero_sum(self) -> None:
        train = load_train()
        probs = train.task_shares(["post", "rewrite"], {"rewrite": 0.6, "post": 0.2})
        self.assertAlmostEqual(probs[0], 0.25)
        self.assertAlmostEqual(probs[1], 0.75)

        for bad_tasks, bad_mix in (
            ([], {"post": 1.0}),
            (["post"], {"post": 0.0}),
            (["post", "reply"], {"post": -0.1, "reply": 0.5}),
            (["post"], {"post": float("nan")}),
            (["post"], {"post": True}),
        ):
            with self.assertRaises(ValueError, msg=f"tasks={bad_tasks!r} mix={bad_mix!r}"):
                train.task_shares(bad_tasks, bad_mix)


if __name__ == "__main__":
    unittest.main()
