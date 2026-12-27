"""Regression tests for story.audit stats text coercion, .git/drive refs, and damaged story_beats rows."""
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


class StoryAuditCoercionAndBeatsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        (self.root / "ok.txt").write_text("ok", encoding="utf-8")
        (self.root / "sub").mkdir()
        (self.root / "sub" / "ok.txt").write_text("ok", encoding="utf-8")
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

    def test_stats_ref_rejects_numeric_coercion_in_damaged_numeric_columns(self) -> None:
        self.conn.executescript(
            "CREATE TABLE stats (date NUMERIC, source NUMERIC, metric NUMERIC, value REAL);"
            "INSERT INTO stats VALUES (2026, 1, 2, 9.0);"
        )
        self.conn.commit()
        self.assertIsNone(self.resolve("stats:2026:1:2"))
        for coerced in ("stats:2026.0:1:2", "stats: 2026:1:2", "stats:2026:1.0:2", "stats:2026:1:02"):
            with self.subTest(ref=coerced):
                self.assertEqual(self.resolve(coerced), "no such stats row")

    def test_gh_and_file_refs_reject_dot_git_repo_names_drive_prefixes_and_backslashes(self) -> None:
        self.assertEqual(self.resolve("gh:owner/repo.js#4"), "unchecked")
        for bad_gh in ("gh:owner/.git#1", "gh:owner/.GIT#1", "gh:owner/repo.git#1", "gh:owner/repo.GIT#1"):
            with self.subTest(bad_gh=bad_gh):
                self.assertEqual(self.resolve(bad_gh), "a gh ref is gh:<owner/repo>#<n>")

        self.assertIsNone(self.resolve("file:sub/ok.txt"))
        self.assertEqual(self.resolve("file:C:/ok.txt"), "outside the checkout")
        self.assertEqual(self.resolve("file:c:\\ok.txt"), "outside the checkout")
        self.assertEqual(self.resolve("file:sub\\ok.txt"), "no such file")

    def test_audit_survives_damaged_story_beats_refs_types_deep_json_and_bad_beat_ids(self) -> None:
        deep = "[" * 1500 + "]" * 1500
        self.conn.execute(
            "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
            " VALUES ('rent', 1, 'p1', 'web', 'words', 12345)"
        )
        self.conn.execute(
            "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
            " VALUES ('rent', 'not-a-timestamp', 'p2', 'web', 'words', ?)",
            (deep,),
        )
        self.conn.commit()

        report = audit.audit("rent")
        encoded = json.dumps(report, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.assertTrue(encoded)
        self.assertFalse(report["clean"])
        self.assertEqual(report["storylines"][0]["beats"], 2)
        self.assertEqual(report["unsourced"], 2)

        with mock.patch.object(
            store,
            "beats",
            return_value=[{"id": "\ud800", "surface": "web", "post_id": None, "refs": ["bounties:99"]}],
        ):
            surrogate_report = audit.audit("rent")
        json.dumps(surrogate_report, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.assertEqual(surrogate_report["storylines"][0]["unsourced"][0]["beat_id"], "\\ud800")


if __name__ == "__main__":
    unittest.main()
