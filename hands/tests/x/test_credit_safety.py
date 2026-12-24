"""State-machine and safety regression tests for teeny_hands.x.credit."""

from __future__ import annotations

import unittest

from .support import MINUTE, T0, Scratch
from teeny_hands.x import credit


def _row() -> dict | None:
    conn = credit.open_db(credit.SCHEMA)
    try:
        got = conn.execute("SELECT * FROM x_credit_pause WHERE id = 1").fetchone()
        return dict(got) if got else None
    finally:
        conn.close()


class CreditSafetyTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        self.at(T0)

    def test_probed_rejects_none_empty_and_expired_lease_tokens(self) -> None:
        until = credit.ran_out()
        # Previously probed(None, 200) matched row["probe"] == None and deleted the active pause.
        for bad_token in (None, "", 123):
            with self.subTest(token=bad_token):
                got = credit.probed(bad_token, 200)  # type: ignore[arg-type]
                self.assertEqual(got, until)
                self.assertIsNotNone(_row())

        # Start a probe, let its lease expire, then ensure the expired prober cannot mutate state.
        self.at(T0 + 15 * MINUTE)
        at, token = credit.enter()
        self.assertIsNone(at)
        self.assertTrue(token)
        self.at(T0 + 15 * MINUTE + credit.PROBE_LEASE)
        ret = credit.probed(token, 200)
        self.assertIsNotNone(ret)
        self.assertIsNotNone(_row())

    def test_probed_accepts_any_2xx_and_ignores_bool_status(self) -> None:
        credit.ran_out()
        self.at(T0 + 15 * MINUTE)
        _, token = credit.enter()
        self.assertIsNotNone(token)
        self.assertIsNone(credit.probed(token, 204))
        self.assertIsNone(_row())

        credit.ran_out()
        self.at(T0 + 30 * MINUTE)
        _, token2 = credit.enter()
        self.assertIsNotNone(token2)
        nxt = credit.probed(token2, True)  # type: ignore[arg-type]
        self.assertEqual(nxt, T0 + 30 * MINUTE + credit.FIRST_WAIT)
        self.assertEqual(_row()["strikes"], 1)

    def test_ran_out_refreshes_expired_pause_row_instead_of_returning_zero_wait(self) -> None:
        credit.ran_out()
        self.at(T0 + 20 * MINUTE)
        refreshed = credit.ran_out()
        self.assertEqual(refreshed, T0 + 20 * MINUTE + credit.FIRST_WAIT)
        r = _row()
        self.assertEqual(r["strikes"], 1)
        self.assertEqual(r["until"], refreshed)
        self.assertIsNone(r["probe"])

    def test_corrupt_non_finite_row_and_iso_bounds_handled_safely(self) -> None:
        credit.ran_out()
        conn = credit.open_db(credit.SCHEMA)
        try:
            conn.execute("UPDATE x_credit_pause SET until = 'bad', probe_until = 'bad', strikes = 'bad' WHERE id = 1")
            conn.commit()
        finally:
            conn.close()
        self.assertIsNone(credit.paused())
        nxt = credit.ran_out()
        self.assertEqual(nxt, T0 + credit.FIRST_WAIT)

        for bad_ts in (True, False, float("nan"), float("inf"), float("-inf"), 1e20, "123"):
            with self.subTest(ts=bad_ts), self.assertRaises(ValueError):
                credit.iso(bad_ts)  # type: ignore[arg-type]

    def test_probed_caps_max_int64_corrupt_strikes_without_sqlite_overflow(self) -> None:
        credit.ran_out()
        conn = credit.open_db(credit.SCHEMA)
        try:
            conn.execute("UPDATE x_credit_pause SET strikes = ? WHERE id = 1", (9223372036854775807,))
            conn.commit()
        finally:
            conn.close()

        self.at(T0 + 15 * MINUTE)
        at, token = credit.enter()
        self.assertIsNone(at)
        self.assertIsNotNone(token)
        nxt = credit.probed(token, 402)
        self.assertEqual(nxt, T0 + 15 * MINUTE + credit.MAX_WAIT)
        r = _row()
        self.assertIsNotNone(r)
        self.assertLessEqual(r["strikes"], credit._MAX_STRIKES)


if __name__ == "__main__":
    unittest.main()
