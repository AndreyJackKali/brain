"""Edge-case tests for guard/calibrate_reader.py verdict facts and score input handling."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from guard import calibrate_reader


class CalibrateReaderEdgeTest(unittest.TestCase):
    def test_verdict_preserves_explicit_empty_facts_list(self) -> None:
        seen_facts: list[object] = []

        def fake_truth(text: str, facts: object) -> dict[str, object]:
            seen_facts.append(facts)
            return {"truthful": True, "reason": "ok"}

        with mock.patch.object(calibrate_reader.anchor, "truth", side_effect=fake_truth):
            out = calibrate_reader.verdict({"text": "hello", "facts": []}, '{"truthful": true}')
        self.assertEqual(out["got"], "pass")
        self.assertEqual(seen_facts, [[]])

    def test_score_accepts_utf8_bom_and_rejects_malformed_rows_cleanly(self) -> None:
        case = calibrate_reader.cases()[0]
        bom_line = "\ufeff" + json.dumps({"id": case["id"], "answer": '{"truthful": true, "reason": "ok"}'})
        rows, _ = calibrate_reader.score([bom_line])
        by_id = {r["id"]: r for r in rows}
        self.assertIn(by_id[case["id"]]["got"], ("pass", "fail"))

        for bad in ("not json", "[]", '{"answer": "x"}', '{"id": 123, "answer": "x"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    calibrate_reader.score([bad])

    def test_main_score_handles_bom_file_and_none_detail(self) -> None:
        case = calibrate_reader.cases()[0]
        with tempfile.TemporaryDirectory() as tmp:
            ans = Path(tmp) / "answers.jsonl"
            ans.write_bytes(b"\xef\xbb\xbf" + json.dumps({"id": case["id"], "answer": None}).encode("utf-8") + b"\n")
            with mock.patch.object(calibrate_reader, "verdict", return_value={"got": case["expect"], "detail": None}):
                rc = calibrate_reader.main(["--score", str(ans)])
        self.assertIn(rc, (0, 1))


if __name__ == "__main__":
    unittest.main()
