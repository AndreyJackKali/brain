"""Contract tests for scripts/langfuse/lf.py query builders and CLI flags."""
from __future__ import annotations

import importlib.util
import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "scripts" / "langfuse" / "lf.py"
SPEC = importlib.util.spec_from_file_location("langfuse_lf", TOOL)
lf = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lf)


class LangfuseLfTest(unittest.TestCase):
    def test_agent_names_with_braces_do_not_crash_sql_formatting(self):
        # runs_cte(args.agent).format(w=...) used to raise KeyError / ValueError
        # when --agent contained '{' or '}'.
        captured = []
        with mock.patch.object(lf, "run_sql", side_effect=lambda sql, fmt: captured.append((sql, fmt)) or ""):
            for cmd in (["prompts", "--agent", "{mind}", "--width", "40"],
                        ["runs", "--agent", "a{b}c", "--width", "30"],
                        ["tools", "--agent", "odd{brace"]):
                lf.main(cmd)
        self.assertEqual(len(captured), 3)
        self.assertIn("'{mind}'", captured[0][0])
        self.assertIn(", 1, 40)", captured[0][0])
        self.assertIn("'a{b}c'", captured[1][0])
        self.assertIn(", 1, 30)", captured[1][0])
        self.assertIn("'odd{brace'", captured[2][0])

    def test_non_finite_or_non_positive_hours_and_bounds_are_rejected_at_parse_time(self):
        for bad in (["cost", "--hours", "nan"],
                    ["cost", "--hours", "inf"],
                    ["cost", "--hours", "-5"],
                    ["cost", "--hours", "0"],
                    ["runs", "--limit", "0"],
                    ["runs", "--limit", "-1"],
                    ["prompts", "--width", "0"]):
            err = io.StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                lf.main(bad)
            self.assertEqual(ctx.exception.code, 2, bad)
            self.assertNotIn("Traceback", err.getvalue(), bad)
        captured = []
        with mock.patch.object(lf, "run_sql", side_effect=lambda sql, fmt: captured.append(sql) or ""):
            lf.main(["cost", "--hours", "1.5"])
        self.assertIn("INTERVAL 5400 SECOND", captured[0])


if __name__ == "__main__":
    unittest.main()
