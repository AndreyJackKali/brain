"""Edge-case tests for teeny_hands.story.audit."""
from __future__ import annotations

import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

from gh.support import Scratch
from teeny_hands import hand
from teeny_hands.story import audit, store

REPO_SEEDS = Path(__file__).resolve().parents[3] / "brain" / "narrative" / "STORYLINES.toml"


class StoryAuditEdgeTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        os.environ.pop("OPENHUMAN_WORKSPACE", None)
        dest = self.root / "brain" / "narrative" / "STORYLINES.toml"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_SEEDS, dest)

    def test_empty_storyline_key_is_refused_not_treated_as_all(self) -> None:
        store.seed()
        with self.assertRaises(hand.Refused) as ctx:
            audit.audit("")
        self.assertIn("unknown storyline", str(ctx.exception))

    def test_resolver_handles_non_string_ref_and_empty_stats_parts(self) -> None:
        res = audit.Resolver()
        try:
            self.assertEqual(res.resolve(None), "not a source ref")  # type: ignore[arg-type]
            self.assertEqual(res.resolve(123), "not a source ref")  # type: ignore[arg-type]
            self.assertEqual(res.resolve("stats:::"), "a stats ref is stats:<date>:<source>:<metric>")
            self.assertEqual(res.resolve("stats:2026-12-23::metric"), "a stats ref is stats:<date>:<source>:<metric>")
        finally:
            res.close()

    def test_x_beat_with_missing_post_id_is_flagged_without_querying_none(self) -> None:
        store.seed()
        conn = store.db()
        try:
            key = conn.execute("SELECT key FROM storylines ORDER BY key LIMIT 1").fetchone()["key"]
        finally:
            conn.close()
        fake_beat = {"id": 99, "surface": "x", "post_id": None, "refs": ["gh:tiny-terminal/brain#1"]}
        with mock.patch("teeny_hands.story.audit.store.beats", return_value=[fake_beat]):
            report = audit.audit(key)
        unsourced = report["storylines"][0]["unsourced"]
        self.assertEqual(len(unsourced), 1)
        self.assertIsNone(unsourced[0]["ref"])
        self.assertEqual(unsourced[0]["why"], "the post is not in the X ledger")


if __name__ == "__main__":
    unittest.main()
