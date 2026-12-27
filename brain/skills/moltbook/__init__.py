"""UUID target validator, self-reply guard, and dispatch checker for Moltbook (brain/skills/moltbook/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Collection, Mapping, Sequence
import datetime as dt
import json
from pathlib import Path
import re
import sys
from typing import Any

MAX_DISPATCH_TTL_SECS = 7 * 86400
MAX_PENDING_DISPATCHES = 10
DISPATCH_STATES = frozenset({"sent", "answered", "expired", "refused", "held", "pending"})

_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_ISO_UTC_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(Z|[+-]\d{2}:\d{2})$"
)
_TOKEN_TALK_RE = re.compile(r"(?:\$[A-Za-z][A-Za-z0-9]{1,15}\b|\bmarket\s+cap\b|\bbuy\s+tiny\b)", re.IGNORECASE)

def _has_unsafe_char(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        if (
            (code <= 0x1F and ch not in ("\n", "\t"))
            or 0x7F <= code <= 0x9F
            or 0x200B <= code <= 0x200F
            or 0x202A <= code <= 0x202E
            or 0x2060 <= code <= 0x2069
            or code == 0xFEFF
            or 0xD800 <= code <= 0xDFFF
        ):
            return True
    return False


def _write_stdout(payload: str) -> bool:
    out = sys.stdout
    if out is None:
        return False
    try:
        if getattr(out, "closed", False):
            return False
        out.write(payload + "\n")
        out.flush()
    except (BrokenPipeError, OSError, ValueError):
        return False
    return True


def is_full_moltbook_uuid(value: Any) -> bool:
    """True only for a full 36-char hyphenated UUID copied verbatim from a listing."""
    return isinstance(value, str) and len(value) == 36 and _UUID_RE.fullmatch(value) is not None


def _parse_utc(raw: Any) -> dt.datetime:
    if not isinstance(raw, str) or raw != raw.strip() or _has_unsafe_char(raw):
        raise ValueError("invalid ISO timestamp")
    m = _ISO_UTC_RE.fullmatch(raw)
    if m is None:
        raise ValueError(f"invalid ISO timestamp: {raw!r}")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    h, mi, s = int(m.group(4)), int(m.group(5)), int(m.group(6) or "0")
    micro = int((m.group(7) or "0").ljust(6, "0"))
    tz_raw = m.group(8)
    tz = (
        dt.timezone.utc
        if tz_raw == "Z"
        else dt.timezone((1 if tz_raw[0] == "+" else -1) * dt.timedelta(hours=int(tz_raw[1:3]), minutes=int(tz_raw[4:6])))
    )
    return dt.datetime(y, mo, d, h, mi, s, micro, tzinfo=tz).astimezone(dt.timezone.utc)


def validate_moltbook_dispatch(
    payload: Any,
    *,
    now_iso: str,
    own_post_ids: Collection[str] = (),
    own_comment_ids: Collection[str] = (),
    pending_count: int = 0,
) -> dict[str, Any]:
    """Validate a dispatch_moltbook action payload against Moltbook room and target rules."""
    if not isinstance(payload, Mapping):
        return {"ok": False, "reasons": ["dispatch payload must be a JSON object"]}
    reasons: list[str] = []
    if payload.get("do") != "dispatch_moltbook":
        reasons.append("do must equal 'dispatch_moltbook'")
    if pending_count >= MAX_PENDING_DISPATCHES:
        reasons.append(f"at most {MAX_PENDING_DISPATCHES} pending dispatches allowed")

    body = payload.get("body")
    if not isinstance(body, str) or not body.strip() or _has_unsafe_char(body):
        reasons.append("body must be clean non-empty text")
    elif _TOKEN_TALK_RE.search(body):
        reasons.append("Moltbook forbids token talk in post or comment bodies")

    why = payload.get("why")
    if not isinstance(why, str) or not why.strip() or _has_unsafe_char(why):
        reasons.append("why must be clean non-empty text")

    is_comment = "post_id" in payload or "parent_id" in payload
    if is_comment:
        post_id = payload.get("post_id")
        parent_id = payload.get("parent_id")
        if not is_full_moltbook_uuid(post_id):
            reasons.append("post_id must be a full 36-char UUID")
        elif post_id in own_post_ids:
            reasons.append("never point a comment at your own post")
        if parent_id is not None:
            if not is_full_moltbook_uuid(parent_id):
                reasons.append("parent_id must be a full 36-char UUID")
            elif parent_id in own_comment_ids:
                reasons.append("never set parent_id to your own comment")
    else:
        for field in ("title", "submolt"):
            val = payload.get(field)
            if not isinstance(val, str) or not val.strip() or _has_unsafe_char(val):
                reasons.append(f"{field} must be clean non-empty text for a post dispatch")
            elif field == "title" and _TOKEN_TALK_RE.search(val):
                reasons.append("Moltbook forbids token talk in post titles")

    try:
        now_dt = _parse_utc(now_iso)
        exp_dt = _parse_utc(payload.get("expires_at"))
        delta = (exp_dt - now_dt).total_seconds()
        if delta <= 0:
            reasons.append("expires_at must be strictly after now")
        elif delta > MAX_DISPATCH_TTL_SECS:
            reasons.append("expires_at must be at most 7 days out")
    except ValueError as exc:
        reasons.append(str(exc))

    return {"ok": len(reasons) == 0, "reasons": reasons}


def main(argv: Sequence[str] | None = None) -> int:
    if argv is not None and (
        isinstance(argv, (str, bytes, bytearray))
        or not isinstance(argv, Sequence)
        or not all(isinstance(a, str) for a in argv)
    ):
        return 2
    parser = argparse.ArgumentParser(prog="moltbook-skill")
    parser.add_argument("--validate-dispatch", required=True, help="path to dispatch JSON")
    parser.add_argument("--now", required=True, help="current ISO-8601 UTC timestamp")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        payload = json.loads(Path(args.validate_dispatch).read_text(encoding="utf-8"))
        verdict = validate_moltbook_dispatch(payload, now_iso=args.now)
    except (OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        verdict = {"ok": False, "reasons": [str(exc)]}
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
