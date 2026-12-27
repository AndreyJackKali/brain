"""The smallest tool: says where it is and what it can see. A template."""
from __future__ import annotations

import datetime
import itertools
import os
import sys
from typing import Mapping, Sequence
import unicodedata

_MAX_ARGV = 64
_MAX_ARG_LEN = 4096
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


def _is_variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _escape_codepoint(code: int) -> str:
    if code <= 0xFF:
        return f"\\x{code:02x}"
    if code <= 0xFFFF:
        return f"\\u{code:04x}"
    return f"\\U{code:08x}"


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
            cleaned.append(_escape_codepoint(code))
        else:
            cleaned.append(ch)
    return "".join(cleaned)


def _fit_stream_encoding(text: str, stream: object) -> str:
    encoding = getattr(stream, "encoding", None)
    if not isinstance(encoding, str) or not encoding:
        return text
    try:
        text.encode(encoding, errors="strict")
        return text
    except LookupError:
        return text
    except UnicodeEncodeError:
        out: list[str] = []
        for ch in text:
            try:
                ch.encode(encoding, errors="strict")
                out.append(ch)
            except UnicodeEncodeError:
                out.append(_escape_codepoint(ord(ch)))
        return "".join(out)


def _safe_cwd() -> str:
    try:
        return _sanitize_text(os.getcwd())
    except OSError:
        return "<unavailable>"


def _fd_is_closed(stream: object) -> bool:
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, OSError, ValueError):
        return False
    if not isinstance(fd, int) or fd < 0:
        return False
    try:
        os.fstat(fd)
    except OSError:
        return True
    return False


def _silence_broken_stdout(stream: object) -> None:
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or fd < 0:
        return
    devnull = -1
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        if devnull != fd:
            os.dup2(devnull, fd)
    except OSError:
        pass
    finally:
        if devnull >= 0 and devnull != fd:
            try:
                os.close(devnull)
            except OSError:
                pass


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    try:
        raw_argv = sys.argv[1:] if argv is None else argv
        if isinstance(raw_argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(raw_argv, Sequence):
            return 2
        try:
            bounded = list(itertools.islice(iter(raw_argv), _MAX_ARGV + 1))
        except Exception:
            return 2
        if len(bounded) > _MAX_ARGV or not all(isinstance(arg, str) and len(arg) <= _MAX_ARG_LEN for arg in bounded):
            return 2
        if env is not None and not isinstance(env, Mapping):
            return 2
        clean_args = [_sanitize_text(arg) for arg in bounded]
        environ = os.environ if env is None else env
        try:
            raw_tool_dir = environ.get("TEENY_TOOL_DIR")
        except Exception:
            return 2
        if raw_tool_dir is not None and (not isinstance(raw_tool_dir, str) or len(raw_tool_dir) > _MAX_ARG_LEN):
            clean_tool_dir = None if not isinstance(raw_tool_dir, str) else _sanitize_text(raw_tool_dir[:_MAX_ARG_LEN])
        else:
            clean_tool_dir = _sanitize_text(raw_tool_dir) if isinstance(raw_tool_dir, str) else None
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        out = sys.stdout
        if out is None or getattr(out, "closed", False):
            return 1
        if _fd_is_closed(out):
            _silence_broken_stdout(out)
            return 1
        lines = (
            f"hello from the box at {stamp}",
            f"my folder: {_safe_cwd()}",
            f"my arguments: {clean_args!r}",
            f"my own code is in: {clean_tool_dir}",
        )
        try:
            for line in lines:
                out.write(_fit_stream_encoding(line, out) + "\n")
            out.flush()
        except KeyboardInterrupt:
            return 130
        except (BrokenPipeError, OSError):
            _silence_broken_stdout(out)
            return 1
        except (AttributeError, ValueError):
            if _fd_is_closed(out):
                _silence_broken_stdout(out)
            return 1
        return 0
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
