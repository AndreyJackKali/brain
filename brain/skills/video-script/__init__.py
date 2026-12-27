"""Beat timeline and renderability validator for 10s video sketches (brain/skills/video-script/SKILL.md)."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import re
import sys
from typing import Any

DEFAULT_DURATION_SECS = 10.0
MIN_BEATS = 4
MAX_BEATS = 5
MAX_SUMMARY_WORDS = 25

_BEAT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)s\s*:\s*(.+?)\s*$")
_CUT_RE = re.compile(r"\b(?:whip\s+to\s+reveal|cut\s+to|hard\s+cut)\b", re.I)
_MENTAL_VERB_RE = re.compile(r"\b(?:reacts|realizes|decides)\b", re.I)
_AND_THEN_RE = re.compile(r"\band\s+then\b", re.I)

_UNRENDERABLE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("dialogue-or-subtitles", re.compile(r"\b(?:dialogue|subtitles?|captions?|speaks|mouths\s+words)\b", re.I)),
    ("fast-cuts-or-montage", re.compile(r"\b(?:fast\s+cuts?|montage|split\s+screen)\b", re.I)),
    ("fine-hand-work", re.compile(r"\b(?:typing|writing\s+on|pressing\s+buttons)\b", re.I)),
    ("crowds", re.compile(r"\b(?:crowds?|dozens\s+of\s+people|hundreds\s+of)\b", re.I)),
    ("forbidden-subject", re.compile(r"\b(?:wordmark|candlestick\s+chart|token\s+price|politician|election)\b", re.I)),
)
_META_SUMMARY_RE = re.compile(r"(?:^\s*in\s+this\s+video\b|\bhumorously\b)", re.I)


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


def validate_summary_line(summary: Any) -> list[str]:
    """Check Section 7: one plain line under 25 words, no meta 'In this video...' framing."""
    if not isinstance(summary, str) or not summary.strip():
        return ["summary must be a non-empty single line"]
    if "\n" in summary.strip() or _has_unsafe_char(summary):
        return ["summary must be a clean single line without newlines or control characters"]
    words = summary.strip().split()
    reasons: list[str] = []
    if len(words) > MAX_SUMMARY_WORDS:
        reasons.append(f"summary exceeds {MAX_SUMMARY_WORDS} words ({len(words)})")
    if _META_SUMMARY_RE.search(summary):
        reasons.append("summary must state the action plainly without 'In this video' or 'humorously'")
    return reasons


def validate_video_script(
    script_text: Any,
    *,
    duration_secs: float = DEFAULT_DURATION_SECS,
    summary: str | None = None,
) -> dict[str, Any]:
    """Validate beat count, contiguous [0, duration] timing, Turn share, cuts, and renderability."""
    if isinstance(duration_secs, bool) or not isinstance(duration_secs, (int, float)) or duration_secs <= 0:
        raise ValueError("duration_secs must be a positive number")
    if not isinstance(script_text, str) or not script_text.strip():
        return {"ok": False, "reasons": ["script must be non-empty"], "beats": []}
    if _has_unsafe_char(script_text):
        return {"ok": False, "reasons": ["script contains unsafe control or bidi characters"], "beats": []}

    reasons: list[str] = []
    beats: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(script_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        m = _BEAT_RE.fullmatch(stripped)
        if m is None:
            reasons.append(f"line {line_no} is not a timed beat ('0-2s: ...')")
            continue
        start_s, end_s, action = float(m.group(1)), float(m.group(2)), m.group(3)
        if end_s <= start_s:
            reasons.append(f"beat {line_no} end ({end_s}s) must exceed start ({start_s}s)")
        if _AND_THEN_RE.search(action):
            reasons.append(f"beat {line_no} contains 'and then'; split or cut half")
        if _MENTAL_VERB_RE.search(action):
            reasons.append(f"beat {line_no} uses non-visual mental verb (reacts/realizes/decides)")
        beats.append({"start": start_s, "end": end_s, "action": action})

    if not (MIN_BEATS <= len(beats) <= MAX_BEATS):
        reasons.append(f"script must have {MIN_BEATS} or {MAX_BEATS} beats, got {len(beats)}")
    elif beats:
        if abs(beats[0]["start"] - 0.0) > 1e-6:
            reasons.append(f"first beat must start at 0s, got {beats[0]['start']}s")
        for idx in range(1, len(beats)):
            if abs(beats[idx]["start"] - beats[idx - 1]["end"]) > 1e-6:
                reasons.append(
                    f"gap or overlap between beat {idx} ({beats[idx - 1]['end']}s) and beat {idx + 1} ({beats[idx]['start']}s)"
                )
        if abs(beats[-1]["end"] - float(duration_secs)) > 1e-6:
            reasons.append(f"final beat must end at {duration_secs:g}s, got {beats[-1]['end']}s")

        setup_secs = beats[0]["end"] - beats[0]["start"]
        payoff_secs = beats[-1]["end"] - beats[-1]["start"]
        turn_secs = sum(b["end"] - b["start"] for b in beats[1:-1])
        if turn_secs <= setup_secs or turn_secs <= payoff_secs:
            reasons.append("middle turn beats must receive more total seconds than setup or payoff")

    cuts = len(_CUT_RE.findall(script_text))
    if cuts > 1:
        reasons.append(f"at most 1 cut allowed across the clip, found {cuts}")

    for label, pattern in _UNRENDERABLE_PATTERNS:
        if pattern.search(script_text):
            reasons.append(f"unrenderable element refused: {label}")

    if summary is not None:
        reasons.extend(validate_summary_line(summary))

    return {"ok": len(reasons) == 0, "reasons": reasons, "beats": beats}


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
    parser = argparse.ArgumentParser(prog="video-script-skill")
    parser.add_argument("--validate", required=True, help="path to timed beat script")
    parser.add_argument("--duration", type=float, default=DEFAULT_DURATION_SECS)
    parser.add_argument("--summary", help="optional post summary line")
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        text = Path(args.validate).read_text(encoding="utf-8")
        verdict = validate_video_script(text, duration_secs=args.duration, summary=args.summary)
    except (OSError, ValueError) as exc:
        verdict = {"ok": False, "reasons": [str(exc)], "beats": []}
    if not _write_stdout(json.dumps(verdict, sort_keys=True)):
        return 1
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
