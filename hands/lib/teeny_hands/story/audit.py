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
import math
import re
import sqlite3
from pathlib import Path
from typing import Any

from .. import hand
from ..lore import events as lore
from . import store

Json = dict[str, Any]

#: A GitHub ref's form: gh:<owner/repo>#<n>, n a positive issue/PR number.
GH_REF = re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}/"
    r"(?!\.{1,2}#)(?![.][gG][iI][tT]#)[A-Za-z0-9._-]{1,100}(?<![.][gG][iI][tT])#[1-9][0-9]{0,11}"
)
_DRIVE_PREFIX = re.compile(r"\A[A-Za-z]:")
_FORBIDDEN_FILE_ROOTS = frozenset({".git", "secrets"})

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


def _has_control(text: str) -> bool:
    return any(ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F for ch in text)


def _encodable(text: str) -> bool:
    """Whether TEXT is UTF-8: SQLite cannot bind, nor stdout print, a lone
    surrogate (a JSON "\\ud800", or a bad byte in argv)."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _json_fallback(value: Any) -> str:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).decode("utf-8", "backslashreplace")
    return repr(value)


def _shown(ref: Any) -> str:
    """REF as the report names it: always a string that prints as valid JSON,
    whatever a damaged row held (NaN, bytes, a list, a lone surrogate)."""
    if isinstance(ref, str):
        text = ref
    elif isinstance(ref, (bytes, bytearray, memoryview)):
        text = bytes(ref).decode("utf-8", "backslashreplace")
    else:
        try:
            text = json.dumps(ref, default=_json_fallback)
        except (TypeError, ValueError, OverflowError, RecursionError):
            text = repr(ref)
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def _safe_beat_id(value: Any) -> int | str | None:
    if value is None:
        return None
    if not isinstance(value, bool) and isinstance(value, int):
        return value
    if isinstance(value, float) and not math.isfinite(value):
        return _shown(value)
    return _shown(value)


def _load_beats_safe(conn: sqlite3.Connection, key: str) -> list[Json]:
    try:
        loaded = store.beats(conn, key)
        return [
            item if isinstance(item, dict) else {"id": None, "post_id": None, "surface": None, "refs": item}
            for item in loaded
        ]
    except (TypeError, ValueError, OverflowError, OSError, RecursionError, sqlite3.DatabaseError):
        try:
            rows = conn.execute(
                "SELECT id, post_id, surface, refs FROM story_beats WHERE storyline = ? ORDER BY at DESC, id DESC",
                (key,),
            ).fetchall()
        except sqlite3.DatabaseError:
            return []
        out: list[Json] = []
        for row in rows:
            raw_refs = row["refs"]
            if raw_refs is None or raw_refs == "" or raw_refs == b"":
                refs: Any = []
            elif isinstance(raw_refs, (str, bytes, bytearray, memoryview)):
                try:
                    raw_text = raw_refs if isinstance(raw_refs, str) else bytes(raw_refs).decode("utf-8")
                    refs = json.loads(raw_text)
                except (UnicodeDecodeError, ValueError, RecursionError):
                    refs = []
            else:
                refs = raw_refs
            out.append({"id": row["id"], "post_id": row["post_id"], "surface": row["surface"], "refs": refs})
        return out


class Resolver:
    def __init__(self) -> None:
        path = hand.state_dir() / "hands.db"
        self.conn: sqlite3.Connection | None = None
        self.tables: set[str] = set()
        try:
            is_regular = path.is_file()
        except OSError:
            is_regular = False
        if is_regular:
            try:
                conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
            except (OSError, RuntimeError, ValueError, sqlite3.DatabaseError):
                conn = None
            if conn is not None:
                try:
                    self.tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                    self.conn = conn
                except sqlite3.DatabaseError:
                    conn.close()
                except BaseException:
                    conn.close()
                    raise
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
            if _has_control(key) or not _encodable(key):
                return "no such evolve entry"
            if self._archive is None:
                try:
                    archive = lore.archive()
                    self._archive = archive if isinstance(archive, dict) else {}
                except (OSError, ValueError, TypeError, RecursionError):
                    self._archive = {}
            return None if key in self._archive else "no such evolve entry"
        if kind == "file":
            if not _encodable(key) or _has_control(key):
                return "unreadable file ref"
            if key.startswith(("/", "\\")) or _DRIVE_PREFIX.match(key) or Path(key).is_absolute():
                return "outside the checkout"
            if key.endswith(("/", "\\")) or "\\" in key:
                return "no such file"
            raw_parts = [part for part in key.split("/") if part and part != "."]
            if raw_parts and raw_parts[0].lower() in _FORBIDDEN_FILE_ROOTS:
                return "outside the checkout"
            root = hand.root().resolve()
            try:
                target = (root / key).resolve()
                if not target.is_relative_to(root):
                    return "outside the checkout"
                rel_parts = target.relative_to(root).parts
                if rel_parts and rel_parts[0].lower() in _FORBIDDEN_FILE_ROOTS:
                    return "outside the checkout"
                return None if target.is_file() else "no such file"
            except (OSError, RuntimeError, ValueError):
                return "unreadable file ref"
        if kind == "stats":
            parts = key.split(":")
            if len(parts) != 3 or any(not part for part in parts):
                return "a stats ref is stats:<date>:<source>:<metric>"
            if any(_has_control(part) or part != part.strip() for part in parts):
                return "no such stats row"
            found = self._row(
                "stats",
                "date = ? AND source = ? AND metric = ?"
                " AND CAST(date AS TEXT) = ? AND CAST(source AS TEXT) = ? AND CAST(metric AS TEXT) = ?",
                (*parts, *parts),
            )
            return None if found else "no such stats row"
        if kind in TABLES:
            if _has_control(key) or key != key.strip():
                return f"no such {kind} row"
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
    if key is not None and (not isinstance(key, str) or not _encodable(key)):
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
            told = _load_beats_safe(conn, row_key) if isinstance(row_key, str) and _encodable(row_key) else []
            unsourced = []
            refs = 0
            for beat in told:
                beat_id = _safe_beat_id(beat.get("id"))
                if beat.get("surface") == "x":
                    post_id = beat.get("post_id")
                    if (
                        not isinstance(post_id, str)
                        or not post_id.strip()
                        or post_id != post_id.strip()
                        or not _encodable(post_id)
                    ):
                        unsourced.append({"beat_id": beat_id, "ref": None,
                                          "why": "the post is not in the X ledger"})
                    elif resolver.resolve(f"x_posts:{post_id}") is not None:
                        unsourced.append({"beat_id": beat_id, "ref": _shown(f"x_posts:{post_id}"),
                                          "why": "the post is not in the X ledger"})
                cited = beat.get("refs")
                if cited is None or (isinstance(cited, dict) and not cited):
                    unsourced.append({"beat_id": beat_id, "ref": None, "why": "the beat cites nothing"})
                    continue
                if not isinstance(cited, list):
                    unsourced.append({"beat_id": beat_id, "ref": None, "why": "the beat's refs are not a list"})
                    continue
                if not cited:
                    unsourced.append({"beat_id": beat_id, "ref": None, "why": "the beat cites nothing"})
                    continue
                for ref in cited:
                    refs += 1
                    why = resolver.resolve(ref)
                    if why == "unchecked":
                        unchecked.append({"storyline": shown_key, "beat_id": beat_id, "ref": _shown(ref)})
                    elif why is not None:
                        unsourced.append({"beat_id": beat_id, "ref": _shown(ref), "why": why})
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
