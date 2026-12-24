"""Safety and resilience tests for teeny_hands.x.mentions."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "hands" / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.x import mentions  # noqa: E402

T0 = 1_789_369_200.0


class _FakeX:
    def __init__(self, page: dict):
        self.page = page

    def identity(self):
        return {"id": "999", "username": "teenydroid"}

    def mentions_page(self, user_id, since_id=None, max_results=20):
        return self.page


class MentionsSafetyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text(
            "X_BOT_USERNAME=teenydroid\nX_ACCESS_TOKEN=fake-token\n", encoding="utf-8"
        )
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None

    def test_replyable_handles_non_dict_json_post(self):
        conn = mentions._db()
        try:
            self.assertFalse(mentions.replyable(conn, "no tag here", post="[1, 2, 3]"))
            self.assertFalse(mentions.replyable(conn, "no tag here", post="42"))
            self.assertFalse(mentions.replyable(conn, "no tag here", post="{bad"))
        finally:
            conn.close()

    def test_corrupt_stored_post_does_not_block_screen_or_offer(self):
        conn = mentions._db()
        try:
            good_unscreened = {"id": "10", "text": "@teenydroid hello", "authorId": "1", "authorUsername": "alice"}
            good_pending = {"id": "2", "text": "@teenydroid second", "authorId": "2", "authorUsername": "bob"}
            conn.execute(
                "INSERT INTO x_mentions (id, text, post, status, seen_at, updated_at) VALUES (?,?,?,?,?,?)",
                ("1", "broken", "{not-json", "unscreened", T0, T0),
            )
            conn.execute(
                "INSERT INTO x_mentions (id, text, post, status, seen_at, updated_at) VALUES (?,?,?,?,?,?)",
                ("10", good_unscreened["text"], json.dumps(good_unscreened), "unscreened", T0, T0),
            )
            conn.execute(
                "INSERT INTO x_mentions (id, text, post, status, seen_at, updated_at) VALUES (?,?,?,?,?,?)",
                ("3", "bad pending", "[1,2]", "pending", T0, T0),
            )
            conn.execute(
                "INSERT INTO x_mentions (id, text, post, status, seen_at, updated_at) VALUES (?,?,?,?,?,?)",
                ("2", good_pending["text"], json.dumps(good_pending), "pending", T0, T0),
            )
            mentions._set_cursor(conn, mentions.POLL, None, T0)
        finally:
            conn.close()

        offered_ids: list[str] = []
        allow = SimpleNamespace(kind="allow", reason=None, hold_id=None)
        with mock.patch.object(mentions, "_screen", return_value=allow), \
             mock.patch.object(mentions, "_offer", side_effect=lambda p: offered_ids.append(p["id"])):
            res = mentions.ingest(offer=True)

        # Numeric order: "2" must be offered before "10" (not lexicographical "10" before "2").
        self.assertEqual(offered_ids, ["2", "10"])
        self.assertEqual(res["offered"], 2)
        conn = mentions._db()
        try:
            rows = {r["id"]: (r["status"], r["note"]) for r in conn.execute("SELECT id, status, note FROM x_mentions").fetchall()}
        finally:
            conn.close()
        self.assertEqual(rows["1"], ("skipped", "corrupt stored post"))
        self.assertEqual(rows["3"], ("skipped", "corrupt stored post"))
        self.assertEqual(rows["2"][0], "offered")
        self.assertEqual(rows["10"][0], "offered")

    def test_cursor_never_rewinds_and_corrupt_poll_timestamp_recovers(self):
        conn = mentions._db()
        try:
            mentions._set_cursor(conn, "mentions", "500", T0)
            # Corrupt future poll timestamp must not stall polling forever.
            mentions._set_cursor(conn, mentions.POLL, None, T0 + 10 * 86400.0)
        finally:
            conn.close()

        fake_x = _FakeX({
            "newestId": "100",
            "posts": [
                {"id": "not-an-int", "text": "@teenydroid bad"},
                {"id": "200", "text": "@teenydroid older"},
            ],
        })
        allow = SimpleNamespace(kind="allow", reason=None, hold_id=None)
        with mock.patch.object(mentions, "_screen", return_value=allow), \
             mock.patch.object(mentions, "_offer"):
            res = mentions.ingest(offer=True, x=fake_x)
        self.assertEqual(res["cursor"], "500")
        conn = mentions._db()
        try:
            row = conn.execute("SELECT since_id FROM x_cursor WHERE name = 'mentions'").fetchone()
        finally:
            conn.close()
        self.assertEqual(row["since_id"], "500")

    def test_validation_guards_on_mark_release_held_list_and_ingest(self):
        with self.assertRaises(hand.HandError):
            mentions.mark("", "skipped")
        with self.assertRaises(hand.HandError):
            mentions.mark("1", "skipped", note=123)  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            mentions.mentions_list(status="bogus")
        with self.assertRaises(hand.HandError):
            mentions.mentions_list(limit=True)  # type: ignore[arg-type]
        with self.assertRaises(hand.HandError):
            mentions.mentions_list(limit=0)
        with self.assertRaises(hand.HandError):
            mentions.note_requests(limit=-5)
        with self.assertRaises(hand.HandError):
            mentions.ingest(max_results=0)
        with self.assertRaises(hand.HandError):
            mentions.ingest(max_results=True)  # type: ignore[arg-type]

        # release_held must reject bool True so it cannot match hold_id=1.
        conn = mentions._db()
        try:
            conn.execute(
                "INSERT INTO x_mentions (id, text, post, status, hold_id, seen_at, updated_at)"
                " VALUES ('77', '@teenydroid hi', '{}', 'held', 1, ?, ?)",
                (T0, T0),
            )
        finally:
            conn.close()
        self.assertFalse(mentions.release_held("77", True))  # type: ignore[arg-type]
        self.assertTrue(mentions.release_held("77", 1))


if __name__ == "__main__":
    unittest.main()
