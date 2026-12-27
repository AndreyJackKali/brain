"""Regression tests for story.audit falsy scalar refs, secrets/.git file fences, corrupt hands.db resilience, and non-string storyline keys."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.story import audit, store  # noqa: E402


class StoryAuditFalsyScalarsAndFencesTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ, {"TEENY_ROOT": str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        (self.root / "ok.txt").write_text("ok", encoding="utf-8")
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "teeny.env").write_text("SECRET=1\n", encoding="utf-8")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
        (self.root / "state").mkdir(exist_ok=True)
        (self.root / "state" / "health.json").write_text("{}", encoding="utf-8")
        (self.root / "leak_link").symlink_to(self.root / "secrets" / "teeny.env")
        self.conn = store.db()
        self.addCleanup(self.conn.close)
        self.conn.executescript(
            "CREATE TABLE x_posts (id TEXT PRIMARY KEY);"
            "INSERT INTO x_posts (id) VALUES ('900');"
            "INSERT INTO storylines (key, title, premise, question_at, created_at, updated_at)"
            " VALUES ('rent', 't', 'p', 1, 1, 1);"
        )
        self.conn.commit()

    def test_file_refs_block_secrets_and_dot_git_including_symlinks_while_allowing_state_health(self) -> None:
        res = audit.Resolver()
        try:
            self.assertIsNone(res.resolve("file:ok.txt"))
            self.assertIsNone(res.resolve("file:state/health.json"))
            for forbidden in (
                "file:secrets/teeny.env",
                "file:SECRETS/teeny.env",
                "file:.git/config",
                "file:.GIT/config",
                "file:sub/../secrets/teeny.env",
                "file:leak_link",
            ):
                with self.subTest(ref=forbidden):
                    self.assertEqual(res.resolve(forbidden), "outside the checkout")
            for ctrl in ("file:ok.txt\n", "file:\tok.txt", "file:ok\ud800.txt"):
                with self.subTest(ref=ctrl):
                    self.assertEqual(res.resolve(ctrl), "unreadable file ref")
        finally:
            res.close()

    def test_falsy_scalar_refs_are_flagged_as_not_a_list_even_under_fallback_loader(self) -> None:
        for idx, raw in enumerate(("false", "0", "0.0", '""')):
            with self.subTest(raw=raw):
                self.conn.execute("DELETE FROM story_beats")
                self.conn.execute(
                    "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
                    " VALUES ('rent', 1, ?, 'web', 'words', ?)",
                    (f"p{idx}", raw),
                )
                self.conn.commit()
                got = audit.audit("rent")
                self.assertEqual(
                    got["storylines"][0]["unsourced"],
                    [{"beat_id": got["storylines"][0]["unsourced"][0]["beat_id"], "ref": None, "why": "the beat's refs are not a list"}],
                )

        self.conn.execute("DELETE FROM story_beats")
        self.conn.execute(
            "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
            " VALUES ('rent', 'bad-ts', 'p_bad', 'web', 'words', 'false')"
        )
        self.conn.commit()
        got_fallback = audit.audit("rent")
        self.assertEqual(got_fallback["storylines"][0]["unsourced"][0]["why"], "the beat's refs are not a list")

    def test_non_string_storyline_key_padded_x_post_id_and_corrupt_hands_db_are_handled_safely(self) -> None:
        for bad_key in (123, True, ["rent"]):
            with self.subTest(key=bad_key):
                with self.assertRaises(hand.Refused) as ctx:
                    audit.audit(bad_key)  # type: ignore[arg-type]
                self.assertEqual(ctx.exception.reason, "unknown storyline")

        self.conn.execute("DELETE FROM story_beats")
        self.conn.execute(
            "INSERT INTO story_beats (storyline, at, post_id, surface, text, refs)"
            " VALUES ('rent', 1, ' 900 ', 'x', 'words', '[\"file:ok.txt\"]')"
        )
        self.conn.commit()
        padded = audit.audit("rent")
        self.assertEqual(padded["storylines"][0]["unsourced"][0]["why"], "the post is not in the X ledger")

        corrupt_root = self.root / "corrupt_box"
        (corrupt_root / "state").mkdir(parents=True)
        (corrupt_root / "state" / "hands.db").write_bytes(b"not a sqlite database file")
        with mock.patch.dict(os.environ, {"TEENY_ROOT": str(corrupt_root)}):
            res = audit.Resolver()
            try:
                self.assertEqual(res.resolve("x_posts:900"), "no such x_posts row")
            finally:
                res.close()


if __name__ == "__main__":
    unittest.main()
