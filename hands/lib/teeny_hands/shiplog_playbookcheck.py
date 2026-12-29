"""Preflight validator for brain/playbooks/shiplog.md drafts, anchors, and grounded numbers."""

from __future__ import annotations

import re
from typing import Any

MAX_SHIPLOG_CHARS = 260
MAX_MOVED_STATS = 2

_HASHTAG_RE = re.compile(r"(?:^|\s)#[A-Za-z_][A-Za-z0-9_]*")
_PR_LEAK_RE = re.compile(r"(?:\bpr\s*#?\d+\b|(?:^|\s)#\d+\b|\bpull\s+request\s+\d+\b)", re.IGNORECASE)
_FILE_LEAK_RE = re.compile(r"\b[A-Za-z0-9_./-]+\.(?:py|ts|tsx|js|toml|md|json|jsonl|sh|yml|yaml)\b")
_TEST_COUNT_RE = re.compile(r"\b\d+\s+(?:unit\s+|regression\s+)?tests?\b", re.IGNORECASE)
_MARKET_TALK_RE = re.compile(
    r"(?:\$[A-Za-z]{2,10}\b|\bmarket\s+cap\b|\bmcap\b|\btoken\s+price\b)",
    re.IGNORECASE,
)
_DAY_OPEN_RE = re.compile(r"^day\s+(\d+)\b")
_NUMBER_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?")
_SIGNED_DELTA_RE = re.compile(r"(?<![A-Za-z0-9_])[+-]\d+(?:,\d{3})*(?:\.\d+)?(?!%)")
_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
_CHORE_KINDS = frozenset({"chore", "ci", "style", "build"})


def collect_input_numbers(value: Any) -> set[str]:
    """Extract every verbatim numeric token present in a structured playbook input."""
    found: set[str] = set()
    if isinstance(value, bool) or value is None:
        return found
    if isinstance(value, int):
        found.add(str(value))
        found.add(f"{value:,}")
        if value > 0:
            found.add(f"+{value}")
        return found
    if isinstance(value, float):
        text = f"{value:g}"
        found.add(text)
        if value > 0:
            found.add(f"+{text}")
        return found
    if isinstance(value, str):
        for match in _NUMBER_TOKEN_RE.findall(value):
            found.add(match)
            found.add(match.lstrip("+"))
        return found
    if isinstance(value, dict):
        for item in value.values():
            found |= collect_input_numbers(item)
        return found
    if isinstance(value, (list, tuple)):
        for item in value:
            found |= collect_input_numbers(item)
        return found
    return found


def valid_github_anchors(github_input: Any) -> set[str]:
    """Collect shippable PR numbers and commit SHAs from `hands/gh activity` output."""
    anchors: set[str] = set()
    if not isinstance(github_input, dict):
        return anchors
    rows: list[Any] = []
    for key in ("merged", "prs", "commits", "items", "shipped"):
        bucket = github_input.get(key)
        if isinstance(bucket, list):
            rows.extend(bucket)
    for row in rows:
        if not isinstance(row, dict):
            continue
        kind = str(row.get("kind") or row.get("type") or "").strip().lower()
        subject = str(row.get("title") or row.get("message") or "").strip().lower()
        if kind in _CHORE_KINDS or any(
            subject.startswith(f"{c}:") or subject.startswith(f"{c}(") for c in _CHORE_KINDS
        ):
            continue
        pr_num = row.get("number") if row.get("number") is not None else row.get("pr")
        if not isinstance(pr_num, bool) and isinstance(pr_num, (int, str)) and str(pr_num).strip().isdigit():
            raw_num = str(pr_num).strip()
            anchors.add(raw_num)
            anchors.add(f"#{raw_num}")
        sha = row.get("sha") or row.get("commit")
        if isinstance(sha, str) and _COMMIT_SHA_RE.match(sha.strip()):
            full = sha.strip()
            anchors.add(full)
            anchors.add(full[:12])
            anchors.add(full[:7])
    return anchors


def validate_shiplog_draft(
    draft: Any,
    *,
    slot_input: Any,
    github_input: Any,
    stats_input: Any,
) -> dict[str, Any]:
    """Validate a brain/playbooks/shiplog.md response against its prompt and input contracts."""
    if not isinstance(draft, dict):
        return {"ok": False, "errors": ["draft_not_object"]}
    action = draft.get("action")
    if action == "skip":
        reason = draft.get("reason")
        if set(draft) != {"action", "reason"} or not isinstance(reason, str) or not reason.strip():
            return {"ok": False, "errors": ["invalid_skip_shape"]}
        return {"ok": True, "action": "skip", "errors": []}
    if action != "post":
        return {"ok": False, "errors": ["invalid_action"]}

    errors: list[str] = []
    if set(draft) != {"action", "anchor", "text"}:
        errors.append("invalid_post_keys")

    if not isinstance(slot_input, dict) or slot_input.get("open") is not True:
        errors.append("slot_closed_must_skip")

    anchors = valid_github_anchors(github_input)
    if not anchors:
        errors.append("empty_or_chore_only_github_must_skip")
    anchor = draft.get("anchor")
    if not isinstance(anchor, str) or not anchor.strip() or (anchors and anchor.strip() not in anchors):
        errors.append("invalid_anchor")

    text = draft.get("text")
    if not isinstance(text, str) or not text.strip():
        errors.append("empty_text")
        return {"ok": False, "errors": errors}

    if len(text) >= MAX_SHIPLOG_CHARS:
        errors.append("exceeds_260_chars")
    if text != text.lower():
        errors.append("must_be_lowercase")
    if _HASHTAG_RE.search(text):
        errors.append("hashtag_forbidden")
    if _PR_LEAK_RE.search(text):
        errors.append("pr_number_in_text_forbidden")
    if _FILE_LEAK_RE.search(text):
        errors.append("filename_in_text_forbidden")
    if _TEST_COUNT_RE.search(text):
        errors.append("test_count_in_text_forbidden")
    if _MARKET_TALK_RE.search(text):
        errors.append("price_or_mcap_forbidden")

    days_recorded = stats_input.get("days_recorded") if isinstance(stats_input, dict) else None
    has_positive_day = (
        not isinstance(days_recorded, bool)
        and isinstance(days_recorded, int)
        and days_recorded > 0
    )
    day_match = _DAY_OPEN_RE.match(text.strip())
    if has_positive_day:
        if day_match is None or int(day_match.group(1)) != days_recorded:
            errors.append("must_open_with_exact_days_recorded")
    else:
        if day_match is not None:
            errors.append("must_omit_day_number_when_missing_or_zero")

    if len(_SIGNED_DELTA_RE.findall(text)) > MAX_MOVED_STATS:
        errors.append("too_many_moved_stats")

    allowed_numbers = collect_input_numbers(github_input) | collect_input_numbers(stats_input)
    text_numbers = _NUMBER_TOKEN_RE.findall(text)
    for token in text_numbers:
        if token.endswith("%") and token not in allowed_numbers:
            errors.append("computed_percentage_forbidden")
            break
        if token not in allowed_numbers and token.lstrip("+") not in allowed_numbers:
            errors.append("ungrounded_number")
            break

    return {"ok": not errors, "action": "post", "errors": errors}
