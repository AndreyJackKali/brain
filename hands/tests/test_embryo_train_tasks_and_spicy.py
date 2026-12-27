"""Regression tests for embryo train.py task normalization, spicy parsing, MIX validation, eval step bounds, and prompt clipping."""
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
    spec = importlib.util.spec_from_file_location("embryo_train_tasks_and_spicy", EMBRYO / "train.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoTrainTasksAndSpicyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.train = load_train()

    def test_parse_chat_lines_strips_interior_boms_zwsp_only_fields_malformed_json_and_trims_tasks(self) -> None:
        deep = "[" * 1500 + "]" * 1500 + "\n"
        lines = [
            '{"task": " post ", "prompt": "hi", "response": "the rack is warm"}\n',
            "\ufeff" + '{"task": "reply", "prompt": "yo", "response": "cables hum all night"}\n',
            '{"task": "post", "prompt": "\\ufeff\\u200b", "response": "the rack is warm"}\n',
            '{"task": "post", "prompt": "hi", "response": "\\ufeff\\u200c"}\n',
            "{truncated json\n",
            deep,
        ]
        rows, dropped = self.train.parse_chat_lines(lines)
        self.assertEqual([r["task"] for r in rows], ["post", "reply"])
        self.assertEqual(dropped, 4)
        self.assertEqual(self.train.prepare_prompt("\ufeffgm. \u200b"), "gm.")

    def test_row_weight_treats_falsey_strings_nan_and_negative_spicy_as_unweighted(self) -> None:
        for falsey in ("FALSE", " false ", "0.0", "no", "off", "none", "null", float("nan"), -1, []):
            with self.subTest(spicy=falsey):
                self.assertEqual(self.train.row_weight({"likes": 0, "spicy": falsey}), 1.0)
        for truthy in (True, 1, 2.5, "1", "true", "yes"):
            with self.subTest(spicy=truthy):
                self.assertEqual(self.train.row_weight({"likes": 0, "spicy": truthy}), 2.0)

    def test_validate_mix_rejects_blank_keys_duplicate_trimmed_keys_and_invalid_shares(self) -> None:
        self.assertEqual(self.train.validate_mix('{" post ": 0.5, "reply": 0.5}'), {"post": 0.5, "reply": 0.5})
        for bad in (
            '{"": 1.0}',
            '{"   ": 1.0}',
            '{"post": 0.5, " post ": 0.5}',
            '{"post": -0.1}',
            '{"post": true}',
            '{"post": NaN}',
            '{"post": Infinity}',
            '{"post": "0.5"}',
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.train.validate_mix(bad)

    def test_should_eval_step_and_clip_prompt_ids_guard_zero_and_budget_exhaustion(self) -> None:
        self.assertFalse(self.train.should_eval_step(0, 300))
        self.assertFalse(self.train.should_eval_step(-5, 300))
        self.assertFalse(self.train.should_eval_step(10, 0))
        with self.assertRaises(ValueError):
            self.train.should_eval_step(10, 100, every=0)
        with self.assertRaises(ValueError):
            self.train.should_eval_step(10, 100, every=True)  # type: ignore[arg-type]

        self.assertEqual(self.train.clip_prompt_ids([1, 2, 3, 4], answer_len=384, max_total=384), [])
        self.assertEqual(self.train.clip_prompt_ids([1, 2, 3, 4], answer_len=400, max_total=384), [])
        self.assertEqual(self.train.clip_prompt_ids([1, 2, 3, 4], answer_len=382, max_total=384), [3, 4])


if __name__ == "__main__":
    unittest.main()
