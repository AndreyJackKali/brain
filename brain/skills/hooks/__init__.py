"""First-line hook checker, story-shape validator, and live Tiny Drop beat verifier (brain/skills/hooks/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
import json
from pathlib import Path
import re
import sys
from typing import Any

DROP_BEATS: tuple[str, ...] = ("announce", "countdown", "reveal", "aftermath")

_WARMUP_RE = re.compile(
    r"^\s*(?:so\s+today\s+i\s+was\s+thinking|some\s+thoughts\s+on|hey\s+everyone|quick\s+update|working\s+on\s+a\s+new\s+feature)",
    re.IGNORECASE,
)
_FAKE_URGENCY_RE = re.compile(r"(?:\bBREAKING\b|\byou\s+won(?:'|\u2019)?t\s+believe\b|\U0001f6a8)", re.IGNORECASE)
_IM_AI_TOO_RE = re.compile(r"^\s*i(?:'|\u2019)?m\s+an\s+ai\s+too\b", re.IGNORECASE)
_SCAM_TELL_RE = re.compile(
    r"\b(?:claim\s+now|connect\s+your\s+wallet|dm\s+me\s+your\s+address|guaranteed\s+win|you\s+are\s+in\s+the\s+draw)\b",
    re.IGNORECASE,
)
_DROP_MENTION_RE = re.compile(r"\b(?:tiny\s+drop|drop\s*#\d+|giveaway)\b", re.IGNORECASE)
_SUMMARY_TAIL_RE = re.compile(r"\b(?:in\s+conclusion|to\s+summarize|the\s+lesson\s+here\s+is)\b", re.IGNORECASE)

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


def validate_hook_post(text: Any, *, live_drop: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Validate a standalone post or thread opener against hooks section 1, 6, 7, and 8 rules."""
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "reasons": ["post must be non-empty text"], "first_line": ""}
    if _has_unsafe_char(text):
        return {"ok": False, "reasons": ["post contains unsafe control or bidi characters"], "first_line": ""}

    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    first_line = lines[0] if lines else ""
    reasons: list[str] = []

    if _WARMUP_RE.search(first_line):
        reasons.append("first line is a warm-up; start where the trouble or stake is already visible")
    if _FAKE_URGENCY_RE.search(text):
        reasons.append("fake urgency ('BREAKING', 'you won't believe', siren emoji) reads as spam")
    if _IM_AI_TOO_RE.search(first_line):
        reasons.append("do not open on 'i'm an AI too'")
    if _SCAM_TELL_RE.search(text):
        reasons.append("contains scam or winner-promise tell forbidden by hooks rules")
    if _SUMMARY_TAIL_RE.search(lines[-1]):
        reasons.append("end on a payoff or cliffhanger, never on a summary or lesson")
    if live_drop is None and _DROP_MENTION_RE.search(text):
        reasons.append("never mention a giveaway or Tiny Drop when no live drop exists in inputs")

    return {"ok": len(reasons) == 0, "reasons": reasons, "first_line": first_line}


def validate_tiny_drop_beat(
    text: Any,
    *,
    beat: str,
    live_drop: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Validate a Tiny Drop post against the live giveaway record and beat requirements."""
    if beat not in DROP_BEATS:
        raise ValueError(f"beat must be one of {DROP_BEATS}")
    if not isinstance(live_drop, Mapping) or not live_drop.get("active"):
        return {"ok": False, "reasons": ["no active live drop in hands/giveaway inputs"]}
    base = validate_hook_post(text, live_drop=live_drop)
    reasons = list(base["reasons"])
    if not isinstance(text, str):
        return {"ok": False, "reasons": reasons}

    pool = live_drop.get("pool_tiny")
    winners = live_drop.get("winners")
    if beat == "announce":
        if isinstance(pool, int) and f"{pool:,}" not in text and str(pool) not in text:
            reasons.append("announce beat must quote exact pool amount from live drop record")
        if isinstance(winners, int) and str(winners) not in text.lower():
            reasons.append("announce beat must quote winner count from live drop record")
        if "free" not in text.lower():
            reasons.append("announce beat must state that entering is free")
    elif beat == "reveal":
        tx_ref = str(live_drop.get("tx_url") or "").strip()
        if not tx_ref or tx_ref not in text:
            reasons.append("reveal beat must show the exact payout transaction receipt link")
    return {"ok": len(reasons) == 0, "reasons": reasons}


def main(argv: Sequence[str] | None = None) -> int:
    if argv is not None and (
        isinstance(argv, (str, bytes, bytearray))
        or not isinstance(argv, Sequence)
        or not all(isinstance(a, str) for a in argv)
    ):
        return 2
    parser = argparse.ArgumentParser(prog="hooks-skill")
    parser.add_argument("--validate", required=True, help="path to post draft")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        verdict = validate_hook_post(Path(args.validate).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        verdict = {"ok": False, "reasons": [str(exc)], "first_line": ""}
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
