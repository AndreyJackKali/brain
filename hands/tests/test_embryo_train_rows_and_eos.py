"""Regression tests for embryo train.py row parsing, row_weight, EOS normalization, MIX validation, and checkpoint guards."""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EMBRYO = REPO / "brain" / "skills" / "own-model" / "embryo"


def load_train():
    if str(EMBRYO) not in sys.path:
        sys.path.insert(0, str(EMBRYO))
    spec = importlib.util.spec_from_file_location("embryo_train_rows_and_eos", EMBRYO / "train.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoTrainRowsAndEosTest(unittest.TestCase):
    def setUp(self) -> None:
        self.train = load_train()

    def test_parse_chat_lines_drops_non_dict_or_blank_task_prompt_response_rows(self) -> None:
        lines = [
            "[1, 2, 3]\n",
            '{"task": "post", "prompt": "hi", "response": null}\n',
            '{"task": "post", "prompt": "hi", "response": "   "}\n',
            '{"task": "post", "prompt": "   ", "response": "the rack is warm"}\n',
            '{"task": "", "prompt": "hi", "response": "the rack is warm"}\n',
            '{"task": "post", "prompt": "hi", "response": "the rack is warm tonight"}\n',
        ]
        rows, dropped = self.train.parse_chat_lines(lines)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["response"], "the rack is warm tonight")
        self.assertEqual(dropped, 5)

    def test_row_weight_handles_non_finite_float_strings_and_false_spicy_strings(self) -> None:
        self.assertEqual(self.train.row_weight({"likes": float("nan")}), 1.0)
        self.assertEqual(self.train.row_weight({"likes": float("inf")}), 1.0)
        self.assertEqual(self.train.row_weight({"likes": "bad"}), 1.0)
        self.assertAlmostEqual(self.train.row_weight({"likes": "3.9"}), 2.0)
        self.assertEqual(self.train.row_weight({"likes": 0, "spicy": "false"}), 1.0)
        self.assertEqual(self.train.row_weight({"likes": 0, "spicy": "0"}), 1.0)
        self.assertEqual(self.train.row_weight({"likes": 0, "spicy": True}), 2.0)

    def test_resolve_eos_id_normalizes_sequences_and_falls_back_to_pad_token_id(self) -> None:
        self.assertEqual(self.train.resolve_eos_id(types.SimpleNamespace(eos_token_id=2, pad_token_id=None)), 2)
        self.assertEqual(self.train.resolve_eos_id(types.SimpleNamespace(eos_token_id=[2, 32000], pad_token_id=None)), 2)
        self.assertEqual(self.train.resolve_eos_id(types.SimpleNamespace(eos_token_id=None, pad_token_id=0)), 0)
        for bad in (
            types.SimpleNamespace(eos_token_id=None, pad_token_id=None),
            types.SimpleNamespace(eos_token_id=[], pad_token_id=None),
            types.SimpleNamespace(eos_token_id=True, pad_token_id=None),
            types.SimpleNamespace(eos_token_id=-1, pad_token_id=None),
        ):
            with self.assertRaises(ValueError):
                self.train.resolve_eos_id(bad)

    def test_validate_mix_and_checkpoint_improved_and_format_sample_output(self) -> None:
        default_mix = self.train.validate_mix("{}")
        self.assertIsInstance(default_mix, dict)
        self.assertIn("rewrite", default_mix)
        self.assertEqual(self.train.validate_mix('{"post": 1.0}'), {"post": 1.0})
        for bad_raw in ('["rewrite"]', "123", '"post"', "true"):
            with self.assertRaises(ValueError):
                self.train.validate_mix(bad_raw)

        self.assertTrue(self.train.checkpoint_improved(3.1, 3.2))
        self.assertTrue(self.train.checkpoint_improved(3.1, float("nan")))
        self.assertFalse(self.train.checkpoint_improved(float("nan"), 3.2))
        self.assertFalse(self.train.checkpoint_improved(3.2, 3.2))

        self.assertEqual(self.train.format_sample_output("hello\r\n\r\nworld\rline\n"), "hello / world / line")
        src = (EMBRYO / "train.py").read_text(encoding="utf-8")
        self.assertIn('{"role": "user", "content": prepare_prompt(prompt)}', src)


if __name__ == "__main__":
    unittest.main()
