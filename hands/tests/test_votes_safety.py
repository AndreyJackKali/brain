"""Safety, concurrency, and ballot-integrity regression tests for teeny_hands.votes."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from teeny_hands import hand, requests, votes, xpost
from teeny_hands.x import mentions

T0 = 1791000000.0

FAKE_X = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
root = Path(os.environ["TEENY_ROOT"])
mode = (root / "x-mode").read_text().strip()
body = json.loads(sys.stdin.read() or "{}")
with (root / "x-calls.jsonl").open("a") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "body": body}) + "\\n")
if mode == "dry":
    print(json.dumps({"dry_run": True}))
else:
    print(json.dumps({"id": "5000"}))
"""


class VotesSafetyTest(unittest.TestCase):
    TEXT = "what should i build next? reply with a number. 1: a plant timer. 2: a pomodoro bot. 3: a recipe scaler"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "state").mkdir()
        (self.root / "secrets").mkdir()
        (self.root / "hands").mkdir()
        fake_x = self.root / "hands" / "x"
        fake_x.write_text(FAKE_X)
        fake_x.chmod(0o755)
        (self.root / "x-mode").write_text("live")

        self._saved_env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        os.environ["X_BOT_USERNAME"] = "tinyterminal_"
        os.environ.pop("DRY_RUN", None)
        hand._ENV_CACHE = None

        conn = hand.db()
        try:
            conn.executescript(mentions.SCHEMA)
        finally:
            conn.close()
        self.ids = []
        for i in range(4):
            self.assertTrue(requests.record("x:mentions", f"q{i}", "fren", f"can you build me thing {i}?"))
            conn = hand.db()
            try:
                rid = conn.execute(
                    "SELECT id FROM build_requests WHERE source = 'x:mentions' AND source_id = ?", (f"q{i}",)
                ).fetchone()["id"]
            finally:
                conn.close()
            self.ids.append(rid)

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._saved_env)
        hand._ENV_CACHE = None
        self._tmp.cleanup()

    def _rows(self, rows: list[tuple[str, str | None, str | None, str, float]]) -> None:
        conn = hand.db()
        try:
            conn.executemany(
                "INSERT INTO x_mentions (id, author_id, author_username, conversation_id, text, post, status, seen_at, updated_at)"
                " VALUES (?, ?, ?, '5000', ?, '{}', 'offered', ?, ?)",
                [(i, aid, name, text, at, at) for i, aid, name, text, at in rows],
            )
        finally:
            conn.close()

    def _opened(self) -> dict:
        out = votes.open_vote({"text": self.TEXT, "options": self.ids[:3]})
        self.assertTrue(out["opened"], out)
        return out

    def test_choice_rejects_non_string_invalid_options_and_unicode_digit_bypass(self) -> None:
        self.assertIsNone(votes.choice(None, 3))  # type: ignore[arg-type]
        self.assertIsNone(votes.choice("1", 0))
        self.assertIsNone(votes.choice("1", True))  # type: ignore[arg-type]
        self.assertIsNone(votes.choice("12", 3))
        self.assertEqual(votes.choice("@alice 2", 3), 2)

    def test_count_separates_id_and_username_namespaces_and_blocks_self_id_ballots(self) -> None:
        self._opened()
        # Account A has author_id='12345' (username 'alice'); account B has no id and username='12345'.
        # Also bot's own author_id ('id-bot') posts an id-only ballot after appearing with its handle.
        self._rows([
            ("r1", "12345", "alice", "1", T0 + 100),
            ("r2", None, "12345", "2", T0 + 200),
            ("r3", "id-bot", "tinyterminal_", "hello", T0 + 250),
            ("r4", "id-bot", None, "3", T0 + 300),
        ])
        got = votes.current()["vote"]["so_far"]
        self.assertEqual(got["accounts"], 2)
        self.assertEqual([t["votes"] for t in got["tally"]], [1, 1, 0])
        self.assertEqual(got["why"], "a tie")

    def test_count_breaks_equal_seen_at_ties_deterministically_by_id(self) -> None:
        self._opened()
        self._rows([
            ("r1", "id-ann", "ann", "1", T0 + 100),
            ("r2", "id-ann", "ann", "2", T0 + 100),
        ])
        got = votes.current()["vote"]["so_far"]
        self.assertEqual([t["votes"] for t in got["tally"]], [0, 1, 0])

    def test_open_vote_rejects_non_positive_option_ids_and_serializes_concurrent_openers(self) -> None:
        with self.assertRaises(hand.HandError):
            votes.open_vote({"text": self.TEXT, "options": [0, self.ids[0]]})
        with self.assertRaises(hand.HandError):
            votes.open_vote({"text": self.TEXT, "options": [-1, self.ids[0]]})

        # Pause inside xpost.post BEFORE DB insert to prove hand.lock("votes") serializes concurrent openers.
        entered = threading.Event()
        release = threading.Event()
        posts: list[str] = []
        real_post = xpost.post

        def slow_post(text: str, **kwargs):
            posts.append(text)
            entered.set()
            release.wait(timeout=5)
            return real_post(text, **kwargs)

        results: list[dict] = []
        refusals: list[str] = []

        def opener() -> None:
            try:
                results.append(votes.open_vote({"text": self.TEXT, "options": self.ids[:3]}))
            except hand.Refused as exc:
                refusals.append(exc.detail.get("rule", ""))

        with mock.patch.object(xpost, "post", side_effect=slow_post):
            t1 = threading.Thread(target=opener)
            t2 = threading.Thread(target=opener)
            t1.start()
            self.assertTrue(entered.wait(timeout=5))
            t2.start()
            threading.Timer(0.15, release.set).start()
            t1.join(timeout=10)
            t2.join(timeout=10)

        self.assertFalse(t1.is_alive())
        self.assertFalse(t2.is_alive())
        self.assertEqual(len(posts), 1)
        self.assertEqual(len(results), 1)
        self.assertEqual(refusals, ["open"])

    def test_settle_race_never_overwrites_honoured_and_mixed_invalid_options_rejected(self) -> None:
        self._opened()
        self._rows([("r1", "id-ann", "ann", "2", T0 + 100)])
        os.environ["TEENY_NOW"] = str(T0 + 8 * 86400)

        # Two connections race: t1 pauses inside votes.count() while t2 settles and honours the winner.
        # Without transactional settle() + WHERE status = 'open', t2 commits 'honoured' during t1's count()
        # and t1's subsequent UPDATE overwrites status back to 'closed'.
        in_count = threading.Event()
        release = threading.Event()
        errors: list[BaseException] = []
        real_count = votes.count
        first = {"done": False}

        def slow_count(conn, vote):
            res = real_count(conn, vote)
            if not first["done"]:
                first["done"] = True
                in_count.set()
                release.wait(timeout=5)
            return res

        def run_t1() -> None:
            conn = votes.db()
            try:
                votes.settle(conn)
            except BaseException as exc:  # pragma: no cover
                errors.append(exc)
            finally:
                conn.close()

        def run_t2() -> None:
            conn = votes.db()
            try:
                votes.settle(conn)
                votes.honour(conn, self.ids[1])
            except BaseException as exc:  # pragma: no cover
                errors.append(exc)
            finally:
                conn.close()

        with mock.patch.object(votes, "count", side_effect=slow_count):
            t1 = threading.Thread(target=run_t1)
            t2 = threading.Thread(target=run_t2)
            t1.start()
            self.assertTrue(in_count.wait(timeout=5))
            t2.start()
            threading.Timer(0.15, release.set).start()
            t1.join(timeout=10)
            t2.join(timeout=10)

        self.assertFalse(t1.is_alive())
        self.assertFalse(t2.is_alive())
        self.assertEqual(errors, [])

        conn = votes.db()
        try:
            row = conn.execute("SELECT status FROM votes ORDER BY id DESC LIMIT 1").fetchone()
            self.assertEqual(row["status"], "honoured")
            # Partially corrupt options list must be rejected wholly so ballot numbers never shift.
            conn.execute("UPDATE votes SET options = ?, status = 'open'", ('[1, "bad", 3]',))
        finally:
            conn.close()
        out_mixed = votes.current()
        self.assertEqual(out_mixed["vote"]["options"], [])
        self.assertIsNone(out_mixed["vote"]["result"]["winner"])

        conn = votes.db()
        try:
            conn.execute("UPDATE votes SET options = '{bad-json', tally = '{bad-json', status = 'closed'")
        finally:
            conn.close()
        out = votes.current()
        self.assertEqual(out["vote"]["options"], [])
        self.assertEqual(out["vote"]["result"], {})


if __name__ == "__main__":
    unittest.main()
