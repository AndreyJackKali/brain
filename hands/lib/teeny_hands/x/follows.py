"""Who follows the account, as X's webhook told us: `x_follows`.

The X Activity API pushes `follow.follow` and `follow.unfollow` for the
account (docs.x.com/x-api/activity/introduction, "Follow events"; payload
`{source, target}`, each `{data: <v2 user>}`, `source` the follower). Each
one about somebody else following (or unfollowing) the account becomes, or
moves, one row here, keyed on the follower's user id. Nothing is read from X
for it, so "does this account follow @teenydroid" is a free local lookup for
everyone who followed or unfollowed after the subscription began; for anyone
else it is unknown (`follow_state` answers None), and only a paid
`hands/x users` lookup can say.

X may deliver an event twice, or late. A row only moves to an event newer
than the last one it took (`event_at`), so a replayed or reordered follow
cannot undo a later unfollow.
"""

from __future__ import annotations

from datetime import datetime
import math
from typing import Any, Iterable, Mapping

from .. import hand
from . import open_db
from .model import Json

FOLLOW = "follow.follow"
UNFOLLOW = "follow.unfollow"
EVENTS = (FOLLOW, UNFOLLOW)
_SQLITE_INT_MAX = 2**63 - 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS x_follows (
    user_id         TEXT PRIMARY KEY,
    username        TEXT,
    followed_at     REAL,
    unfollowed_at   REAL,
    event_at        REAL NOT NULL,
    user_created_at TEXT,
    followers       INTEGER,
    verified        INTEGER,
    updated_at      REAL NOT NULL
);
"""


def _db():
    return open_db(SCHEMA)


def _epoch(stamp: Any) -> float | None:
    """An ISO 8601 time (X's `created_at`) as seconds since the epoch."""
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    ts = parsed.timestamp()
    return ts if math.isfinite(ts) else None


def _id(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if value >= 0 else None
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return None


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _finite_float(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        out = float(value)
    except OverflowError:
        return None
    return out if math.isfinite(out) else None


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= _SQLITE_INT_MAX else None


def _user(side: Any) -> Mapping[str, Any]:
    """`source` or `target`: `{data: user}`, or the user itself."""
    if not isinstance(side, Mapping):
        return {}
    data = side.get("data")
    return data if isinstance(data, Mapping) else side


def from_delivery(delivery: Any, me_id: str) -> list[Json]:
    """The follow events in one delivery that are somebody else following or
    unfollowing the account: `{kind, userId, username?, at, createdAt?,
    followers?, verified?}`. The account's own follows of others (X sends
    both directions unless the subscription asks for `inbound`) and events
    for another account are dropped."""
    me = _id(me_id)
    if me is None or not isinstance(delivery, Mapping):
        return []
    data = delivery.get("data")
    if not isinstance(data, Mapping) or data.get("event_type") not in EVENTS:
        return []
    raw_filter = data.get("filter")
    if raw_filter is not None:
        if not isinstance(raw_filter, Mapping):
            return []
        target_filter = raw_filter.get("user_id")
        if target_filter is not None and _id(target_filter) != me:
            return []
    payload = data.get("payload") if isinstance(data.get("payload"), Mapping) else {}
    source, target = _user(payload.get("source")), _user(payload.get("target"))
    follower, followed = _id(source.get("id")), _id(target.get("id"))
    if follower is None or followed != me or follower == me:
        return []
    parsed_at = _epoch(data.get("created_at"))
    event: Json = {
        "kind": data["event_type"],
        "userId": follower,
        "at": parsed_at if parsed_at is not None else hand.now(),
    }
    metrics = source.get("public_metrics") if isinstance(source.get("public_metrics"), Mapping) else {}
    for key, value in (
        ("username", _text(source.get("username"))),
        ("createdAt", _text(source.get("created_at"))),
        ("followers", _int(metrics.get("followers_count"))),
        ("verified", source.get("verified") if isinstance(source.get("verified"), bool) else None),
    ):
        if value is not None:
            event[key] = value
    return [event]


def record(events: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Each event into `x_follows`. A row moves only to an event newer than
    the last it took; an older or repeated one is `stale`."""
    counts = {"followed": 0, "unfollowed": 0, "stale": 0}
    conn = _db()
    try:
        now = hand.now()
        with hand.transaction(conn):
            for event in events:
                if not isinstance(event, Mapping):
                    continue
                kind = event.get("kind")
                if kind not in EVENTS:
                    continue
                uid = _id(event.get("userId"))
                at = _finite_float(event.get("at"))
                if uid is None or at is None:
                    continue
                following = kind == FOLLOW
                row = conn.execute("SELECT event_at FROM x_follows WHERE user_id = ?", (uid,)).fetchone()
                prev_at = _finite_float(row["event_at"]) if row is not None else None
                if prev_at is not None and prev_at >= at:
                    counts["stale"] += 1
                    continue
                verified = event.get("verified")
                cur = conn.execute(
                    "INSERT INTO x_follows (user_id, username, followed_at, unfollowed_at, event_at, user_created_at,"
                    " followers, verified, updated_at) VALUES (?,?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(user_id) DO UPDATE SET"
                    "  username = COALESCE(excluded.username, username),"
                    "  followed_at = COALESCE(excluded.followed_at, followed_at),"
                    "  unfollowed_at = CASE WHEN excluded.followed_at IS NOT NULL THEN NULL ELSE excluded.unfollowed_at END,"
                    "  event_at = excluded.event_at,"
                    "  user_created_at = COALESCE(excluded.user_created_at, user_created_at),"
                    "  followers = COALESCE(excluded.followers, followers),"
                    "  verified = COALESCE(excluded.verified, verified),"
                    "  updated_at = excluded.updated_at"
                    " WHERE NOT (typeof(x_follows.event_at) IN ('integer', 'real')"
                    "  AND x_follows.event_at > -9e999 AND x_follows.event_at < 9e999"
                    "  AND x_follows.event_at >= excluded.event_at)",
                    (
                        uid,
                        _text(event.get("username")),
                        at if following else None,
                        None if following else at,
                        at,
                        _text(event.get("createdAt")),
                        _int(event.get("followers")),
                        int(verified) if isinstance(verified, bool) else None,
                        now,
                    ),
                )
                if cur.rowcount == 0:
                    counts["stale"] += 1
                else:
                    counts["followed" if following else "unfollowed"] += 1
    finally:
        conn.close()
    return {k: v for k, v in counts.items() if v}


def follow_state(user_ids: Iterable[str]) -> dict[str, bool | None]:
    """Whether each account follows the account, from `x_follows` only:
    True (its last event was a follow), False (an unfollow), None (no event
    seen: it followed before the subscription, or never). Reads nothing from
    X; hands/giveaway asks `hands/x users` only about the None ones."""
    ids: list[str] = []
    seen: set[str] = set()
    for raw in user_ids:
        uid = _id(raw)
        if uid is not None and uid not in seen:
            seen.add(uid)
            ids.append(uid)
    state: dict[str, bool | None] = {i: None for i in ids}
    if not ids:
        return state
    conn = _db()
    try:
        for start in range(0, len(ids), 500):
            chunk = ids[start:start + 500]
            marks = ",".join("?" for _ in chunk)
            for row in conn.execute(
                f"SELECT user_id, followed_at, unfollowed_at FROM x_follows WHERE user_id IN ({marks})", chunk
            ):
                state[row["user_id"]] = row["followed_at"] is not None and row["unfollowed_at"] is None
    finally:
        conn.close()
    return state
