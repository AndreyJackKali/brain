"""make_release.py's loss chart for a run that was killed and resumed."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "brain" / "skills" / "own-model" / "embryo" / "make_release.py"


def load_release():
    spec = importlib.util.spec_from_file_location("embryo_make_release_resume", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows(*items):
    return [{"stage": stage, "step": str(step), "train_loss": "", "eval_loss": str(held)} for stage, step, held in items]


class ResumedRunTest(unittest.TestCase):
    def test_steps_done_again_replace_the_lost_ones_in_both_stages(self) -> None:
        # Paused at 60, killed after 150, resumed from 60, stopped at 100.
        got = load_release().held_out_series(rows(
            ("base", 0, 3.0), ("books", 50, 2.9), ("books", 100, 2.8), ("books", 150, 2.7), ("books", 100, 2.85),
            ("chat", 50, 5.0), ("chat", 100, 4.5), ("chat", 50, 4.9), ("chat", 100, 4.4)))
        self.assertEqual(got["books"], [(0.0, 3.0), (50.0, 2.9), (100.0, 2.85)])
        self.assertEqual(got["voice"], [(150.0, 4.9), (200.0, 4.4)])

    def test_a_run_that_was_never_killed_keeps_every_row(self) -> None:
        got = load_release().held_out_series(rows(("base", 0, 3.0), ("books", 50, 2.9), ("chat", 50, 5.0), ("chat", 100, 4.5)))
        self.assertEqual(got, {"books": [(0.0, 3.0), (50.0, 2.9)], "voice": [(100.0, 5.0), (150.0, 4.5)]})


if __name__ == "__main__":
    unittest.main()
