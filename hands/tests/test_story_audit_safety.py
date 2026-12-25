"""The story audit (hands/lib/teeny_hands/story/audit.py) over damaged rows
and malformed refs: a ref resolves only when it names a row's id exactly, a
refs column that is not a list is flagged and never passes or stops the
audit, and the report always prints as valid JSON."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands import hand  # noqa: E402
from teeny_hands.story import audit, store  # noqa: E402

HANDS = Path(__file__).resolve().parents[1]


class AuditSafety(unittest.TestCase):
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
        self.conn.executescript(
            "CREATE TABLE bounties (id INTEGER PRIMARY KEY AUTOINCREMENT);"
            "CREATE TABLE x_posts (id TEXT PRIMARY KEY);"
            "CREATE TABLE stats (date TEXT, source TEXT, metric TEXT, value REAL);"
            "INSERT INTO bounties (id) VALUES (1), (12);"
            "INSERT INTO x_posts (id) VALUES ('900'), ('0900');"
            "INSERT INTO stats VALUES ('2026-12-23', 'x', 'followers', 3);"
            "INSERT INTO storylines (key, title, premise, question_at, created_at, updated_at)"
            " VALUES ('rent', 't', 'p', 1, 1, 1);")
        self.conn.commit()

    def resolve(self, ref):
        resolver = audit.Resolver()
        try:
            return resolver.resolve(ref)
        finally:
            resolver.close()

    def beat(self, refs: str, post_id: str = "p1", surface: str = "web") -> None:
        """A beat whose refs column holds REFS exactly as given."""
        self.conn.execute("INSERT INTO story_beats (storyline, at, post_id, surface, text, refs) VALUES"
                          " ('rent', 1, ?, ?, 'words', ?)", (post_id, surface, refs))
        self.conn.commit()

    def flagged(self):
        got = audit.audit("rent")
        # As hand.emit prints it, held to strict JSON and UTF-8.
        json.dumps(got, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return got, [(u["ref"], u["why"]) for u in got["storylines"][0]["unsourced"]]

    # --- a key is the id exactly as written

    def test_an_exact_integer_id_resolves(self):
        self.assertIsNone(self.resolve("bounties:1"))
        self.assertIsNone(self.resolve("bounties:12"))
        self.assertEqual(self.resolve("bounties:2"), "no such bounties row")

    def test_a_key_sqlite_would_coerce_to_an_id_does_not_resolve(self):
        for key in ("1.0", " 1", "1 ", "1\n", "+1", "01", "1e0", "1.", "0x1", "nan", "inf", "true", "9" * 40):
            with self.subTest(key=key):
                self.assertEqual(self.resolve(f"bounties:{key}"), "no such bounties row")

    def test_text_ids_match_as_text(self):
        self.assertIsNone(self.resolve("x_posts:900"))
        self.assertIsNone(self.resolve("x_posts:0900"))
        self.assertEqual(self.resolve("x_posts:900.0"), "no such x_posts row")

    def test_a_coerced_ref_makes_the_report_unclean(self):
        self.beat('["bounties:1", "bounties:1.0"]')
        got, flagged = self.flagged()
        self.assertEqual(flagged, [("bounties:1.0", "no such bounties row")])
        self.assertFalse(got["clean"])

    # --- lone surrogates

    def test_a_lone_surrogate_does_not_resolve_and_does_not_raise(self):
        self.assertEqual(self.resolve("bounties:\ud800"), "no such bounties row")
        self.assertEqual(self.resolve("stats:2026-12-23:x:\ud800"), "no such stats row")
        self.assertIsNone(self.resolve("stats:2026-12-23:x:followers"))

    def test_a_surrogate_ref_is_flagged_printably_and_the_rest_still_audited(self):
        self.beat('["x_posts:\\ud800", "\\udcff", "file:ok.txt", "bounties:77"]')
        _, flagged = self.flagged()
        self.assertEqual(flagged, [("x_posts:\\ud800", "no such x_posts row"), ("\\udcff", "not a source ref"),
                                   ("bounties:77", "no such bounties row")])

    def test_a_storyline_key_that_is_not_utf8_is_refused(self):
        with self.assertRaises(hand.Refused) as ctx:
            audit.audit("\udcff")
        self.assertEqual((ctx.exception.reason, ctx.exception.detail), ("unknown storyline", {"storyline": "\\udcff"}))

    def test_the_cli_refuses_a_key_that_is_not_utf8_with_exit_2(self):
        done = subprocess.run([os.fsencode(HANDS / "story"), b"audit", b"--storyline", b"\xff"], capture_output=True,
                              env={**os.environ, "PYTHONUTF8": "1"})
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertEqual(json.loads(done.stdout)["refused"], "unknown storyline")

    # --- a refs column that is not a list of strings

    def test_an_object_of_valid_refs_is_not_clean(self):
        self.beat('{"bounties:1": 0}')
        got, flagged = self.flagged()
        self.assertEqual(flagged, [(None, "the beat's refs are not a list")])
        self.assertFalse(got["clean"])
        self.assertEqual(got["storylines"][0]["refs"], 0)

    def test_a_scalar_is_flagged_once_and_does_not_raise(self):
        for n, raw in enumerate(("5", "true", "NaN", "Infinity", '"bounties:1"')):
            with self.subTest(raw=raw):
                self.conn.execute("DELETE FROM story_beats")
                self.beat(raw, post_id=f"p{n}")
                self.assertEqual(self.flagged()[1], [(None, "the beat's refs are not a list")])

    def test_nothing_cited_is_flagged_once(self):
        for n, raw in enumerate(("null", "[]", "{}", "", "{bad")):
            with self.subTest(raw=raw):
                self.conn.execute("DELETE FROM story_beats")
                self.beat(raw, post_id=f"p{n}")
                self.assertEqual(self.flagged()[1], [(None, "the beat cites nothing")])

    def test_a_damaged_beat_does_not_hide_the_next_one(self):
        self.beat("null", post_id="p1")
        self.beat('["bounties:77"]', post_id="p2")
        got, flagged = self.flagged()
        self.assertCountEqual(flagged, [(None, "the beat cites nothing"), ("bounties:77", "no such bounties row")])
        self.assertEqual(got["unsourced"], 2)

    def test_items_that_are_not_strings_are_named_as_valid_json(self):
        self.beat('[NaN, -Infinity, true, null, 1, ["bounties:1"]]')
        _, flagged = self.flagged()
        self.assertEqual([ref for ref, _ in flagged], ["NaN", "-Infinity", "true", "null", "1", '["bounties:1"]'])
        self.assertEqual({why for _, why in flagged}, {"not a source ref"})

    # --- what must not change

    def test_a_sound_beat_is_clean(self):
        self.beat('["bounties:1", "file:ok.txt", "stats:2026-12-23:x:followers", "gh:someone/tool#4"]',
                  post_id="900", surface="x")
        got, flagged = self.flagged()
        self.assertEqual(flagged, [])
        self.assertTrue(got["clean"])
        self.assertEqual(got["storylines"][0]["refs"], 4)
        self.assertEqual([u["ref"] for u in got["unchecked"]], ["gh:someone/tool#4"])

    def test_the_ledger_is_closed_when_the_resolver_cannot_open(self):
        conn = mock.Mock()
        with mock.patch.object(store, "db", return_value=conn), \
                mock.patch.object(audit, "Resolver", side_effect=OSError("unreadable")):
            with self.assertRaises(OSError):
                audit.audit()
        conn.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
