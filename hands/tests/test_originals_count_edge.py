"""Edge-case regression tests for home/tools/originals-count/run.py."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "home" / "tools" / "originals-count" / "run.py"
SPEC = importlib.util.spec_from_file_location("originals_count_edge", TOOL)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


class OriginalsCountEdgeTest(unittest.TestCase):
    def test_parse_args_rejects_empty_source_extra_dashes_swallowed_flags_and_non_ascii_days(self):
        today = dt.date(2026, 12, 23)
        for bad in (
            ["--source", ""],
            ["source="],
            ["---log"],
            ["----days=7"],
            ["-log"],
            ["--days", "--log"],
            ["--source", "--json"],
            ["--days", "\u0667"],
            ["days=1_0"],
            ["--days", "+7"],
            ["--source", "bad\x00path"],
        ):
            with self.assertRaises(mod.Usage, msg=repr(bad)):
                mod.parse_args(bad, today)

    def test_read_head_and_load_strip_leading_utf8_bom(self):
        files = {
            "head.json": "\ufeff" + json.dumps({"seq": 5}),
            "receipts/2026/12/2026-12-23.jsonl": "\ufeff" + json.dumps({
                "seq": 1, "at": "2026-12-23T12:00:00Z", "kind": "x.post", "ref": {"id": "100"}
            }) + "\n",
        }
        read = lambda rel: files.get(rel)
        self.assertEqual(mod.read_head(read), 5)
        rows = mod.load(read, dt.date(2026, 12, 23), dt.date(2026, 12, 23))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ref"]["id"], "100")

    def test_x_id_date_rejects_non_positive_and_non_ascii_ids_and_count_guards_quote_of(self):
        for bad in (0, -1, -10**18, "0", "-5", "\u0661\u0662\u0663", True, False):
            self.assertIsNone(mod.x_id_date(bad), repr(bad))
        # Valid positive snowflake still resolves to a date
        self.assertIsNotNone(mod.x_id_date("1860000000000000000"))

        lines = [
            {"seq": 1, "at": "2026-12-22T12:00:00Z", "kind": "x.post", "ref": {"id": "True"}},
            {"seq": 2, "at": "2026-12-22T13:00:00Z", "kind": "x.quote", "ref": {"id": "200", "quote_of": True}},
            {"seq": 3, "at": "2026-12-23T01:00:00Z", "kind": "x.post", "ref": {"id": "300"}},
        ]
        res = mod.count(10, lines, dt.date(2026, 12, 22), dt.date(2026, 12, 22))
        # Boolean quote_of must not match a post with id "True" as a self-quote
        self.assertEqual(res["days"][0]["originals"], 2)
        self.assertEqual(res["days"][0]["quotes"], 1)

    def test_append_log_separates_unterminated_existing_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_cli = Path(tmp) / "bin" / "teeny"
            fake_cli.parent.mkdir()
            old = os.environ.get("TEENY_CLI")
            os.environ["TEENY_CLI"] = str(fake_cli)
            try:
                log_file = Path(mod.log_path())
                log_file.parent.mkdir(parents=True, exist_ok=True)
                log_file.write_text('{"first": 1}', encoding="utf-8")
                mod.append_log({"second": 2})
                lines = log_file.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(lines), 2)
                self.assertEqual(json.loads(lines[0])["first"], 1)
                self.assertEqual(json.loads(lines[1])["second"], 2)
            finally:
                if old is None:
                    os.environ.pop("TEENY_CLI", None)
                else:
                    os.environ["TEENY_CLI"] = old



    def test_huge_ascii_digit_strings_do_not_crash_int_limit(self):
        huge = "9" * 5000
        with self.assertRaises(mod.Usage):
            mod.parse_args(["--days", huge], dt.date(2026, 12, 23))
        self.assertIsNone(mod.x_id_date(huge))
        day = dt.date(2026, 12, 23)
        line = {
            "seq": 1,
            "at": "2026-12-23T01:00:00Z",
            "kind": "x.quote",
            "ref": {"id": "2000000000000000000", "quote_of": huge},
        }
        self.assertEqual(mod.quoted_days([line], day, day, day), set())
        out = mod.count(1, [line], day, day)
        self.assertEqual(out["days"][0]["quotes"], 1)


if __name__ == "__main__":
    unittest.main()
