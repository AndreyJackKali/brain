"""Regression tests for story audit file/gh ref validation, damaged table schemas, blank X post_ids, and model_checked."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands.story import audit, store  # noqa: E402


class StoryAuditRefsAndRowsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        (self.root / "ok.txt").write_text("ok", encoding="utf-8")
        self.conn = store.db()
        self.addCleanup(self.conn.close)
        self.conn.execute(
            "INSERT INTO storylines (key, title, premise, question_at, created_at, updated_at)"
            " VALUES ('rent', 't', 'p', 1, 1, 1)"
        )
        self.conn.commit()

    def resolve(self, ref: str) -> str | None:
        res = audit.Resolver()
        try:
            return res.resolve(ref)
        finally:
            res.close()

    def test_file_ref_rejects_absolute_paths_and_trailing_slashes(self) -> None:
        self.assertIsNone(self.resolve("file:ok.txt"))
        self.assertEqual(self.resolve(f"file:{self.root / 'ok.txt'}"), "outside the checkout")
        self.assertEqual(self.resolve("file:/ok.txt"), "outside the checkout")
        self.assertEqual(self.resolve("file:ok.txt/"), "no such file")
        self.assertEqual(self.resolve("file:ok.txt\\"), "no such file")

    def test_gh_ref_rejects_leading_zero_numbers_and_invalid_owner_hyphens(self) -> None:
        self.assertEqual(self.resolve("gh:someone-1/tool.py#42"), "unchecked")
        for bad in (
            "gh:someone/tool#04",
            "gh:someone/tool#001",
            "gh:bad-/tool#4",
            "gh:-bad/tool#4",
            "gh:bad--owner/tool#4",
        ):
            with self.subTest(bad=bad):
                self.assertEqual(self.resolve(bad), "a gh ref is gh:<owner/repo>#<n>")

    def test_damaged_ledger_table_schema_does_not_crash_resolver(self) -> None:
        self.conn.executescript(
            "CREATE TABLE x_posts (wrong_col TEXT);"
            "CREATE TABLE stats (wrong_col TEXT);"
            "CREATE TABLE bounties (wrong_col INTEGER);"
        )
        self.conn.commit()
        self.assertEqual(self.resolve("x_posts:900"), "no such x_posts row")
        self.assertEqual(self.resolve("stats:2026-12-23:x:followers"), "no such stats row")
        self.assertEqual(self.resolve("bounties:1"), "no such bounties row")

    def test_whitespace_x_post_id_and_model_checked_seam(self) -> None:
        self.conn.execute(
            "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
            " VALUES ('rent', 1, '   ', 'x', 'words', '[\"file:ok.txt\"]')"
        )
        self.conn.commit()
        report = audit.audit("rent")
        json.dumps(report, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.assertFalse(report["model_checked"])
        self.assertEqual(
            report["storylines"][0]["unsourced"],
            [{"beat_id": 1, "ref": None, "why": "the post is not in the X ledger"}],
        )

        with mock.patch.object(audit, "model_check", return_value={"verdict": "ok"}):
            checked_report = audit.audit("rent")
        self.assertTrue(checked_report["model_checked"])
        self.assertEqual(checked_report["storylines"][0]["model"], {"verdict": "ok"})


if __name__ == "__main__":
    unittest.main()
