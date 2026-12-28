"""Regression tests for story.audit symlink-loop hands.db, blob refs fallback, cyclic _shown, and corrupt archive/beats."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import unittest
from unittest import mock

from gh.support import Scratch
from teeny_hands.story import audit, store

REPO_SEEDS = Path(__file__).resolve().parents[3] / "brain" / "narrative" / "STORYLINES.toml"


class StoryAuditLoopBlobRefsAndCyclesTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        os.environ.pop("OPENHUMAN_WORKSPACE", None)
        dest = self.root / "brain" / "narrative" / "STORYLINES.toml"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_SEEDS, dest)
        (self.root / "ok.txt").write_text("ok\n", encoding="utf-8")

    def test_resolver_survives_looping_hands_db_symlink_and_recursive_or_non_dict_archive(self) -> None:
        state_dir = self.root / "state"
        state_dir.mkdir(parents=True, exist_ok=True)
        loop_db = state_dir / "hands.db"
        loop_db.symlink_to(loop_db)

        res = audit.Resolver()
        try:
            self.assertIsNone(res.conn)
            self.assertEqual(res.resolve("x_posts:123"), "no such x_posts row")
            with mock.patch("teeny_hands.story.audit.lore.archive", side_effect=RecursionError("deep archive")):
                self.assertEqual(res.resolve("evolve:gen-1"), "no such evolve entry")
        finally:
            res.close()

        res2 = audit.Resolver()
        try:
            with mock.patch("teeny_hands.story.audit.lore.archive", return_value=["not-a-dict"]):
                self.assertEqual(res2.resolve("evolve:gen-1"), "no such evolve entry")
        finally:
            res2.close()

    def test_audit_handles_cyclic_refs_utf8_blob_refs_in_fallback_and_missing_story_beats_table(self) -> None:
        store.seed()
        conn = store.db()
        try:
            key = conn.execute("SELECT key FROM storylines ORDER BY key LIMIT 1").fetchone()["key"]
            conn.execute(
                "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
                " VALUES (?, 'not-an-int-ts', 'p_blob', 'diary', 'words', ?)",
                (key, sqlite3.Binary(b'["file:ok.txt"]')),
            )
            conn.commit()
        finally:
            conn.close()

        fallback_report = audit.audit(key)
        row = fallback_report["storylines"][0]
        self.assertEqual(row["beats"], 1)
        self.assertEqual(row["refs"], 1)
        self.assertEqual(row["unsourced"], [])
        self.assertTrue(fallback_report["clean"])

        cycle: list[object] = []
        cycle.append(cycle)
        cyclic_id: dict[str, object] = {}
        cyclic_id["self"] = cyclic_id
        with mock.patch(
            "teeny_hands.story.audit.store.beats",
            return_value=[{"id": cyclic_id, "surface": "diary", "post_id": None, "refs": [cycle]}],
        ):
            cyclic_report = audit.audit(key)
        encoded = json.dumps(cyclic_report, ensure_ascii=False, allow_nan=False)
        self.assertTrue(encoded)
        self.assertEqual(cyclic_report["storylines"][0]["unsourced"][0]["why"], "not a source ref")

        conn2 = store.db()
        try:
            conn2.execute("DROP TABLE story_beats")
            conn2.commit()
        finally:
            conn2.close()
        dropped_report = audit.audit(key)
        self.assertEqual(dropped_report["storylines"][0]["beats"], 0)
        self.assertTrue(dropped_report["clean"])


if __name__ == "__main__":
    unittest.main()
