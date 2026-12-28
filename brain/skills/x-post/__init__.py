"""Pre-post validator for `brain/skills/x-post` (7-day takedowns, 48h project cadence, and lab-jargon check)."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import io
import json
import math
import os
import re
import sys

MAX_POST_CHARS = 280
MAX_PROJECT_POSTS_IN_48H = 3
PROJECT_WINDOW_SECS = 48 * 3600
SEARCH_LOOKBACK_SECS = 7 * 86400
PROJECT_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_LAB_JARGON_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("auc-score", re.compile(r"\bauc\b\s*[:=]?", re.I)),
    ("loss-metric", re.compile(r"\b(?:val(?:idation)?|train(?:ing)?|eval)\s+loss\b", re.I)),
    ("test-count-report", re.compile(r"\b\d+\s*/\s*\d+\s+tests?\s+pass(?:ed|ing)?\b", re.I)),
    ("meta-post-split", re.compile(r"\bi\s+split\s+my\s+last\s+\d+\s+posts?\b", re.I)),
)

__all__ = [
    "MAX_POST_CHARS",
    "MAX_PROJECT_POSTS_IN_48H",
    "PROJECT_WINDOW_SECS",
    "SEARCH_LOOKBACK_SECS",
    "check_project_cadence",
    "detect_takedown_candidates",
    "main",
    "validate_post_draft",
]


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails."""


class _BoundaryStdout:
    def __init__(self, stream: object) -> None:
        self._stream = stream

    def write(self, data: str) -> int:
        try:
            return self._stream.write(data)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def flush(self) -> None:
        try:
            self._stream.flush()  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


def _has_unsafe_char(value: str, *, allow_newline: bool = False) -> bool:
    for ch in value:
        if allow_newline and ch == "\n":
            continue
        code = ord(ch)
        if (
            code <= 0x1F
            or 0x7F <= code <= 0x9F
            or 0x200B <= code <= 0x200F
            or 0x202A <= code <= 0x202E
            or 0x2060 <= code <= 0x2069
            or code == 0xFEFF
            or 0xD800 <= code <= 0xDFFF
        ):
            return True
    return False


def _parse_timestamp(value: object) -> float:
    if isinstance(value, bool):
        raise ValueError("boolean is not a timestamp")
    if isinstance(value, (int, float)):
        ts = float(value)
        if not math.isfinite(ts) or ts < 0:
            raise ValueError("timestamp must be non-negative finite")
        return ts
    if isinstance(value, str) and value.strip() and not _has_unsafe_char(value):
        raw = value.strip()
        iso = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    raise ValueError(f"invalid timestamp: {value!r}")


def detect_takedown_candidates(
    sent_posts: Sequence[Mapping[str, object]],
    live_posts: Sequence[Mapping[str, object]],
    *,
    now: object,
) -> tuple[str, ...]:
    now_ts = _parse_timestamp(now)
    live_ids = {
        str(item["id"]).strip()
        for item in live_posts
        if isinstance(item, Mapping) and isinstance(item.get("id"), str) and str(item["id"]).strip()
    }
    missing: list[tuple[float, str]] = []
    seen: set[str] = set()
    for item in sent_posts:
        if not isinstance(item, Mapping):
            continue
        raw_id = item.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip() or _has_unsafe_char(raw_id):
            continue
        pid = raw_id.strip()
        if pid in seen or pid in live_ids:
            continue
        seen.add(pid)
        try:
            sent_ts = _parse_timestamp(item.get("at"))
        except ValueError:
            continue
        age = now_ts - sent_ts
        if 0 <= age <= SEARCH_LOOKBACK_SECS:
            missing.append((sent_ts, pid))
    missing.sort(key=lambda pair: (pair[0], pair[1]))
    return tuple(pid for _, pid in missing)


def check_project_cadence(
    recent_posts: Sequence[Mapping[str, object]],
    project: str,
    *,
    candidate_at: object,
) -> dict[str, object]:
    if not isinstance(project, str) or _has_unsafe_char(project):
        raise ValueError("invalid project slug")
    slug = project.strip().lower()
    if not PROJECT_SLUG_RE.fullmatch(slug):
        raise ValueError(f"invalid project slug: {project!r}")
    cand_ts = _parse_timestamp(candidate_at)
    in_window = 0
    for item in recent_posts:
        if not isinstance(item, Mapping):
            continue
        raw_proj = item.get("project")
        if not isinstance(raw_proj, str) or raw_proj.strip().lower() != slug:
            continue
        post_ts = _parse_timestamp(item.get("at"))
        if abs(cand_ts - post_ts) <= PROJECT_WINDOW_SECS:
            in_window += 1
    next_count = in_window + 1
    allowed = next_count <= MAX_PROJECT_POSTS_IN_48H
    return {
        "ok": allowed,
        "project": slug,
        "existing_in_48h": in_window,
        "projected_in_48h": next_count,
    }


def validate_post_draft(text: str) -> dict[str, object]:
    if not isinstance(text, str):
        return {"ok": False, "reasons": ["draft must be a string"]}
    reasons: list[str] = []
    if _has_unsafe_char(text, allow_newline=True):
        reasons.append("draft contains control, bidi, or lone-surrogate characters")
    stripped = text.strip()
    if not stripped:
        reasons.append("draft cannot be empty")
    if len(stripped) > MAX_POST_CHARS:
        reasons.append(f"draft exceeds {MAX_POST_CHARS} characters ({len(stripped)})")
    for label, pat in _LAB_JARGON_PATTERNS:
        if pat.search(stripped):
            reasons.append(f"lab-note anti-pattern refused ({label})")
    return {"ok": len(reasons) == 0, "reasons": reasons}


def _stdout_broken(stream: object) -> bool:
    if stream is None:
        return True
    try:
        if bool(getattr(stream, "closed", False)):
            return True
    except ValueError:
        return True
    if isinstance(stream, io.TextIOWrapper):
        try:
            _ = stream.buffer
        except ValueError:
            return True
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, io.UnsupportedOperation):
        return not callable(getattr(stream, "write", None))
    except (OSError, ValueError):
        return True
    if not isinstance(fd, int) or isinstance(fd, bool) or fd < 0:
        return True
    try:
        os.fstat(fd)
    except OSError:
        return True
    return False


def main(argv: Sequence[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    if isinstance(raw, (str, bytes, bytearray, memoryview, range, Mapping)) or not isinstance(raw, Sequence):
        return 2
    if any(not isinstance(a, str) for a in raw):
        return 2
    if _stdout_broken(sys.stdout):
        return 1
    saved = sys.stdout
    proxy = _BoundaryStdout(saved)
    sys.stdout = proxy  # type: ignore[assignment]
    try:
        if len(raw) == 2 and raw[0] == "--check-draft":
            res = validate_post_draft(raw[1])
            proxy.write(json.dumps(res) + "\n")
            proxy.flush()
            return 0 if res["ok"] else 1
        return 2
    except _StdoutBoundaryError:
        return 1
    finally:
        sys.stdout = saved
