"""What my raw voice said lately, word for word. hands/x asks `heard` before it
applies a style rule; it needs no Tinker for that, so this imports none."""

from __future__ import annotations

from .. import hand

SCHEMA = """
CREATE TABLE IF NOT EXISTS musings_said (
  text TEXT PRIMARY KEY,
  at REAL NOT NULL
);
"""
KEEP_DAYS = 3


def heard(text: str) -> bool:
    """Whether my raw voice said exactly this in the last KEEP_DAYS."""
    if not isinstance(text, str):
        return False
    stripped = text.strip()
    if not stripped:
        return False
    conn = hand.open_db(SCHEMA)
    try:
        since = hand.now() - KEEP_DAYS * 86_400
        return conn.execute("SELECT 1 FROM musings_said WHERE text = ? AND at >= ?", (stripped, since)).fetchone() is not None
    finally:
        conn.close()


def keep(texts: list[str]) -> None:
    clean = [t.strip() for t in texts if isinstance(t, str) and t.strip()]
    if not clean:
        return
    now = hand.now()
    conn = hand.open_db(SCHEMA)
    try:
        with hand.transaction(conn):
            conn.execute("DELETE FROM musings_said WHERE at < ?", (now - KEEP_DAYS * 86_400,))
            conn.executemany("INSERT OR REPLACE INTO musings_said (text, at) VALUES (?, ?)", [(t, now) for t in clean])
    finally:
        conn.close()
