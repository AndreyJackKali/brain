"""Safety and edge-case tests for x/peers.py: search-reuse integrity on X
errors, peer-list & per_peer enforcement on reused reads, visit in-flight
caps, malformed payload hardening, and strict media_ids validation."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from .support import HOUR, T0
from .test_peers import DAY, PeersBase, at_iso, found
from teeny_hands import hand
from teeny_hands.x import peers
from teeny_hands.x.client import XError, XPaused

SEARCH = "/2/tweets/search/recent"


class ReuseSafetyTest(PeersBase):
    def test_failed_or_paused_search_does_not_poison_reuse_window(self):
        self.peers_file("alice\n")
        for exc in (XPaused(T0 + HOUR), XError("rate limited", status=429), XError("down", status=503)):
            with self.subTest(exc=type(exc).__name__):
                with mock.patch("teeny_hands.x.cache.reads") as m_reads:
                    m_reads.return_value.search_posts.side_effect = exc
                    out = peers.read(reuse_hours=4)
                    self.assertIn("errors", out)
                    self.assertEqual(out["posts"], [])
                # Next read within reuse_hours must still search X instead of reusing empty search
                self.x.route("GET", SEARCH, found(("501", "alice", "fresh post", T0 - HOUR)))
                again = peers.read(reuse_hours=4)
                self.assertNotIn("reused", again)
                self.assertEqual([p["id"] for p in again["posts"]], ["501"])
                # Clear x_peer_searches before next subTest
                conn = hand.db()
                try:
                    conn.execute("DELETE FROM x_peer_searches")
                    conn.commit()
                finally:
                    conn.close()

    def test_reused_read_respects_updated_peer_list_per_peer_and_corrupt_rows(self):
        self.peers_file("alice\nbob_builder\n")
        self.x.route("GET", SEARCH, found(
            ("601", "alice", "a1", T0 - 2 * HOUR),
            ("602", "alice", "a2", T0 - HOUR),
            ("603", "bob_builder", "b1", T0 - HOUR),
        ))
        first = peers.read(per_peer=2, reuse_hours=4)
        self.assertEqual([p["id"] for p in first["posts"]], ["603", "602", "601"])

        # Inject corrupt rows into x_peer_reads
        conn = hand.db()
        try:
            conn.execute(
                "INSERT INTO x_peer_reads (post_id, author_username, read_at, source, post) VALUES (?, ?, ?, ?, ?)",
                ("bad1", "alice", T0, "peer", "null"),
            )
            conn.execute(
                "INSERT INTO x_peer_reads (post_id, author_username, read_at, source, post) VALUES (?, ?, ?, ?, ?)",
                ("bad2", "alice", T0, "peer", json.dumps({"id": "not-numeric", "authorUsername": "alice"})),
            )
            conn.commit()
        finally:
            conn.close()

        # Remove bob_builder from peers file and tighten per_peer=1
        self.peers_file("alice\n")
        self.at(T0 + HOUR)
        reused = peers.read(per_peer=1, reuse_hours=4)
        self.assertTrue(reused["reused"])
        self.assertEqual([p["id"] for p in reused["posts"]], ["602"])

    def test_non_positive_per_peer_makes_no_x_call(self):
        self.peers_file("alice\n")
        before = len(self.searched())
        out = peers.read(per_peer=0)
        self.assertEqual(out["posts"], [])
        self.assertEqual(len(self.searched()), before)


class TimestampAndTrendingSafetyTest(PeersBase):
    def test_created_treats_naive_iso_as_utc_and_handles_lowercase_z(self):
        expected = datetime(2026, 12, 24, 5, 0, 0, tzinfo=timezone.utc).timestamp()
        self.assertEqual(peers._created({"createdAt": "2026-12-24T05:00:00"}), expected)
        self.assertEqual(peers._created({"createdAt": "2026-12-24T05:00:00z"}), expected)
        self.assertIsNone(peers._created({"createdAt": None}))
        self.assertIsNone(peers._created({"createdAt": "not-a-date"}))

    def test_trending_handles_malformed_board_and_case_or_whitespace_urls(self):
        with mock.patch("teeny_hands.trend.top.top", return_value=["bad"]):
            out = peers.trending()
            self.assertEqual(out["posts"], [])
            self.assertIn("unavailable", out)

        board = {
            "stories": [
                "not-a-dict",
                {
                    "id": "s1",
                    "title": "Story 1",
                    "posts": [
                        "not-a-dict",
                        {"url": "  HTTPS://X.COM/Alice/status/7001?s=20  ", "text": "hello world", "at": at_iso(T0 - HOUR)},
                    ],
                },
            ]
        }
        with mock.patch("teeny_hands.trend.top.top", return_value=board):
            out = peers.trending(stories=2, per_story=2)
            self.assertEqual([p["id"] for p in out["posts"]], ["7001"])
            self.assertEqual(out["posts"][0]["authorUsername"], "Alice")

        with mock.patch("teeny_hands.trend.top.top", return_value={"stories": "bad"}):
            self.assertEqual(peers.trending()["posts"], [])


class SuggestAndTouchSafetyTest(PeersBase):
    def test_falsy_non_list_media_ids_are_rejected(self):
        cand = {"quote_of": "201", "text": "sharp take", "relevance": 5}
        for bad in (0, False, "", {}):
            with self.subTest(bad=bad), self.assertRaises(hand.HandError):
                peers.suggest({"candidates": [cand], "media_ids": bad})

    def test_in_flight_visit_counts_against_weekly_visit_limit(self):
        self.peers_file("alice\n")
        self.x.route("GET", SEARCH, found(("801", "alice", "hello", T0 - HOUR)))
        peers.read()
        conn = peers._db()
        try:
            with hand.transaction(conn):
                conn.execute(
                    "INSERT INTO x_peer_candidates (batch, rank, quote_of, author, text, relevance, format, status, at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    ("b1", 0, "801", "alice", "hi", 5, "visit", "posting", T0 - DAY),
                )
        finally:
            conn.close()
        out = peers.suggest({"candidates": [{"quote_of": "801", "text": "drop by", "relevance": 5, "format": "visit"}]})
        self.assertIsNone(out["posted"])
        self.assertEqual(out["skipped"]["rule"], "visit")

    def test_record_touch_without_post_id_returns_false(self):
        self.peers_file("alice\n")
        self.assertFalse(peers.record_touch({"authorUsername": "alice"}, "999", "quote"))
        self.assertFalse(peers.record_touch({"authorUsername": "alice", "id": ""}, "999", "quote"))


if __name__ == "__main__":
    unittest.main()
