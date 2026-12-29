"""Entry point for `python -m teeny_hands.chan`."""
from __future__ import annotations

from collections.abc import Sequence
import errno
import os
import select
import sys
from typing import Any
import unicodedata

from .. import hand
from .cli import main

_MAX_ARGV_LEN = 64
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)
_STDOUT_WRITE_ERRNOS = frozenset(
    {errno.EPIPE, errno.EBADF, errno.ENOSPC, errno.EFBIG, errno.EDQUOT, errno.EIO}
)


class _NullStderr:
    closed = False

    def write(self, _text: str) -> int:
        return 0

    def flush(self) -> None:
        return None


class _MissingStdout:
    closed = True

    def write(self, _text: str) -> int:
        raise OSError("stdout is unavailable")

    def flush(self) -> None:
        raise OSError("stdout is unavailable")


def _has_control_or_invisible(value: str) -> bool:
    if not value.isprintable():
        return True
    for ch in value:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            code < 0x20
            or 0x7F <= code <= 0x9F
            or 0xD800 <= code <= 0xDFFF
            or ch in _INVISIBLE_FILLERS
            or 0xFE00 <= code <= 0xFE0F
            or 0xE0100 <= code <= 0xE01EF
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
        ):
            return True
    return False


def _stdout_fd_broken(stream: Any) -> bool:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return False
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


def _safe_emit_bad_args(orig_out: Any) -> int:
    if orig_out is None or bool(getattr(orig_out, "closed", False)):
        return 1
    if _stdout_fd_broken(orig_out):
        _silence_broken_stdout(orig_out, force=True)
        return 1
    try:
        hand.emit({"ok": False, "error": "bad arguments to hands/chan"})
        if not getattr(orig_out, "closed", False):
            orig_out.flush()
    except (BrokenPipeError, OSError):
        _silence_broken_stdout(orig_out, force=True)
    except ValueError:
        _silence_broken_stdout(orig_out, force=False)
    except (AttributeError, UnicodeEncodeError):
        pass
    return 1


def run(argv: Sequence[str] | None = None) -> int:
    """Run the chan CLI with bounded argv validation and closed-stream guards."""
    raw_args: Any = sys.argv[1:] if argv is None else argv
    orig_out = sys.stdout
    if orig_out is not None and not getattr(orig_out, "closed", False) and _stdout_fd_broken(orig_out):
        _silence_broken_stdout(orig_out, force=True)
        return 1
    if (
        not isinstance(raw_args, Sequence)
        or isinstance(raw_args, (str, bytes, bytearray, memoryview, range))
        or len(raw_args) > _MAX_ARGV_LEN
        or any(not isinstance(item, str) or _has_control_or_invisible(item) for item in raw_args)
    ):
        return _safe_emit_bad_args(orig_out)

    orig_err = sys.stderr
    replace_out = orig_out is None
    replace_err = orig_err is None or bool(getattr(orig_err, "closed", False))
    try:
        if replace_out:
            sys.stdout = _MissingStdout()  # type: ignore[assignment]
        if replace_err:
            sys.stderr = _NullStderr()  # type: ignore[assignment]
        try:
            code = int(main(list(raw_args)))
        except SystemExit as exc:
            code = 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
        if sys.stdout is orig_out and orig_out is not None and not getattr(orig_out, "closed", False):
            try:
                orig_out.flush()
            except (BrokenPipeError, OSError) as exc:
                if isinstance(exc, BrokenPipeError) or exc.errno in _STDOUT_WRITE_ERRNOS or _stdout_fd_broken(orig_out):
                    _silence_broken_stdout(orig_out, force=True)
                    return 1
                raise
            if _stdout_fd_broken(orig_out):
                _silence_broken_stdout(orig_out, force=True)
                return 1
        return code
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        _silence_broken_stdout(orig_out, force=True)
        return 1
    except (OSError, ValueError):
        if orig_out is not None and _stdout_fd_broken(orig_out):
            _silence_broken_stdout(orig_out, force=True)
        return 1
    except UnicodeEncodeError:
        return _safe_emit_bad_args(orig_out)
    finally:
        if replace_out:
            sys.stdout = orig_out
        if replace_err:
            sys.stderr = orig_err


if __name__ == "__main__":
    raise SystemExit(run())
