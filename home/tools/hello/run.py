"""The smallest tool: says where it is and what it can see. A template."""
from __future__ import annotations

import datetime
import os
import sys
from typing import Mapping, Sequence
import unicodedata

_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


def _is_variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _needs_escape(ch: str, code: int) -> bool:
    if 0xD800 <= code <= 0xDFFF or code < 0x20 or 0x7F <= code <= 0x9F or not ch.isprintable():
        return True
    if ch in _INVISIBLE_FILLERS or _is_variation_selector(code):
        return True
    return unicodedata.category(ch) in ("Cf", "Cc", "Cs", "Zl", "Zp")


def _sanitize_text(value: str) -> str:
    cleaned: list[str] = []
    for ch in value:
        code = ord(ch)
        if _needs_escape(ch, code):
            if code <= 0xFF:
                cleaned.append(f"\\x{code:02x}")
            elif code <= 0xFFFF:
                cleaned.append(f"\\u{code:04x}")
            else:
                cleaned.append(f"\\U{code:08x}")
        else:
            cleaned.append(ch)
    return "".join(cleaned)


def _safe_cwd() -> str:
    try:
        return _sanitize_text(os.getcwd())
    except OSError:
        return "<unavailable>"


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    raw_argv = sys.argv[1:] if argv is None else argv
    if isinstance(raw_argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(raw_argv, Sequence):
        return 2
    if not all(isinstance(arg, str) for arg in raw_argv):
        return 2
    if env is not None and not isinstance(env, Mapping):
        return 2
    clean_args = [_sanitize_text(arg) for arg in raw_argv]
    environ = os.environ if env is None else env
    raw_tool_dir = environ.get("TEENY_TOOL_DIR")
    clean_tool_dir = _sanitize_text(raw_tool_dir) if isinstance(raw_tool_dir, str) else None
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        print("hello from the box at", stamp)
        print("my folder:", _safe_cwd())
        print("my arguments:", clean_args)
        print("my own code is in:", clean_tool_dir)
        sys.stdout.flush()
    except (OSError, UnicodeEncodeError, ValueError):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
