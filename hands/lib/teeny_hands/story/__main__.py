"""Entry point for `python -m teeny_hands.story`."""
from __future__ import annotations

from collections.abc import Sequence
import itertools
import json
import os
import sys
from typing import Any
import unicodedata

from . import cli

_MAX_ARGV = 64
_BAD_ARGS_PAYLOAD = {"error": "bad arguments to hands/story", "ok": False}
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


class _NullStderr:
    closed = False

    def write(self, _text: str) -> int:
        return 0

    def flush(self) -> None:
        return None


def _is_variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _has_invisible_or_combining_only_segment(segment: str) -> bool:
    if not segment:
        return False
    has_visible_base = False
    for ch in segment:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            code < 0x20
            or 0x7F <= code <= 0x9F
            or 0xD800 <= code <= 0xDFFF
            or ch in _INVISIBLE_FILLERS
            or _is_variation_selector(code)
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
        ):
            return True
        if not ch.isspace() and cat not in ("Mn", "Mc", "Me"):
            has_visible_base = True
    return not has_visible_base


def _has_bad_arg_char(arg: str) -> bool:
    if _has_invisible_or_combining_only_segment(arg):
        return True
    if arg.startswith("-") and "=" in arg:
        _, _, opt_val = arg.partition("=")
        if opt_val and _has_invisible_or_combining_only_segment(opt_val):
            return True
    return False


def _silence_broken_stdout(stream: Any) -> None:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    devnull = -1
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, fd)
    except OSError:
        pass
    finally:
        if devnull >= 0:
            try:
                os.close(devnull)
            except OSError:
                pass


def _emit_bad_args() -> int:
    out = sys.stdout
    if out is None or getattr(out, "closed", False):
        return 1
    try:
        out.write(json.dumps(_BAD_ARGS_PAYLOAD, sort_keys=True) + "\n")
        out.flush()
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        _silence_broken_stdout(out)
    return 1


def run(argv: Sequence[str] | None = None) -> int:
    """Run the story CLI with bounded argv validation and safe stdio guards."""
    raw_args: Any = sys.argv[1:] if argv is None else argv
    out = sys.stdout
    if out is None or getattr(out, "closed", False):
        return 1
    if (
        isinstance(raw_args, (str, bytes, bytearray, memoryview, range))
        or not isinstance(raw_args, Sequence)
    ):
        return _emit_bad_args()
    bounded = list(itertools.islice(iter(raw_args), _MAX_ARGV + 1))
    if (
        len(bounded) > _MAX_ARGV
        or not all(isinstance(arg, str) and not _has_bad_arg_char(arg) for arg in bounded)
    ):
        return _emit_bad_args()

    err = sys.stderr
    restore_err = False
    if err is None or getattr(err, "closed", False):
        sys.stderr = _NullStderr()  # type: ignore[assignment]
        restore_err = True
    try:
        code = cli.main(bounded)
        try:
            out.flush()
        except (AttributeError, OSError, ValueError):
            _silence_broken_stdout(out)
            return 1
        return code
    except KeyboardInterrupt:
        return 130
    except (BrokenPipeError, OSError, ValueError):
        _silence_broken_stdout(out)
        return 1
    finally:
        if restore_err:
            sys.stderr = err


if __name__ == "__main__":
    raise SystemExit(run())
