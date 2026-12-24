"""The one inbox Teeny's mind reads (docs/architecture.md, "One mind").

Every surface writes what happened here instead of each running its own
scoped, amnesiac drafting turn: a mention on X, a comment on one of Teeny's
Moltbook posts, a GitHub comment, mail, a builder or operator report, a
playbook's nudge, what a hand did with Teeny's last answer, a follow-up
Teeny set itself, and the health check's alarm (bin/health). `bin/tick`
drains a batch into the `teeny:mind` thread, so one conversation sees all
of it in order.

A stimulus is unique on (surface, kind, ref): adding the same event twice is
a no-op, so a surface can re-scan freely.

  pending  waiting for a tick
  taken    in a tick's batch (`tick` names it); put back by `release` when
           the tick fails, or by the next `take` once it has been out an hour
  done     the tick that read it settled
  filed    for another reader, never the mind's: a pitch the mind filed for
           the studio (surface `studio`, read by hands/story desk as `ideas`)

Follow-ups are Teeny's own reminders ("check whether ana's cli shipped"),
kept in `follow_ups` until they come due, then raised as a `self`
stimulus. One may carry a `ref`, the thing it is about (an X post, a
Moltbook comment, a mail, `chat:message` on Telegram, `owner/repo#n`):

  pending   waiting to come due
  raised    came due and went into the inbox
  dropped   the mind cleared it (drop_follow_up)
  resolved  the thing it was about was answered first (resolve)

Text is stored capped and never trusted: it is what strangers wrote, read
by a turn that has no acting tools.
"""

from __future__ import annotations

import json
import math
import secrets
from typing import Any, Iterable, Mapping

from . import hand

SURFACES = ("x", "moltbook", "reddit", "gh", "mail", "telegram", "builder", "operator", "nudge", "hand", "self", "world", "health", "wallet", "hn", "host", "studio", "rent")
#: `filed`: a stimulus for another reader than the mind (FILED_SURFACES),
#: never taken into a batch.
STATUSES = ("pending", "taken", "done", "filed")
FOLLOW_UP_STATUSES = ("pending", "raised", "dropped", "resolved")
#: Surfaces the mind writes and something else reads: `studio`, the pitches
#: the mind files for the studio's desk (hands/story desk, `ideas`). They are
#: filed, not pending, so the mind never gets its own pitch back.
FILED_SURFACES = ("studio",)
#: One stimulus's text, beyond which it is cut.
MAX_TEXT_CHARS = 4000
#: A nudge's text: a habit's prompt and what its playbook's inputs read
#: (bin/act), which is cut mid-JSON at the length above.
NUDGE_TEXT_CHARS = 16000
#: A batch out this long belonged to a tick that died.
TAKEN_TIMEOUT_SECS = 3600
#: How far ahead a follow-up may be set.
MAX_FOLLOW_UP_SECS = 90 * 86400
#: Surfaces a follow-up's ref may be prefixed with ("x:111" is "111").
_REF_SURFACES = ("x", "moltbook", "reddit", "mail", "telegram", "gh", "hn")

SCHEMA = """
CREATE TABLE IF NOT EXISTS stimuli (
    id         TEXT PRIMARY KEY,
    surface    TEXT NOT NULL,
    kind       TEXT NOT NULL,
    ref        TEXT NOT NULL,
    who        TEXT,
    text       TEXT NOT NULL,
    payload    TEXT NOT NULL DEFAULT '{}',
    at         REAL NOT NULL,
    status     TEXT NOT NULL,
    tick       TEXT,
    taken_at   REAL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS stimuli_status ON stimuli (status, at);
CREATE TABLE IF NOT EXISTS follow_ups (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    due_at     REAL NOT NULL,
    about      TEXT NOT NULL,
    ref        TEXT,
    status     TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS follow_ups_due ON follow_ups (status, due_at);
CREATE TABLE IF NOT EXISTS mind_notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    note       TEXT NOT NULL,
    who        TEXT,
    tick       TEXT,
    at         REAL NOT NULL
);
"""

