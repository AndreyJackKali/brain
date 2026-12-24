"""hands/story desk tells only what a row holds (docs/hands.md, "story"):
an amount is exact and never invented, a song is not a clip, one bad number
never hides the rest of its source, the answer is always JSON, and the
ledger opens under any checkout path and is never left open."""

from __future__ import annotations

import json
import os
import sqlite3
import unittest
from unittest import mock

from gh.support import T0
from story.test_story import DAY, HOUR, StoryScratch, payment
from teeny_hands import hand
from teeny_hands.lore import events as lore
from teeny_hands.media import assets
from teeny_hands.story import desk, store
from teeny_hands.surplus import sweep
from teeny_hands.wallet import store as wallet_store

NAN, INF = float("nan"), float("inf")


class DeskSafetyTest(StoryScratch):
    def by(self, kind):
        items, got = self.items(kind)
        return {i["source"]: i for i in items}, got

    # --- amounts ---------------------------------------------------------------------

    def test_an_amount_is_exact_and_a_small_one_is_never_zero(self):
        for asset, raw, said in (("ETH", 400_000_000_000, "0.0000004 ETH"), ("SOL", 5, "0.000000005 SOL"),
                                 ("SOL", 1_999_999_999, "1.999999999 SOL"), ("SOL", 100_000_000, "0.1 SOL"),
                                 ("USDC", 100_000_000, "100 USDC"), ("USDC", 1, "0.000001 USDC"),
                                 ("ETH", 9_007_199_254_740_993, "0.009007199254740993 ETH"),
                                 ("USDC", 0, "0 USDC"), ("USDC", None, "0 USDC"),
                                 ("OTHER", 1000, "1000 OTHER")):  # no decimals known: its zeros are its own
            self.assertEqual(desk._amount(asset, raw), said)

    def test_a_tiny_payment_is_told_at_its_size(self):
        conn = self.conn(wallet_store.SCHEMA)
        payment(conn, "vendor", "gas", asset="ETH", raw=400_000_000_000, usd=1400)
        conn.close()
        item = self.by("payment")[0]["wallet_payments:1"]
        self.assertEqual(item["what"], "the wallet paid 0.0000004 ETH (about $0.00) for a vendor")
        self.assertEqual(item["facts"]["amount"], "0.0000004 ETH")

    def test_a_sweep_refused_before_it_had_an_amount_names_none(self):
        self.configure(DRY_RUN="0")
        with mock.patch.object(hand, "now", return_value=T0 - HOUR):  # the rows the sweep itself writes
            sweep._refused_payout("no gas", "gas", {})
            sweep._refused_bridge("no vendor", "vendor", {})
        by, _ = self.by("sweep")
        self.assertEqual(by["surplus_runs:1"]["what"], "a sweep was stopped: no gas")
        self.assertEqual(by["surplus_runs:2"]["what"], "a sweep was stopped: no vendor")
        for item in by.values():
            self.assertEqual(item["stake"], "refused")
            self.assertNotIn("usd", item["facts"])

    def test_a_sweep_with_an_amount_still_names_it(self):
        conn = self.conn(sweep.SCHEMA)
        for outcome, asset, amount, usd in (("paid", "USDC", "12.5", 12_500_000), ("failed", "SOL", "0.1", 10_000_000),
                                            ("in_doubt", None, None, 3_000_000), ("failed", "SOL", None, 0)):
            conn.execute("INSERT INTO surplus_runs (at, step, outcome, asset, amount, usd_micro) VALUES"
                         " (?, 'payout', ?, ?, ?, ?)", (T0 - HOUR, outcome, asset, amount, usd))
        conn.close()
        by, _ = self.by("sweep")
        self.assertEqual([by[f"surplus_runs:{n}"]["what"] for n in (1, 2, 3, 4)],
                         ["spare money swept out of its wallet: 12.5 USDC (about $12.50)",
                          "a sweep of 0.1 SOL went wrong (failed)", "a sweep of $3.00 went wrong (in_doubt)",
                          "a sweep went wrong (failed)"])

    # --- media -----------------------------------------------------------------------

    def test_each_kind_of_media_is_named_for_what_it_is(self):
        said = {"image": "a picture of itself", "key": "a picture of itself", "meme": "a meme", "comic": "a comic",
                "song": "a song", "music": "a piece of music", "audio": "a piece of audio",
                "video": "a clip of itself", "reel": "a clip of itself", "film": "a clip of itself"}
        conn = self.conn(assets.SCHEMA)
        for kind in said:
            for status in ("done", "failed"):
                conn.execute("INSERT INTO media_assets (kind, status, prompt, created_at) VALUES (?, ?, 'p', ?)",
                             (kind, status, T0 - HOUR))
        conn.close()
        items, _ = self.items("media")
        self.assertEqual({(i["facts"]["media"], i["facts"]["status"]): i["what"] for i in items},
                         {**{(k, "done"): f"made {w}" for k, w in said.items()},
                          **{(k, "failed"): f"tried to make {w} and it failed" for k, w in said.items()}})

    # --- bad numbers -----------------------------------------------------------------

    def test_a_number_is_finite_and_never_a_bool(self):
        for bad in (NAN, INF, -INF, True, False, "3", None, [], 10 ** 400):
            self.assertIsNone(desk._number(bad), repr(bad)[:20])
            self.assertIsNone(desk._stamp(bad), repr(bad)[:20])
        self.assertIsNone(desk._stamp(T0 * 1e6))  # a finite number no date holds
        self.assertEqual((desk._number(0), desk._number(1.5), desk._stamp(T0)), (0, 1.5, T0))

    def test_an_alarm_with_a_bad_time_never_hides_the_others(self):
        self.health("alarm", "outage:100", {"failures": 2, "first_failed_at": T0 - 2 * HOUR})
        for n, bad in enumerate((NAN, INF, T0 * 1e6, True)):
            self.health("alarm", f"cron:{n}", {"since": bad, "failures": bad})
        self.health("alarm", "act:9", {"first_failed_at": NAN, "since": T0 - HOUR})  # the next good time is used
        by, got = self.by("outage")
        self.assertFalse([u for u in got["unavailable"] if u.startswith("health:")], got["unavailable"])
        self.assertEqual(by["stimuli:health:alarm:outage:100"]["what"],
                         f"its model stopped answering (since {store.iso(T0 - 2 * HOUR)})")
        for n in range(4):
            item = by[f"stimuli:health:alarm:cron:{n}"]
            self.assertEqual(item["what"], "some of its scheduled jobs stopped running")
            self.assertNotIn("since", item["facts"])
        self.assertNotIn("failures", by["stimuli:health:alarm:cron:0"]["facts"])
        self.assertIn(store.iso(T0 - HOUR), by["stimuli:health:alarm:act:9"]["what"])

    def test_a_recovery_with_no_real_span_names_none(self):
        for n, back in enumerate((NAN, T0 - 3 * HOUR, None)):  # the second is before the outage began
            self.health("recovered", f"outage:{n}", {"first_failed_at": T0 - 2 * HOUR, "recovered_at": back})
        by, _ = self.by("outage")
        self.assertEqual({i["what"] for i in by.values()}, {"its model answers again"})
        self.assertEqual(len(by), 3)

    def test_a_model_bill_that_is_no_number_is_no_item(self):
        for n, bad in enumerate((NAN, INF, True, 10 ** 400)):
            self.health("daily", f"daily:{n}", {"day": "2026-09-13", "cost": {"usd": bad, "calls": 1}})
        self.health("daily", "daily:ok", {"day": "2026-09-13", "cost": {"usd": 0, "calls": 1}})
        by, got = self.by("model_bill")
        self.assertEqual(set(by), {"stimuli:health:daily:daily:ok"}, got["unavailable"])

    def test_a_rewrite_with_a_bad_time_never_hides_the_others(self):
        self.archive({"id": "bad1", "verdict": "rejected", "recorded_at": NAN},
                     {"id": "bad2", "verdict": "rejected", "recorded_at": INF},
                     {"id": "bad3", "verdict": "rejected", "recorded_at": 10 ** 400},
                     {"id": "ok1", "verdict": "rejected", "recorded_at": lore._iso(T0 - HOUR)},
                     {"id": "ok2", "gen": 3, "merged_at": lore._iso(T0 - HOUR)})
        items, got = self.items()
        self.assertEqual({i["source"] for i in items}, {"evolve:ok1", "evolve:ok2"}, got["unavailable"])

    # --- the answer ------------------------------------------------------------------

    def test_half_a_surrogate_pair_never_loses_the_whole_answer(self):
        self.archive({"id": "g3c2", "verdict": "rejected", "title": "a louder voice \ud83d", "reason": "no \ude00",
                      "recorded_at": lore._iso(T0 - HOUR)},
                     {"id": "g3c3", "verdict": "rejected", "title": "a whole one \U0001f600",
                      "recorded_at": lore._iso(T0 - HOUR)})
        code, out = self.run_hand("desk")
        self.assertEqual(code, 0, out)
        by = {i["source"]: i for i in out["items"]}
        self.assertEqual(by["evolve:g3c2"]["what"], "a rewrite of itself failed its automated checks: a louder voice ?")
        self.assertEqual(by["evolve:g3c2"]["facts"]["reason"], "no ?")
        self.assertTrue(by["evolve:g3c3"]["what"].endswith("a whole one \U0001f600"))

    def test_the_answer_is_strict_json(self):
        self.health("alarm", "outage:1", {"failures": NAN, "issue": {"n": [INF, 1]}})
        _, got = self.items()
        json.dumps(got, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.assertEqual(got["items"][0]["facts"]["issue"], {"n": [None, 1]})

    # --- the ledger ------------------------------------------------------------------

    def test_the_ledger_opens_under_any_checkout_path(self):
        for name in ("box#1?q", "box%20a"):
            special = self.root / name
            special.mkdir()
            with mock.patch.dict(os.environ, {"TEENY_ROOT": str(special)}):
                conn = self.conn(wallet_store.SCHEMA)
                conn.execute(
                    "INSERT INTO bounties (id, created_at, title, rules, prize_raw, deadline, channels, status, paid_at)"
                    " VALUES (7, ?, 'fix bug', 'rules', 1000000, ?, '[]', 'paid', ?)",
                    (T0 - 2 * HOUR, T0 + DAY, T0 - HOUR),
                )
                payment(conn, "bill", "bill-server")
                conn.commit()
                conn.close()
                ledger = desk.Ledger()
                try:
                    self.assertEqual(len(desk.payments(ledger, T0 - DAY)), 1, name)
                    self.assertEqual([b["source"] for b in desk.bounties(ledger, T0 - DAY)], ["bounties:7"], name)
                finally:
                    ledger.close()

    def test_the_ledger_is_read_only(self):
        self.conn(wallet_store.SCHEMA).close()
        ledger = desk.Ledger()
        try:
            with self.assertRaises(sqlite3.OperationalError):
                ledger.need("wallet_payments").execute("DELETE FROM wallet_payments")
        finally:
            ledger.close()

    def test_a_ledger_that_is_no_database_is_not_left_open(self):
        (hand.state_dir() / "hands.db").write_bytes(b"not a database " * 100)
        opened = []
        connect = sqlite3.connect

        def spy(*args, **kwargs):
            opened.append(connect(*args, **kwargs))
            return opened[-1]

        with mock.patch.object(desk.sqlite3, "connect", spy), self.assertRaises(sqlite3.DatabaseError):
            desk.Ledger()
        self.assertEqual(len(opened), 1)
        with self.assertRaises(sqlite3.ProgrammingError):  # closed
            opened[0].execute("SELECT 1")


if __name__ == "__main__":
    unittest.main()
