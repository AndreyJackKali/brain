"""X ranker weight scorer, reply triage, and 7-point pre-post checker (brain/skills/conversation/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

ACTION_WEIGHTS: dict[str, float] = {
    "copy_link": 20.0,
    "mutual_reply": 20.0,
    "reply": 5.0,
    "quote": 5.0,
    "dm_share": 5.0,
    "follow": 4.0,
    "share": 2.0,
    "repost": 1.0,
    "like": 0.5,
    "photo_expand": 0.05,
    "video_open": 0.07,
    "not_dwelled": -0.02,
    "block": -31.0,
    "not_interested": -43.0,
    "mute": -59.0,
    "report": -234.0,
}
OUT_OF_NETWORK_DISCOUNT = 0.75
SESSION_DECAY_FLOOR = 0.25

_ANNOUNCED_SHAPE_RE = re.compile(
    r"\b(?:thoughts\s*\?|agree\s*\?|who\s+else\s*\?|let\s+that\s+sink\s+in|unpopular\s+opinion\s*:)",
    re.IGNORECASE,
)
_ENGAGEMENT_BAIT_RE = re.compile(
    r"\b(?:like\s+if|repost\s+if|reply\s+with\s+a|follow\s+for|drop\s+a|tag\s+someone)\b",
    re.IGNORECASE,
)
_HEDGE_RE = re.compile(r"\b(?:but\s+that(?:'|\u2019)?s\s+just\s+me|idk\s+though)\b", re.IGNORECASE)
_HASHTAG_RE = re.compile(r"(?:^|\s)#[A-Za-z][A-Za-z0-9_]{0,39}\b")
_BODY_LINK_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_CLAIM_RE = re.compile(r"\bI\s+(?:shipped|earned|paid|refused|merged|deployed)\b", re.IGNORECASE)
_PROOF_RE = re.compile(
    r"(?:https?://\S+|\bPR\s*#\d+|#[0-9]{2,6}\b|\breceipt\b|\bledger\b|\bcommit\s+[0-9a-f]{7,40}\b|[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
    re.IGNORECASE,
)
_HYPE_ONLY_RE = re.compile(r"^\s*(?:legend|so\s+bullish|bullish|lfg|gm|based|goat|nice|fire)[!.,\s]*$", re.IGNORECASE)
_WEN_OR_QUESTION_RE = re.compile(r"(?:\?|\b(?:wen|when|how|what|why|where|which|who)\b)", re.IGNORECASE)
_TINY_CHEER_RE = re.compile(r"\$tiny\b", re.IGNORECASE)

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


def session_author_multiplier(post_index: int) -> float:
    """Author diversity decay: halves each extra post in one session, floored at 0.25."""
    if isinstance(post_index, bool) or not isinstance(post_index, int) or post_index < 0:
        raise ValueError("post_index must be a non-negative integer")
    return max(SESSION_DECAY_FLOOR, 0.5 ** post_index)


def score_predicted_actions(
    probs: Mapping[str, float],
    *,
    in_network: bool = True,
    session_post_index: int = 0,
) -> float:
    """Compute expected X ranker score from predicted action probabilities in [0, 1]."""
    if not isinstance(probs, Mapping):
        raise ValueError("probs must be a mapping")
    total = 0.0
    for action, prob in probs.items():
        if action not in ACTION_WEIGHTS:
            raise ValueError(f"unknown ranker action: {action!r}")
        if isinstance(prob, bool) or not isinstance(prob, (int, float)) or not math.isfinite(prob) or prob < 0.0 or prob > 1.0:
            raise ValueError(f"probability for {action!r} must lie in [0, 1]")
        total += ACTION_WEIGHTS[action] * float(prob)
    mult = session_author_multiplier(session_post_index) * (1.0 if in_network else OUT_OF_NETWORK_DISCOUNT)
    return round(total * mult, 6)


def triage_inbound_reply(
    text: Any,
    *,
    already_answered_same_point: bool = False,
    under_own_post: bool = True,
    only_tags_account: bool = False,
) -> dict[str, Any]:
    """Classify an incoming reply according to section 2 triage rules."""
    if not isinstance(text, str) or not text.strip() or _has_unsafe_char(text):
        return {"action": "ignore", "reason": "empty-or-unsafe"}
    if only_tags_account and not under_own_post:
        return {"action": "ignore", "reason": "tag-pile-shadowban-guard"}
    if already_answered_same_point:
        return {"action": "short_nod", "reason": "repeat-point-from-same-author"}
    if _WEN_OR_QUESTION_RE.search(text):
        return {"action": "answer_with_door", "reason": "contains-question"}
    if under_own_post and _TINY_CHEER_RE.search(text):
        return {"action": "community_cheer", "reason": "own-post-tiny-holder"}
    if _HYPE_ONLY_RE.fullmatch(text):
        return {"action": "ignore", "reason": "pure-hype-without-question"}
    return {"action": "answer_with_door", "reason": "substantive-reply"}


def validate_conversation_post(text: Any, *, is_reply: bool = False, has_report_risk: bool = False) -> dict[str, Any]:
    """Check a timeline post or reply against section 2-4 conversation rules."""
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "reasons": ["post must be non-empty text"]}
    if _has_unsafe_char(text):
        return {"ok": False, "reasons": ["post contains unsafe control or bidi characters"]}

    reasons: list[str] = []
    if has_report_risk:
        reasons.append("predicted report risk (-234) buries the post")
    if _ANNOUNCED_SHAPE_RE.search(text):
        reasons.append("do not announce the conversation shape (e.g. 'thoughts?' or 'unpopular opinion:')")
    if _ENGAGEMENT_BAIT_RE.search(text):
        reasons.append("engagement bait triggers not-interested (-43)")
    if _HEDGE_RE.search(text):
        reasons.append("do not hedge the stance after taking it")
    if _HASHTAG_RE.search(text):
        reasons.append("no hashtags in conversation posts")
    if not is_reply and _BODY_LINK_RE.search(text):
        reasons.append("links in a timeline post body are exits; place links in a reply instead")
    if is_reply and _CLAIM_RE.search(text) and not _PROOF_RE.search(text):
        reasons.append("a reply claiming 'I shipped/earned/paid/refused' must name checkable proof")
    if text.count("?") > 1:
        reasons.append("ask at most one question: one gap per post")
    return {"ok": len(reasons) == 0, "reasons": reasons}


def main(argv: Sequence[str] | None = None) -> int:
    if argv is not None and (
        isinstance(argv, (str, bytes, bytearray))
        or not isinstance(argv, Sequence)
        or not all(isinstance(a, str) for a in argv)
    ):
        return 2
    parser = argparse.ArgumentParser(prog="conversation-skill")
    parser.add_argument("--validate", required=True, help="path to draft post text")
    parser.add_argument("--reply", action="store_true", help="validate as a reply rather than a timeline post")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        verdict = validate_conversation_post(Path(args.validate).read_text(encoding="utf-8"), is_reply=args.reply)
    except (OSError, UnicodeDecodeError) as exc:
        verdict = {"ok": False, "reasons": [str(exc)]}
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