Json = dict[str, Any]


def db():
    return hand.open_db(SCHEMA)


def to_mind() -> bool:
    """Whether surfaces feed this inbox (TEENY_INBOX=mind, the default) or
    the core's inbound queue and its per-surface agents (TEENY_INBOX=core,
    the old path, kept while the mind is new)."""
    return (hand.setting("TEENY_INBOX", "mind") or "mind").strip().lower() != "core"


def _clip(text: str, limit: int = MAX_TEXT_CHARS) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rstrip() + " [...cut]"


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise hand.HandError(f"{label} must be a finite number")
    num = float(value)
    if not math.isfinite(num):
        raise hand.HandError(f"{label} must be a finite number")
    return num


def _positive_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise hand.HandError(f"{label} must be a positive integer")
    return value


def _serialize_payload(payload: Mapping[str, Any] | None) -> str:
    if payload is None:
        return "{}"
    if not isinstance(payload, Mapping):
        raise hand.HandError("payload must be a mapping")
    try:
        return json.dumps(dict(payload), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise hand.HandError(f"payload is not valid JSON: {exc}") from None


def _parse_finite_json_float(token: str) -> float:
    num = float(token)
    if not math.isfinite(num):
        raise ValueError(f"non-finite JSON float: {token}")
    return num


def _row(row) -> Json:
    out = {k: row[k] for k in ("id", "surface", "kind", "ref", "who", "text", "at")}
    raw = row["payload"]
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(
                raw,
                parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)),
                parse_float=_parse_finite_json_float,
            )
            out["payload"] = parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            out["payload"] = {}
    else:
        out["payload"] = {}
    return out


def _event_id(surface: str, kind: str, ref: str) -> str:
    return f"{surface}:{kind.strip()}:{ref.strip()}"


def add(surface: str, kind: str, ref: str, text: str, who: str | None = None,
        payload: Mapping[str, Any] | None = None, at: float | None = None) -> bool:
    """Adds one event; False when it was already there."""
    if surface not in SURFACES:
        raise hand.HandError(f"surface is one of {', '.join(SURFACES)}")
    for name, value in (("kind", kind), ("ref", ref)):
        if not isinstance(value, str) or not value.strip():
            raise hand.HandError(f"a stimulus needs a {name}")
    if not isinstance(text, str) or not text.strip():
        raise hand.HandError("a stimulus needs text")
    if who is not None and not isinstance(who, str):
        raise hand.HandError("who must be a string")
    now = hand.now()
    when = _finite_number(at, "at") if at is not None else now
    clean_kind = kind.strip()
    clean_ref = ref.strip()
    serialized = _serialize_payload(payload)
    conn = db()
    try:
        with hand.transaction(conn):
            exists = conn.execute(
                "SELECT 1 FROM stimuli WHERE id = ? OR (surface = ? AND kind = ? AND ref = ?) LIMIT 1",
                (_event_id(surface, clean_kind, clean_ref), surface, clean_kind, clean_ref),
            ).fetchone()
            if exists is not None:
                return False
            cur = conn.execute(
                "INSERT OR IGNORE INTO stimuli (id, surface, kind, ref, who, text, payload, at, status, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?, ?)",
                (_event_id(surface, clean_kind, clean_ref), surface, clean_kind, clean_ref, who,
                 _clip(text, NUDGE_TEXT_CHARS if surface == "nudge" else MAX_TEXT_CHARS),
                 serialized, when,
                 "filed" if surface in FILED_SURFACES else "pending", now),
            )
        return cur.rowcount == 1
    finally:
        conn.close()


