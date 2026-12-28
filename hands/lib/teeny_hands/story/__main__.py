"""Entry point for `python -m teeny_hands.story`."""
from __future__ import annotations

from collections.abc import Sequence
import errno
import io
import itertools
import json
import os
import select
import sys
from typing import Any
import unicodedata

from . import cli

_MAX_ARGV = 64
_BAD_ARGS_PAYLOAD = {"error": "bad arguments to hands/story", "ok": False}
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)
_STDOUT_WRITE_ERRNOS = frozenset(
    getattr(errno, name)
    for name in ("EBADF", "EPIPE", "EIO", "ENOSPC", "EDQUOT", "EFBIG", "EINVAL", "ECONNRESET")
    if hasattr(errno, name)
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


def _stdout_fd_broken(stream: object) -> bool:
    if stream is None or getattr(stream, "closed", False):
        return True
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, io.UnsupportedOperation):
        return not callable(getattr(stream, "write", None))
    except (OSError, ValueError):
        return True
    if not isinstance(fd, int) or fd < 0:
        return True
    try:
        os.fstat(fd)
    except OSError:
        return True
    if hasattr(select, "poll"):
        poller = select.poll()
        poller.register(fd, select.POLLOUT)
        for _, event in poller.poll(0):
            if event & (select.POLLERR | select.POLLNVAL):
                return True
    return False


def _silence_broken_stdout(stream: Any, *, force: bool = False) -> None:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or fd < 0:
        return
    if not force and not _stdout_fd_broken(stream):
        return
    sink = -1
    try:
        sink = os.open(os.devnull, os.O_WRONLY)
        if sink != fd:
            os.dup2(sink, fd)
    except OSError:
        pass
    finally:
        if sink >= 0 and sink != fd:
            try:
                os.close(sink)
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
        _silence_broken_stdout(out, force=True)
    return 1


def run(argv: Sequence[str] | None = None) -> int:
    """Run the story CLI with bounded argv validation and safe stdio guards."""
    try:
        raw_args: Any = sys.argv[1:] if argv is None else argv
        out = sys.stdout
        if out is None or getattr(out, "closed", False):
            return 1
        if _stdout_fd_broken(out):
            _silence_broken_stdout(out, force=True)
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
            try:
                code = cli.main(bounded)
            except BrokenPipeError:
                _silence_broken_stdout(out, force=True)
                return 1
            except OSError as exc:
                if exc.errno in _STDOUT_WRITE_ERRNOS and (getattr(out, "closed", False) or _stdout_fd_broken(out)):
                    _silence_broken_stdout(out, force=True)
                    return 1
                raise
            except ValueError:
                if getattr(out, "closed", False) or _stdout_fd_broken(out):
                    _silence_broken_stdout(out, force=True)
                    return 1
                raise
            try:
                out.flush()
            except BrokenPipeError:
                _silence_broken_stdout(out, force=True)
                return 1
            except OSError as exc:
                if exc.errno in _STDOUT_WRITE_ERRNOS or getattr(out, "closed", False) or _stdout_fd_broken(out):
                    _silence_broken_stdout(out, force=True)
                    return 1
                raise
            except ValueError:
                if getattr(out, "closed", False) or _stdout_fd_broken(out):
                    _silence_broken_stdout(out, force=True)
                    return 1
                raise
            return code
        finally:
            if restore_err:
                sys.stderr = err
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(run())
