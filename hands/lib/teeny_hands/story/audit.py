"""The audit of the story bible: is every beat told from something real?

The deterministic half, here: every ref a beat cites must resolve, and a
beat on X must name a post the X ledger holds. A ref is a desk source:

  <table>:<key>          a row of one of TABLES (stats: <date>:<source>:<metric>)
  evolve:<id>            an entry of state/evolve/archive.jsonl
  file:<path>            a file inside the checkout
  gh:<owner/repo>#<n>    GitHub; not checked here (no network), listed as `unchecked`

A beat with no ref at all, a ref of no known form, or one that does not
resolve is reported as `unsourced`. Nothing is struck or changed: the
audit reports.

The second half, a model reading each storyline's fields against the
ledgers and striking what it cannot source, comes later (docs/hands.md,
"story audit"). Its seam is `model_check`, which this half does not call
a model through: it answers `None`, and the report says `model_checked`
false.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from .. import hand
from ..lore import events as lore
from . import store

Json = dict[str, Any]

#: A GitHub ref's form: gh:<owner/repo>#<n>, n a positive issue/PR number.
GH_REF = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}/(?!\.{1,2}#)[A-Za-z0-9._-]{1,100}#[1-9][0-9]*")

#: The ledger tables a ref may name, each with the column its key is.
TABLES = {
    "wallet_payments": "id",
    "surplus_runs": "id",
    "people_promises": "id",
    "media_assets": "id",
    "x_mentions": "id",
    "x_posts": "id",
    "stimuli": "id",
    "bounties": "id",
}


def _encodable(text: str) -> bool:
    """Whether TEXT is UTF-8: SQLite cannot bind, nor stdout print, a lone
    surrogate (a JSON "\\ud800", or a bad byte in argv)."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _shown(ref: Any) -> str:
    """REF as the report names it: always a string that prints as valid JSON,
    whatever a damaged row held (NaN, a list, a lone surrogate)."""
    text = ref if isinstance(ref, str) else json.dumps(ref)
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


class Resolver:
    def __init__(self) -> None:
        path = hand.state_dir() / "hands.db"
        self.conn: sqlite3.Connection | None = None
        self.tables: set[str] = set()
        if path.is_file():
            conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
            try:
                self.tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            except BaseException:
                conn.close()
                raise
            self.conn = conn
        self._archive: dict[str, Json] | None = None

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()

    def _row(self, table: str, where: str, params: tuple[Any, ...]) -> bool:
        if self.conn is None or table not in self.tables:
            return False
        if not all(_encodable(param) for param in params):
            return False
        try:
            return self.conn.execute(f"SELECT 1 FROM {table} WHERE {where} LIMIT 1", params).fetchone() is not None
        except sqlite3.DatabaseError:
            return False

    def resolve(self, ref: str) -> str | None:
        """None when REF resolves, "unchecked" when it cannot be checked
        here, else why it does not."""
        if not isinstance(ref, str):
            return "not a source ref"
        kind, sep, key = ref.partition(":")
        if not sep or not key:
            return "not a source ref"
        if kind == "gh":
            return "unchecked" if GH_REF.fullmatch(key) else "a gh ref is gh:<owner/repo>#<n>"
        if kind == "evolve":
            if self._archive is None:
                self._archive = lore.archive()
            return None if key in self._archive else "no such evolve entry"
        if kind == "file":
            if key.startswith(("/", "\\")) or Path(key).is_absolute():
                return "outside the checkout"
            if key.endswith(("/", "\\")):
                return "no such file"
            root = hand.root().resolve()
            try:
                target = (root / key).resolve()
                if not target.is_relative_to(root):
                    return "outside the checkout"
                return None if target.is_file() else "no such file"
            except (OSError, RuntimeError, ValueError):
                return "unreadable file ref"
        if kind == "stats":
            parts = key.split(":")
            if len(parts) != 3 or any(not part for part in parts):
                return "a stats ref is stats:<date>:<source>:<metric>"
            return None if self._row("stats", "date = ? AND source = ? AND metric = ?", tuple(parts)) else "no such stats row"
        if kind in TABLES:
            # An INTEGER id column turns "1.0", " 1" and "1e0" into 1: the
            # key must also be the id as it is written.
            column = TABLES[kind]
            found = self._row(kind, f"{column} = ? AND CAST({column} AS TEXT) = ?", (key, key))
            return None if found else f"no such {kind} row"
        return "not a source ref"


def model_check(storyline: Json, beats: list[Json]) -> Json | None:
    """The seam for the model-checked audit (a second model reads the
    storyline's fields against the ledgers and names what it cannot
    source). Not built yet: no model is called, and None is the answer."""
    return None


def audit(key: str | None = None) -> Json:
    if key is not None and not _encodable(key):
        raise hand.Refused("unknown storyline", storyline=_shown(key))
    conn = store.db()
    resolver: Resolver | None = None
    try:
        resolver = Resolver()
        rows = conn.execute("SELECT * FROM storylines" + (" WHERE key = ?" if key is not None else "") + " ORDER BY created_at, key",
                            (key,) if key is not None else ()).fetchall()
        if key is not None and not rows:
            raise hand.Refused("unknown storyline", storyline=key)
        out, unsourced_total, unchecked = [], 0, []
        model_checked = False
        for row in rows:
            row_key = row["key"]
            shown_key = _shown(row_key)
            told = store.beats(conn, row_key) if isinstance(row_key, str) and _encodable(row_key) else []
            unsourced = []
            refs = 0
            for beat in told:
                if beat["surface"] == "x":
                    post_id = beat.get("post_id")
                    if not isinstance(post_id, str) or not post_id.strip():
                        unsourced.append({"beat_id": beat["id"], "ref": None,
                                          "why": "the post is not in the X ledger"})
                    elif resolver.resolve(f"x_posts:{post_id}") is not None:
                        unsourced.append({"beat_id": beat["id"], "ref": _shown(f"x_posts:{post_id}"),
                                          "why": "the post is not in the X ledger"})
                cited = beat["refs"]
                if not cited:
                    unsourced.append({"beat_id": beat["id"], "ref": None, "why": "the beat cites nothing"})
                    continue
                if not isinstance(cited, list):
                    unsourced.append({"beat_id": beat["id"], "ref": None, "why": "the beat's refs are not a list"})
                    continue
                for ref in cited:
                    refs += 1
                    why = resolver.resolve(ref)
                    if why == "unchecked":
                        unchecked.append({"storyline": shown_key, "beat_id": beat["id"], "ref": _shown(ref)})
                    elif why is not None:
                        unsourced.append({"beat_id": beat["id"], "ref": _shown(ref), "why": why})
            unsourced_total += len(unsourced)
            checked = model_check(dict(row), told)
            if checked is not None:
                model_checked = True
            out.append({"key": shown_key, "status": _shown(row["status"]), "beats": len(told), "refs": refs,
                        "unsourced": unsourced, **({"model": checked} if checked is not None else {})})
        return {"storylines": out, "unsourced": unsourced_total, "unchecked": unchecked, "model_checked": model_checked,
                "clean": unsourced_total == 0}
    finally:
        if resolver is not None:
            resolver.close()
        conn.close()
