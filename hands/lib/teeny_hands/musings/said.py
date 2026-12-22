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
    conn = hand.open_db(SCHEMA)
    try:
        since = hand.now() - KEEP_DAYS * 86_400
        return conn.execute("SELECT 1 FROM musings_said WHERE text = ? AND at >= ?", (text.strip(), since)).fetchone() is not None
    finally:
        conn.close()


def keep(texts: list[str]) -> None:
    conn = hand.open_db(SCHEMA)
    try:
        with hand.transaction(conn):
            conn.execute("DELETE FROM musings_said WHERE at < ?", (hand.now() - KEEP_DAYS * 86_400,))
            conn.executemany("INSERT OR REPLACE INTO musings_said (text, at) VALUES (?, ?)", [(t.strip(), hand.now()) for t in texts])
    finally:
        conn.close()
