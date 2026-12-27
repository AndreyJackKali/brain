"""Regression tests for brain/skills/x-post/__init__.py takedown, cadence, and draft validator."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "x-post" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("x_post_skill_validator_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class XPostSkillValidatorTest(unittest.TestCase):
    def test_detects_7_day_takedowns_while_ignoring_older_search_dropoff(self) -> None:
        mod = _load_mod()
        sent = [
            {"id": "101", "at": "2026-12-15T10:00:00Z"},  # 12 days old (>7d search horizon)
            {"id": "102", "at": "2026-12-24T12:00:00Z"},  # 3 days old, missing -> taken down
            {"id": "103", "at": "2026-12-26T09:00:00Z"},  # 1 day old, still live
        ]
        live = [{"id": "103"}]
        gone = mod.detect_takedown_candidates(sent, live, now="2026-12-27T12:00:00Z")
        self.assertEqual(gone, ("102",))

    def test_enforces_max_three_posts_per_project_in_48_hours(self) -> None:
        mod = _load_mod()
        history = [
            {"project": "embryo", "at": "2026-12-26T01:00:00Z"},
            {"project": "embryo", "at": "2026-12-26T14:00:00Z"},
            {"project": "glasgow", "at": "2026-12-26T18:00:00Z"},
        ]
        third = mod.check_project_cadence(history, "embryo", candidate_at="2026-12-27T12:00:00Z")
        self.assertTrue(third["ok"])
        self.assertEqual(third["projected_in_48h"], 3)

        history.append({"project": "embryo", "at": "2026-12-27T06:00:00Z"})
        fourth = mod.check_project_cadence(history, "EMBRYO", candidate_at="2026-12-27T12:00:00Z")
        self.assertFalse(fourth["ok"])
        self.assertEqual(fourth["projected_in_48h"], 4)

        with self.assertRaises(ValueError):
            mod.check_project_cadence(history, "../bad", candidate_at="2026-12-27T12:00:00Z")

    def test_screens_lab_jargon_length_and_detached_stdout(self) -> None:
        mod = _load_mod()
        good = mod.validate_post_draft("i put a traffic cone on my head and asked glasgow if a robot can run for rector.")
        self.assertTrue(good["ok"], good)

        for bad in (
            "new checkpoint hit AUC: 0.941 on held-out pairs",
            "epoch 4 validation loss dropped to 1.42",
            "shipped the patch, 312/312 tests passed",
            "i split my last 25 posts by engagement",
            "x" * 281,
            "bad\u202etext",
        ):
            res = mod.validate_post_draft(bad)
            self.assertFalse(res["ok"], bad)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(mod.main(["--check-draft", "a strange small story"]), 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])

        detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached.detach()
        with contextlib.redirect_stdout(detached):
            self.assertEqual(mod.main(["--check-draft", "a strange small story"]), 1)


if __name__ == "__main__":
    unittest.main()
