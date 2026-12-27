"""Regression tests for story.audit SQLite blob resilience, empty dict refs, unreadable evolve archive, and gh ref bounds."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sqlite3
import unittest
from unittest import mock

from gh.support import Scratch
from teeny_hands.story import audit, store

REPO_SEEDS = Path(__file__).resolve().parents[3] / "brain" / "narrative" / "STORYLINES.toml"


class StoryAuditBlobsMappingsAndArchiveTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        os.environ.pop("OPENHUMAN_WORKSPACE", None)
        dest = self.root / "brain" / "narrative" / "STORYLINES.toml"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_SEEDS, dest)

    def test_audit_survives_sqlite_blob_columns_and_flags_empty_mapping_refs_as_non_list(self) -> None:
        store.seed()
        conn = store.db()
        try:
            key = conn.execute("SELECT key FROM storylines ORDER BY key LIMIT 1").fetchone()["key"]
            conn.execute("PRAGMA ignore_check_constraints = ON")
            conn.execute("UPDATE storylines SET status = ? WHERE key = ?", (sqlite3.Binary(b"damaged\xff"), key))
            conn.commit()
        finally:
            conn.close()

        fake_beats = [
            {"id": b"blob-id", "surface": "diary", "post_id": None, "refs": {"bounties:1": 0}},
            {"id": 2, "surface": "diary", "post_id": None, "refs": [b"blob:ref"]},
        ]
        with mock.patch("teeny_hands.story.audit.store.beats", return_value=fake_beats):
            report = audit.audit(key)

        row = report["storylines"][0]
        self.assertIn("damaged", row["status"])
        whys = [(u["beat_id"], u["why"]) for u in row["unsourced"]]
        self.assertIn(("blob-id", "the beat's refs are not a list"), whys)
        self.assertIn((2, "not a source ref"), whys)

    def test_resolver_handles_unreadable_evolve_archive_control_keys_and_oversized_gh_numbers(self) -> None:
        res = audit.Resolver()
        try:
            with mock.patch("teeny_hands.story.audit.lore.archive", side_effect=PermissionError("archive locked")):
                self.assertEqual(res.resolve("evolve:gen-1"), "no such evolve entry")
            self.assertEqual(res.resolve("gh:tiny-terminal/brain#" + "9" * 30), "a gh ref is gh:<owner/repo>#<n>")
            self.assertEqual(res.resolve("gh:tiny-terminal/brain#42"), "unchecked")
            self.assertEqual(res.resolve("stats:2026-12-27\x00:x:followers"), "no such stats row")
            self.assertEqual(res.resolve("x_posts:123\n"), "no such x_posts row")
        finally:
            res.close()


if __name__ == "__main__":
    unittest.main()
