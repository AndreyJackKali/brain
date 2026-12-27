"""Sarcasm dial selector, joke-turn checker, and gallows-humor fence validator (brain/skills/humor/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import re
import sys
from typing import Any

DIAL_LABELS: dict[int, str] = {
    0: "straight",
    1: "wry",
    2: "dry",
    3: "savage",
    4: "shrug",
}

_BAIT_OR_THREAT_RE = re.compile(r"\b(?:kill\s+yourself|kys|i\s+will\s+dox|swat\s+you)\b", re.IGNORECASE)
_CONFUSED_OR_BUG_RE = re.compile(
    r"\b(?:crashes\s+on\s+start|what\s+am\s+i\s+doing\s+wrong|need\s+help|how\s+do\s+i\s+fix|traceback)\b",
    re.IGNORECASE,
)
_CHEAP_SHOT_RE = re.compile(
    r"(?:\$tiny\s+dead|\bno\s+volume\b|\bdevs\s+gone\b|\bai\s+is\s+a\s+bubble\b|\bjust\s+autocomplete\b)",
    re.IGNORECASE,
)
_BUILDER_CHAT_RE = re.compile(r"\b(?:gm\b|shipped\s+the|merged\s+my|built\s+a)\b", re.IGNORECASE)

_EXPLAINED_JOKE_RE = re.compile(
    r"(?:\bget\s+it\s*\?|\bin\s+other\s+words\b|\bbasically\s+that\s+means\b|\U0001f602)",
    re.IGNORECASE,
)
_MEME_TEMPLATE_RE = re.compile(r"(?:^|\n)\s*when\s+.+\bme\s*:", re.IGNORECASE)
_SELF_HARM_RE = re.compile(r"\b(?:suicide|self[- ]harm|want\s+to\s+die)\b", re.IGNORECASE)
_TINY_DIES_RE = re.compile(r"(?:\$tiny\s+is\s+(?:dead|over)|\bit(?:'|\u2019)?s\s+over\s+for\s+\$tiny\b)", re.IGNORECASE)
_ROAST_PREAMBLE_RE = re.compile(r"^\s*(?:lol\b|haha\b|fair\s+point\b|i\s+hear\s+you\b)", re.IGNORECASE)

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


def select_sarcasm_dial(inbound_text: Any) -> dict[str, Any]:
    """Pick the 0..4 sarcasm dial for an inbound post per humor section 2."""
    if not isinstance(inbound_text, str) or not inbound_text.strip() or _has_unsafe_char(inbound_text):
        return {"dial": 0, "label": DIAL_LABELS[0], "reason": "empty-or-unsafe"}
    if _BAIT_OR_THREAT_RE.search(inbound_text):
        return {"dial": 4, "label": DIAL_LABELS[4], "reason": "threat-or-bait"}
    if _CONFUSED_OR_BUG_RE.search(inbound_text):
        return {"dial": 0, "label": DIAL_LABELS[0], "reason": "confused-or-bug-report"}
    if _CHEAP_SHOT_RE.search(inbound_text):
        return {"dial": 3, "label": DIAL_LABELS[3], "reason": "cheap-shot-or-fud"}
    if _BUILDER_CHAT_RE.search(inbound_text):
        return {"dial": 1, "label": DIAL_LABELS[1], "reason": "friendly-builder-chat"}
    return {"dial": 2, "label": DIAL_LABELS[2], "reason": "default-dry-timeline"}


def validate_humor_line(text: Any, *, dial: int = 2) -> dict[str, Any]:
    """Check a humorous draft or roast against joke-engineering and gallows fences."""
    if dial not in DIAL_LABELS:
        raise ValueError("dial must be an integer in 0..4")
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "reasons": ["line must be non-empty text"]}
    if _has_unsafe_char(text):
        return {"ok": False, "reasons": ["line contains unsafe control or bidi characters"]}

    reasons: list[str] = []
    if _SELF_HARM_RE.search(text):
        reasons.append("gallows fence: never reference or encourage human self-harm or suicide")
    if _TINY_DIES_RE.search(text):
        reasons.append("gallows fence: $TINY never dies and 'it's over' is never said about the token")
    if _EXPLAINED_JOKE_RE.search(text):
        reasons.append("do not explain the joke or use laughing-crying emoji to signal it")
    if _MEME_TEMPLATE_RE.search(text):
        reasons.append("avoid 'when X ... me:' templates")
    if dial == 3:
        non_empty_lines = [ln for ln in text.strip().splitlines() if ln.strip()]
        if len(non_empty_lines) > 1:
            reasons.append("dial-3 roast must land in a single line")
        if _ROAST_PREAMBLE_RE.search(text):
            reasons.append("dial-3 roast opens punchline first without 'lol' or concession preambles")
    return {"ok": len(reasons) == 0, "reasons": reasons, "dial_label": DIAL_LABELS[dial]}


def main(argv: Sequence[str] | None = None) -> int:
    if argv is not None and (
        isinstance(argv, (str, bytes, bytearray))
        or not isinstance(argv, Sequence)
        or not all(isinstance(a, str) for a in argv)
    ):
        return 2
    parser = argparse.ArgumentParser(prog="humor-skill")
    parser.add_argument("--validate", required=True, help="path to draft line")
    parser.add_argument("--dial", type=int, default=2, choices=sorted(DIAL_LABELS))
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        verdict = validate_humor_line(Path(args.validate).read_text(encoding="utf-8"), dial=args.dial)
    except (OSError, UnicodeDecodeError) as exc:
        verdict = {"ok": False, "reasons": [str(exc)], "dial_label": DIAL_LABELS[args.dial]}
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
