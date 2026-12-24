"""Safety, atomicity, and input-validation regression tests for teeny_hands.x.follows."""

from __future__ import annotations

import threading
import unittest

from .support import T0, Scratch
from teeny_hands.x import follows


class FollowsSafetyTest(Scratch):
    def setUp(self) -> None:
        super().setUp()
        self.at(T0)

    def test_from_delivery_rejects_malformed_ids_filter_and_preserves_epoch_zero(self) -> None:
        base_target = {"data": {"id": "1000", "username": "tinyterminal_"}}
        # Blank or non-scalar me_id / follower / non-mapping filter must be dropped.
        for bad_me in ("", "   ", True, None):
            ev = {
                "data": {
                    "event_type": follows.FOLLOW,
                    "payload": {"source": {"data": {"id": "7"}}, "target": base_target},
                }
            }
            self.assertEqual(follows.from_delivery(ev, bad_me), [])  # type: ignore[arg-type]

        for bad_follower in (True, False, "", "   ", {"nested": 1}, -5):
            ev = {
                "data": {
                    "event_type": follows.FOLLOW,
                    "payload": {"source": {"data": {"id": bad_follower}}, "target": base_target},
                }
            }
            self.assertEqual(follows.from_delivery(ev, "1000"), [])

        bad_filter = {
            "data": {
                "event_type": follows.FOLLOW,
                "filter": "not-a-mapping",
                "payload": {"source": {"data": {"id": "7"}}, "target": base_target},
            }
        }
        self.assertEqual(follows.from_delivery(bad_filter, "1000"), [])

        # Epoch 0.0 is valid (not falsy) and malformed optional fields are omitted safely.
        epoch_zero = {
            "data": {
                "event_type": follows.FOLLOW,
                "created_at": "1970-01-01T00:00:00Z",
                "filter": {"user_id": "1000"},
                "payload": {
                    "source": {
                        "data": {
                            "id": " 42 ",
                            "username": {"bad": 1},
                            "created_at": 123,
                            "verified": "yes",
                            "public_metrics": {"followers_count": 2**63},
                        }
                    },
                    "target": base_target,
                },
            }
        }
        got = follows.from_delivery(epoch_zero, "1000")
        self.assertEqual(got, [{"kind": follows.FOLLOW, "userId": "42", "at": 0.0}])

    def test_record_ignores_invalid_kinds_non_finite_timestamps_and_overflow_followers(self) -> None:
        out = follows.record([
            "not-a-mapping",  # type: ignore[list-item]
            {"kind": "follow.unknown", "userId": "7", "at": T0},
            {"kind": follows.FOLLOW, "userId": "", "at": T0},
            {"kind": follows.FOLLOW, "userId": True, "at": T0},
            {"kind": follows.FOLLOW, "userId": "7", "at": float("nan")},
            {"kind": follows.FOLLOW, "userId": "7", "at": float("inf")},
            {"kind": follows.FOLLOW, "userId": "7", "at": 10**400},
            {"kind": follows.FOLLOW, "userId": "7", "at": True},
            {
                "kind": follows.FOLLOW,
                "userId": "7",
                "at": T0,
                "username": "fren",
                "followers": 2**63,
                "verified": "not-a-bool",
            },
            # Ensure a subsequent huge integer timestamp does not roll back earlier valid writes in the batch.
            {"kind": follows.FOLLOW, "userId": "8", "at": 10**400},
        ])
        self.assertEqual(out, {"followed": 1})
        self.assertEqual(follows.follow_state(["7", True, "7", ""]), {"7": True})  # type: ignore[list-item]
        conn = follows._db()
        try:
            row = conn.execute("SELECT followers, verified FROM x_follows WHERE user_id = '7'").fetchone()
            self.assertIsNone(row["followers"])
            self.assertIsNone(row["verified"])
        finally:
            conn.close()

    def test_record_recovers_from_corrupt_text_and_infinite_event_at_rows(self) -> None:
        conn = follows._db()
        try:
            conn.execute(
                "INSERT INTO x_follows (user_id, followed_at, unfollowed_at, event_at, updated_at)"
                " VALUES ('7', ?, NULL, 'corrupt', ?), ('8', ?, NULL, 9e999, ?)",
                (T0, T0, T0, T0),
            )
        finally:
            conn.close()

        out = follows.record([
            {"kind": follows.UNFOLLOW, "userId": "7", "at": T0 + 10},
            {"kind": follows.UNFOLLOW, "userId": "8", "at": T0 + 10},
        ])
        self.assertEqual(out, {"unfollowed": 2})
        self.assertEqual(follows.follow_state(["7", "8"]), {"7": False, "8": False})

    def test_concurrent_record_never_lets_older_follow_overwrite_newer_unfollow(self) -> None:
        follows.record([{"kind": follows.FOLLOW, "userId": "7", "at": T0}])
        barrier = threading.Barrier(2)
        errors: list[BaseException] = []

        def worker(event: dict) -> None:
            try:
                barrier.wait(timeout=5)
                follows.record([event])
            except BaseException as exc:  # pragma: no cover
                errors.append(exc)

        t1 = threading.Thread(target=worker, args=({"kind": follows.UNFOLLOW, "userId": "7", "at": T0 + 100},))
        t2 = threading.Thread(target=worker, args=({"kind": follows.FOLLOW, "userId": "7", "at": T0 + 50},))
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)
        self.assertFalse(t1.is_alive())
        self.assertFalse(t2.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(follows.follow_state(["7"]), {"7": False})


if __name__ == "__main__":
    unittest.main()
