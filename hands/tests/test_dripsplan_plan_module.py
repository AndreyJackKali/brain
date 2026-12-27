"""Regression tests for teeny_hands.dripsplan.plan submodule, PathLike sources, validated emit, and strict JSON."""
from __future__ import annotations

import importlib
import json
import tempfile
import unittest
from pathlib import Path

import teeny_hands.dripsplan as dripsplan
from teeny_hands.dripsplan import config

GOOD_YAML = (
    "recipient: teeny\n"
    "note: monthly split\n"
    "entries:\n"
    "  - tiny-terminal/refusal-ledger\n"
    "  - tiny-terminal/csvstat\n"
    "weights: [70, 30]\n"
)


class DripsplanPlanModuleTest(unittest.TestCase):
    def test_package_exposes_documented_plan_submodule(self) -> None:
        plan_mod = importlib.import_module("teeny_hands.dripsplan.plan")
        self.assertIs(dripsplan.plan, plan_mod)
        for attr in ("plan", "emit", "write_json"):
            self.assertTrue(callable(getattr(plan_mod, attr)))

    def test_plan_and_write_json_accept_pathlike_and_reject_invalid_explicit_source(self) -> None:
        plan_mod = importlib.import_module("teeny_hands.dripsplan.plan")
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "drips.yaml"
            cfg_path.write_text(GOOD_YAML, encoding="utf-8")

            built = plan_mod.plan(cfg_path)
            self.assertEqual(built["config"], str(cfg_path))
            rendered = plan_mod.write_json(built)
            parsed = json.loads(rendered)
            self.assertEqual(parsed["config"], str(cfg_path))
            self.assertEqual(parsed["steps"][1]["total_weight_points"], 100)

            rel_source = Path("configs/drips.yaml")
            built_rel = plan_mod.plan(cfg_path, source=rel_source)
            self.assertEqual(built_rel["config"], "configs/drips.yaml")

            for bad_source in ("", "   ", "bad\nsource", "bad\u2028source", "bad\udcff", 123):
                with self.subTest(source=repr(bad_source)):
                    with self.assertRaises(config.ConfigError):
                        plan_mod.plan(cfg_path, source=bad_source)

    def test_emit_validates_raw_dicts_against_zip_truncation_and_bad_weight_sums(self) -> None:
        plan_mod = importlib.import_module("teeny_hands.dripsplan.plan")
        bad_docs = (
            {
                "recipient": "teeny",
                "note": "",
                "entries": ["tiny-terminal/refusal-ledger", "tiny-terminal/csvstat"],
                "weights": [100],
            },
            {
                "recipient": "teeny",
                "note": "",
                "entries": ["tiny-terminal/refusal-ledger"],
                "weights": [50],
            },
            {
                "recipient": "teeny",
                "note": "",
                "entries": ["not a slug"],
                "weights": [100],
            },
        )
        for bad_doc in bad_docs:
            with self.subTest(doc=bad_doc):
                with self.assertRaises(config.ConfigError):
                    plan_mod.emit(bad_doc)

    def test_write_json_rejects_nan_and_infinity(self) -> None:
        plan_mod = importlib.import_module("teeny_hands.dripsplan.plan")
        for bad_num in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=bad_num):
                with self.assertRaises(ValueError):
                    plan_mod.write_json({"bad": bad_num})


if __name__ == "__main__":
    unittest.main()