def has(surface: str, kind: str, ref: str) -> bool:
    """Whether the inbox already holds this event, whatever its status: a
    caller that pays to screen an event (hands/hn) asks first."""
    if not isinstance(surface, str) or not isinstance(kind, str) or not isinstance(ref, str):
        return False
    clean_kind, clean_ref = kind.strip(), ref.strip()
    conn = db()
    try:
        row = conn.execute(
            "SELECT 1 FROM stimuli WHERE id = ? OR (surface = ? AND kind = ? AND ref = ?) LIMIT 1",
            (_event_id(surface, clean_kind, clean_ref), surface, clean_kind, clean_ref),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def again(surface: str, kind: str, ref: str, payload: Mapping[str, Any]) -> bool:
    """Puts a settled stimulus back to pending, in its old place (its `at`),
    with new details: something a beat read and left that is still owed
    (a comment on Teeny's own Moltbook post, moltbook/owed.py). False when
    it is not there or not settled (pending or taken already)."""
    if surface not in SURFACES or not isinstance(kind, str) or not kind.strip() or not isinstance(ref, str) or not ref.strip():
        return False
    clean_kind, clean_ref = kind.strip(), ref.strip()
    serialized = _serialize_payload(payload)
    now = hand.now()
    conn = db()
    try:
        with hand.transaction(conn):
            cur = conn.execute(
                "UPDATE stimuli SET status = 'pending', tick = NULL, taken_at = NULL, payload = ?, updated_at = ?"
                " WHERE (id = ? OR (surface = ? AND kind = ? AND ref = ?)) AND status = 'done'",
                (serialized, now, _event_id(surface, clean_kind, clean_ref), surface, clean_kind, clean_ref),
            )
        return cur.rowcount >= 1
    finally:
        conn.close()


#: Taken ahead of anything older (FIRST): what a hand did with the mind's
#: last answer. Live, 2026-11-19, comments owed since the day before, offered
#: again in their old place, filled every batch of 25, and the eight refusals
#: of the beat that answered them never reached the next, which took them as
#: sent.
FIRST = ("hand",)


#: What the mind's 15-minute heartbeat answers itself (docs/mind.md, "The beat"):
#: X mentions and mail. While it does, the tick leaves them pending in their
#: place and never offers them to the tick's model, so nothing is answered twice.
DRAINED = (("x", "mention"), ("mail", "message"))


def heartbeat_drains() -> bool:
    """Whether the mind's heartbeat drains the inbox (`DRAINED`), so the tick
    leaves those kinds alone. Missing TEENY_HEARTBEAT_DRAIN means yes; `0` in
    secrets/teeny.env (the environment cannot set it) gives them back to the
    tick. Only while the mind is on (MIND=1): with no mind awake, the tick
    keeps answering."""
    return hand.flag("TEENY_HEARTBEAT_DRAIN", True) and hand.flag("MIND", False)


def x_replies() -> bool:
    """Whether X mentions are answered by bin/x-replies, one OpenClaw session
    per conversation (bin/lib/x_replies.py), and by nothing else. On unless
    secrets/teeny.env says X_REPLIES=0 (the environment cannot set it)."""
    return hand.flag("X_REPLIES", True)


def drained() -> tuple[tuple[str, str], ...]:
    """The (surface, kind) pairs the tick must leave alone now: what the mind's
    heartbeat answers, and X mentions whenever bin/x-replies answers them."""
    left = DRAINED if heartbeat_drains() else ()
    if x_replies() and ("x", "mention") not in left:
        left = (*left, ("x", "mention"))
    return left


def close(surface: str, ref: str) -> int:
    """The heartbeat dealt with this one (answered, or not worth an answer):
    its pending row is done, so it is never offered again."""
    if surface not in SURFACES:
        raise hand.HandError(f"surface is one of {', '.join(SURFACES)}")
    if not isinstance(ref, str) or not ref.strip():
        raise hand.HandError("close needs a ref")
    now = hand.now()
    conn = db()
    try:
        with hand.transaction(conn):
            cur = conn.execute(
                "UPDATE stimuli SET status = 'done', updated_at = ? WHERE status = 'pending' AND surface = ? AND ref = ?",
                (now, surface, ref.strip()),
            )
        return cur.rowcount
    finally:
        conn.close()


def take(max_items: int = 20, max_chars: int = 30_000, leave: Iterable[tuple[str, str]] = ()) -> Json:
    """The oldest pending stimuli, up to `max_items` and about `max_chars` of
    text (always at least one), marked taken under a new tick id. The
    surfaces in FIRST come before the rest. Those of a (surface, kind) in
    `leave` stay pending in their place, for a later take."""
    max_items = _positive_int(max_items, "max_items")
    max_chars = _positive_int(max_chars, "max_chars")
    left = {(str(s), str(k)) for s, k in leave}
    now = hand.now()
    tick = secrets.token_hex(6)
    conn = db()
    try:
        with hand.transaction(conn):
            conn.execute(
                "UPDATE stimuli SET status = 'pending', tick = NULL, taken_at = NULL, updated_at = ?"
                " WHERE status = 'taken' AND taken_at < ?",
                (now, now - TAKEN_TIMEOUT_SECS),
            )
            rows = conn.execute(
                f"SELECT * FROM stimuli WHERE status = 'pending' ORDER BY surface IN ({','.join('?' * len(FIRST))}) DESC,"
                " at, rowid", FIRST,
            ).fetchall()
            rows = [r for r in rows if (r["surface"], r["kind"]) not in left][:max_items]
            picked, used = [], 0
            for row in rows:
                size = len(row["text"])
                if picked and used + size > max_chars:
                    break
                picked.append(row)
                used += size
            conn.executemany(
                "UPDATE stimuli SET status = 'taken', tick = ?, taken_at = ?, updated_at = ? WHERE id = ?",
                [(tick, now, now, row["id"]) for row in picked],
            )
        return {"tick": tick if picked else None, "stimuli": [_row(r) for r in picked]}
    finally:
        conn.close()


def _finish(tick: str, status: str) -> int:
    if not isinstance(tick, str) or not tick.strip():
        raise hand.HandError("needs a tick id")
    now = hand.now()
    conn = db()
    try:
        with hand.transaction(conn):
            if status == "done":
                cur = conn.execute(
                    "UPDATE stimuli SET status = 'done', updated_at = ? WHERE status = 'taken' AND tick = ?", (now, tick)
                )
            else:
                cur = conn.execute(
                    "UPDATE stimuli SET status = 'pending', tick = NULL, taken_at = NULL, updated_at = ?"
                    " WHERE status = 'taken' AND tick = ?",
                    (now, tick),
                )
        return cur.rowcount
    finally:
        conn.close()


def settle(tick: str) -> int:
    """The tick read its batch: done for good."""
    return _finish(tick, "done")


def release(tick: str) -> int:
    """The tick failed: its batch goes back to pending, in its old place."""
    return _finish(tick, "pending")


def pending(max_items: int = 200, leave: Iterable[tuple[str, str]] = ()) -> list[Json]:
    """What is waiting, oldest first, without taking it. Those of a
    (surface, kind) in `leave` are not counted, so a long queue the heartbeat
    drains never crowds out the rest."""
    max_items = _positive_int(max_items, "max_items")
    left = [(str(a), str(b)) for a, b in leave]
    clause = "".join(" AND NOT (surface = ? AND kind = ?)" for _ in left)
    conn = db()
    try:
        rows = conn.execute(
            f"SELECT * FROM stimuli WHERE status = 'pending'{clause} ORDER BY at, rowid LIMIT ?",
            (*[v for pair in left for v in pair], max_items),
        ).fetchall()
        return [_row(r) for r in rows]
    finally:
        conn.close()


def counts() -> dict[str, int]:
    conn = db()
    try:
        got = dict(conn.execute("SELECT status, COUNT(*) FROM stimuli GROUP BY status").fetchall())
        return {s: int(got.get(s, 0)) for s in STATUSES}
    finally:
        conn.close()


def recent(max_items: int = 50, chars: int | None = None) -> Json:
    """The newest stimuli, any status. With `chars`, each text is cut to
    that length and the payload left out: small enough to be a playbook's
    input (bin/act cuts an input at 20 000 characters, mid-JSON)."""
    max_items = _positive_int(max_items, "max_items")
    if chars is not None:
        chars = _positive_int(chars, "chars")
    conn = db()
    try:
        rows = conn.execute("SELECT * FROM stimuli ORDER BY at DESC, rowid DESC LIMIT ?", (max_items,)).fetchall()
        out = [{**_row(r), "status": r["status"]} for r in rows]
    finally:
        conn.close()
    if chars is not None:
        for item in out:
            item.pop("payload", None)
            item["text"] = item["text"][:chars]
    return {"stimuli": out}


# --- follow-ups -------------------------------------------------------------------------


def bare_ref(ref: str) -> str:
    """A ref as the thing itself: trimmed, any `surface:` prefix gone, so
    "x:111" and "111" are the same post."""
    ref = ref.strip()
    head, sep, rest = ref.partition(":")
    return rest.strip() if sep and head.strip().lower() in _REF_SURFACES and rest.strip() else ref


def follow_up(due_at: float, about: str, ref: str | None = None) -> Json:
    """Teeny's own reminder, raised as a stimulus once `due_at` passes."""
    now = hand.now()
    if not isinstance(about, str) or not about.strip():
        raise hand.HandError("a follow-up needs `about`")
    if isinstance(due_at, bool) or not isinstance(due_at, (int, float)) or not math.isfinite(float(due_at)) or float(due_at) <= now:
        raise hand.HandError("a follow-up is due in the future")
    due = float(due_at)
    if due - now > MAX_FOLLOW_UP_SECS:
        raise hand.HandError(f"a follow-up is due within {MAX_FOLLOW_UP_SECS // 86400} days")
    ref = ref.strip() if isinstance(ref, str) and ref.strip() else None
    conn = db()
    try:
        with hand.transaction(conn):
            cur = conn.execute(
                "INSERT INTO follow_ups (due_at, about, ref, status, created_at) VALUES (?,?,?, 'pending', ?)",
                (due, _clip(about), ref, now),
            )
        out: Json = {"id": cur.lastrowid, "due_at": due, "about": about.strip()}
    finally:
        conn.close()
    if ref:
        out["ref"] = ref
    return out


def raise_due() -> int:
    """Every follow-up now due becomes a `self` stimulus, once."""
    now = hand.now()
    conn = db()
    try:
        with hand.transaction(conn):
            due = conn.execute(
                "SELECT * FROM follow_ups WHERE status = 'pending' AND due_at <= ? ORDER BY due_at", (now,)
            ).fetchall()
            for row in due:
                conn.execute(
                    "INSERT OR IGNORE INTO stimuli (id, surface, kind, ref, who, text, payload, at, status, updated_at)"
                    " VALUES (?, 'self', 'follow_up', ?, NULL, ?, ?, ?, 'pending', ?)",
                    (f"self:follow_up:{row['id']}", str(row["id"]),
                     f"you said you would come back to this: {row['about']}",
                     json.dumps({"ref": row["ref"], "set_at": row["created_at"]}, allow_nan=False), row["due_at"], now),
                )
                conn.execute("UPDATE follow_ups SET status = 'raised' WHERE id = ?", (row["id"],))
        return len(due)
    finally:
        conn.close()


def _waiting_on(conn, refs: Iterable[str]) -> list:
    wanted = {bare_ref(r) for r in refs if isinstance(r, str) and r.strip()}
    if not wanted:
        return []
    rows = conn.execute("SELECT id, about, ref FROM follow_ups WHERE status = 'pending' AND ref IS NOT NULL").fetchall()
    return [r for r in rows if isinstance(r["ref"], str) and bare_ref(r["ref"]) in wanted]


def _close(conn, rows: list, status: str) -> None:
    conn.executemany("UPDATE follow_ups SET status = ? WHERE id = ? AND status = 'pending'",
                     [(status, r["id"]) for r in rows])


def drop_follow_up(id: int | None = None, ref: str | None = None) -> list[int]:
    """Clears waiting follow-ups, by id or by ref, so they never come due.
    The ids dropped; none when nothing by that id or ref is still waiting."""
    if id is not None and (isinstance(id, bool) or not isinstance(id, int) or id < 1):
        raise hand.HandError("id must be a positive integer")
    if id is None and not (isinstance(ref, str) and ref.strip()):
        raise hand.HandError("dropping a follow-up needs its id or ref")
    conn = db()
    try:
        with hand.transaction(conn):
            if id is not None:
                rows = conn.execute("SELECT id FROM follow_ups WHERE id = ? AND status = 'pending'", (id,)).fetchall()
            else:
                rows = _waiting_on(conn, [ref])
            _close(conn, rows, "dropped")
        return [r["id"] for r in rows]
    finally:
        conn.close()


def resolve(refs: Iterable[str], keep: Iterable[int] = ()) -> list[Json]:
    """The thing these refs name was just answered: every waiting follow-up
    about it is resolved and never comes due, except the ids in `keep`."""
    spare = {k for k in keep if isinstance(k, int) and not isinstance(k, bool)}
    conn = db()
    try:
        with hand.transaction(conn):
            rows = [r for r in _waiting_on(conn, refs) if r["id"] not in spare]
            _close(conn, rows, "resolved")
        return [{"id": r["id"], "about": r["about"], "ref": r["ref"]} for r in rows]
    finally:
        conn.close()


def follow_ups(status: str = "pending") -> Json:
    if status not in FOLLOW_UP_STATUSES:
        raise hand.HandError(f"status is one of {', '.join(FOLLOW_UP_STATUSES)}")
    conn = db()
    try:
        rows = conn.execute(
            "SELECT id, due_at, about, ref, status FROM follow_ups WHERE status = ? ORDER BY due_at", (status,)
        ).fetchall()
        return {"follow_ups": [dict(r) for r in rows]}
    finally:
        conn.close()


# --- notes ------------------------------------------------------------------------------


def note(text: str, who: str | None = None, tick: str | None = None) -> Json:
    """Something Teeny chose to remember. The nightly reflection folds the
    day's notes into MEMORY.md; recall keeps them after that."""
    if not isinstance(text, str) or not text.strip():
        raise hand.HandError("a note needs text")
    if who is not None and not isinstance(who, str):
        raise hand.HandError("who must be a string")
    if tick is not None and not isinstance(tick, str):
        raise hand.HandError("tick must be a string")
    conn = db()
    try:
        with hand.transaction(conn):
            cur = conn.execute(
                "INSERT INTO mind_notes (note, who, tick, at) VALUES (?,?,?,?)", (_clip(text), who, tick, hand.now())
            )
        return {"id": cur.lastrowid}
    finally:
        conn.close()


def notes(since: float = 0.0, who: str | None = None, max_items: int = 200) -> Json:
    since = _finite_number(since, "since")
    max_items = _positive_int(max_items, "max_items")
    conn = db()
    try:
        if who:
            rows = conn.execute(
                "SELECT id, note, who, at FROM mind_notes WHERE at >= ? AND who = ? COLLATE NOCASE ORDER BY at LIMIT ?",
                (since, who, max_items),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, note, who, at FROM mind_notes WHERE at >= ? ORDER BY at LIMIT ?", (since, max_items)
            ).fetchall()
        return {"notes": [dict(r) for r in rows]}
    finally:
        conn.close()
