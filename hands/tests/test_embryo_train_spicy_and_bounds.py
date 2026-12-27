"""Regression tests for train.py numeric/invisible spicy strings, answer_ids sequences, and book_window_max_start bounds."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TRAIN_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "train.py"


def load_train():
    spec = importlib.util.spec_from_file_location("embryo_train_811", TRAIN_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoTrainSpicyAndBoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.train = load_train()

    def test_row_weight_parses_numeric_and_invisible_padded_spicy_strings_consistently(self) -> None:
        for falsey in ("0.00", "-0", "0e0", "-1", "-2.5", "nan", "inf", "-inf", "\ufefffalse", "\u200b0"):
            with self.subTest(spicy=falsey):
                self.assertAlmostEqual(self.train.row_weight({"likes": 0, "spicy": falsey}), 1.0)

        for truthy in ("1", "0.5", "2", "true", "yes", "on", "\ufefftrue"):
            with self.subTest(spicy=truthy):
                self.assertAlmostEqual(self.train.row_weight({"likes": 0, "spicy": truthy}), 2.0)

    def test_answer_ids_accepts_tuples_and_rejects_invalid_eos_or_token_ids(self) -> None:
        self.assertEqual(self.train.answer_ids((11, 22, 33), 2), [11, 22, 33, 2])
        long_tuple = tuple(range(self.train.ANSWER_TOKENS + 5))
        self.assertEqual(self.train.answer_ids(long_tuple, 2), list(range(self.train.ANSWER_TOKENS)))

        for bad_eos in (True, False, -1, "2", None):
            with self.subTest(eos=bad_eos):
                with self.assertRaises(ValueError):
                    self.train.answer_ids([10, 20], bad_eos)  # type: ignore[arg-type]

        for bad_ids in ("123", b"123"):
            with self.subTest(ids=bad_ids):
                with self.assertRaises(TypeError):
                    self.train.answer_ids(bad_ids, 2)  # type: ignore[arg-type]

        for bad_tokens in ([10, True], [10, -1], [10, "5"]):
            with self.subTest(tokens=bad_tokens):
                with self.assertRaises(ValueError):
                    self.train.answer_ids(bad_tokens, 2)  # type: ignore[arg-type]

    def test_book_window_max_start_rejects_boolean_float_and_negative_lengths(self) -> None:
        self.assertEqual(self.train.book_window_max_start(100, 16), 83)
        for bad_len in (True, False, -10, 20.5, "100", None):
            with self.subTest(length=bad_len):
                with self.assertRaises(ValueError):
                    self.train.book_window_max_start(bad_len, 4)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
