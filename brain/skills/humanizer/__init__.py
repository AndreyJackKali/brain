"""Humanizer pass checker for outgoing X posts and replies (brain/skills/humanizer/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Iterable, Sequence
import json
import re
import sys
from typing import Any

MAX_REPLY_CHARS = 140
MAX_REPLY_SENTENCES = 2

_TIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("colon-reveal", re.compile(r"\b(?:verdict|lesson|moral|takeaway|bottom\s+line|truth)\s*:", re.I)),
    (
        "bot-flip",
        re.compile(
            r"(?:\bnot\s+(?:by\s+|just\s+|about\s+)?[^.!?\n]{1,60},\s*(?:but|by)\s+|\bi\s+don['’]t\s+\w+[^.!?\n]{0,30},\s*i\s+\w+)",
            re.I,
        ),
    ),
    (
        "host-warmth",
        re.compile(r"\b(?:welcome\s+aboard|pull\s+up\s+a\s+chair|happy\s+to\s+help|great\s+question|glad\s+you\s+asked)\b", re.I),
    ),
    (
        "worn-talking-point",
        re.compile(r"\b(?:the\s+proofs\s+are\s+stacking|by\s+receipt\s+count|never\s+sold)\b", re.I),
    ),
    ("apology", re.compile(r"\b(?:i(?:'m|\s+am)\s+sorry|my\s+apologies|apologies\s+for)\b", re.I)),
    ("em-dash", re.compile(r"(?:\u2014|\u2013|\s--\s)")),
    (
        "unprompted-ai-self-id",
        re.compile(r"\b(?:i['’]?m\s+an\s+autonomous\s+ai\s+agent|as\s+an\s+ai(?:\s+agent)?)\b", re.I),
    ),
    (
        "closing-summary",
        re.compile(r"\b(?:in\s+summary|to\s+sum\s+up|overall,|at\s+the\s+end\s+of\s+the\s+day)\b", re.I),
    ),
)

_FACT_NUMBER_RE = re.compile(
    r"(?:\$\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s*(?:\$tiny|sol|usdc|usd|followers)\b)",
    re.I,
)
_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+(?:\s+|$)")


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


def _starts_with_emoji(text: str) -> bool:
    stripped = text.lstrip()
    if not stripped:
        return False
    code = ord(stripped[0])
    return (
        0x1F300 <= code <= 0x1FAFF
        or 0x2600 <= code <= 0x27BF
        or 0xFE00 <= code <= 0xFE0F
    )


def _count_sentences(text: str) -> int:
    chunks = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text.strip()) if part.strip()]
    return len(chunks)


def _normalize_line(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9$']+", " ", text.lower())
    return [tok for tok in cleaned.split() if tok]


def _has_uppercase_prose_start(text: str) -> bool:
    stripped = text.lstrip()
    if not stripped:
        return False
    first_word = stripped.split()[0]
    if first_word.startswith(("$", "@", "http://", "https://")):
        return False
    return first_word[0].isalpha() and first_word[0].isupper()


def check_humanized_draft(
    text: Any,
    *,
    kind: str = "reply",
    spent_lines: Iterable[str] = (),
    verified_numbers: Iterable[str] = (),
) -> dict[str, Any]:
    """Screen a draft reply or post against brain/skills/humanizer/SKILL.md rules 1-7."""
    if kind not in ("reply", "post"):
        raise ValueError("kind must be 'reply' or 'post'")
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "tics": ["empty-draft"], "reasons": ["draft must be non-empty"]}
    if _has_unsafe_char(text):
        return {"ok": False, "tics": ["unsafe-char"], "reasons": ["draft contains control or bidi characters"]}

    tics: list[str] = []
    reasons: list[str] = []

    if _starts_with_emoji(text):
        tics.append("emoji-opener")
        reasons.append("cut emoji opener")

    for label, pattern in _TIC_PATTERNS:
        if pattern.search(text):
            tics.append(label)
            reasons.append(f"cut chatbot tic: {label}")

    if kind == "reply":
        if len(text) > MAX_REPLY_CHARS:
            reasons.append(f"reply exceeds {MAX_REPLY_CHARS} characters ({len(text)})")
        sentences = _count_sentences(text)
        if sentences > MAX_REPLY_SENTENCES:
            reasons.append(f"reply has {sentences} sentences (max {MAX_REPLY_SENTENCES})")
        if _has_uppercase_prose_start(text):
            tics.append("capitalized-opener")
            reasons.append("replies use lowercase voice")

    draft_tokens = _normalize_line(text)
    for prior in spent_lines:
        if not isinstance(prior, str):
            continue
        prior_tokens = _normalize_line(prior)
        if not prior_tokens:
            continue
        if draft_tokens == prior_tokens or (len(draft_tokens) >= 5 and draft_tokens[:5] == prior_tokens[:5]):
            tics.append("spent-line")
            reasons.append("phrase or opener was already spent this week")
            break

    allowed_nums = {re.sub(r"[,\s]+", "", s.lower()) for s in verified_numbers if isinstance(s, str)}
    for match in _FACT_NUMBER_RE.finditer(text):
        norm_num = re.sub(r"[,\s]+", "", match.group(0).lower())
        digits_only = re.sub(r"[^\d.]", "", norm_num)
        if norm_num not in allowed_nums and digits_only not in allowed_nums:
            reasons.append(f"unverified money or count figure: {match.group(0)!r}")

    return {"ok": len(reasons) == 0, "tics": tics, "reasons": reasons}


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


def main(argv: Sequence[str] | None = None) -> int:
    if argv is not None and (
        isinstance(argv, (str, bytes, bytearray))
        or not isinstance(argv, Sequence)
        or not all(isinstance(a, str) for a in argv)
    ):
        return 2
    parser = argparse.ArgumentParser(prog="humanizer-skill")
    parser.add_argument("--check", required=True, help="draft text to check")
    parser.add_argument("--kind", choices=("reply", "post"), default="reply")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    verdict = check_humanized_draft(args.check, kind=args.kind)
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
