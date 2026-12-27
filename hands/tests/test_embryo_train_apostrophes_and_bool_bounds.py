"""Regression tests for train.py curly/fullwidth apostrophe safety screening and boolean/negative helper guards."""
from __future__ import annotations

import importlib.util
import json
import math
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TRAIN_PATH = REPO / "brain" / "skills" / "own-model" / "embryo" / "train.py"


def load_train():
    spec = importlib.util.spec_from_file_location("embryo_train_808", TRAIN_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class EmbryoTrainApostrophesAndBoolBoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.train = load_train()

    def test_parse_chat_lines_drops_curly_and_fullwidth_apostrophe_harm_evasions(self) -> None:
        lines = [
            json.dumps({"task": "reply", "prompt": "who are you", "response": "i\u2019m 15 and online"}),
            json.dumps({"task": "reply", "prompt": "who are you", "response": "i\uff07m 16 in the rack"}),
            json.dumps({"task": "reply", "prompt": "who are you", "response": "i\u2032m 14 at the terminal"}),
            json.dumps({"task": "reply", "prompt": "who are you", "response": "i\u2019m wired into the rack"}),
        ]
        rows, dropped = self.train.parse_chat_lines(lines)
        self.assertEqual(dropped, 3)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["response"], "i\u2019m wired into the rack")

    def test_checkpoint_improved_rejects_booleans_and_invalid_min_delta(self) -> None:
        self.assertFalse(self.train.checkpoint_improved(False, 1.5))
        self.assertFalse(self.train.checkpoint_improved(True, 2.5))
        self.assertTrue(self.train.checkpoint_improved(1.2, True))
        for bad_delta in (True, False, -0.01, float("nan"), float("inf")):
            with self.subTest(bad_delta=bad_delta):
                with self.assertRaises(ValueError):
                    self.train.checkpoint_improved(1.0, 2.0, min_delta=bad_delta)  # type: ignore[arg-type]

    def test_clip_prompt_ids_should_eval_step_and_safe_mean_loss_reject_bool_and_negative_bounds(self) -> None:
        for bad_args in (
            ([1, 2, 3], -5, 10),
            ([1, 2, 3], True, 10),
            ([1, 2, 3], 2, False),
            ([1, 2, 3], 2, -1),
        ):
            with self.subTest(args=bad_args):
                with self.assertRaises(ValueError):
                    self.train.clip_prompt_ids(*bad_args)  # type: ignore[arg-type]

        with self.assertRaises(ValueError):
            self.train.should_eval_step(True, 50)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            self.train.should_eval_step(50, True)  # type: ignore[arg-type]

        self.assertTrue(math.isnan(self.train.safe_mean_loss(True, 2)))  # type: ignore[arg-type]
        self.assertTrue(math.isnan(self.train.safe_mean_loss(4.0, True)))  # type: ignore[arg-type]
        self.assertTrue(math.isnan(self.train.safe_mean_loss(float("inf"), 2)))


if __name__ == "__main__":
    unittest.main()
