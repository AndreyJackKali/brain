"""Entry point for `python -m teeny_hands.chart`."""
from __future__ import annotations

from collections.abc import Sequence
import io
import os
import select
import sys
from typing import Any
import unicodedata

from .. import hand
from .cli import main

_MAX_ARGV_LEN = 32
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails inside main()."""


class _BoundaryBinaryStream:
    def __init__(self, stream: object) -> None:
        self._stream = stream

    def write(self, data: object) -> int:
        try:
            return self._stream.write(data)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def writelines(self, lines: object) -> None:
        try:
            self._stream.writelines(lines)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def flush(self) -> None:
        try:
            self._stream.flush()  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    @property
    def raw(self) -> object:
        return _BoundaryBinaryStream(getattr(self._stream, "raw"))

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


class _BoundaryStdout:
    def __init__(self, stream: object) -> None:
        self._stream = stream

    def write(self, data: str) -> int:
        try:
            return self._stream.write(data)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def writelines(self, lines: object) -> None:
        try:
            self._stream.writelines(lines)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def flush(self) -> None:
        try:
            self._stream.flush()  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    @property
    def buffer(self) -> object:
        return _BoundaryBinaryStream(getattr(self._stream, "buffer"))

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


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


def _is_closed(stream: Any) -> bool:
    try:
        return bool(getattr(stream, "closed", False))
    except ValueError:
        return True


def _safe_stderr(stream: Any, message: object) -> None:
    if stream is None or _is_closed(stream):
        return
    try:
        stream.write(f"{message}\n")
        stream.flush()
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        pass


def _normalize_exit(raw_code: object, err_stream: Any) -> int:
    if raw_code is None:
        return 0
    if isinstance(raw_code, bool):
        return 1 if raw_code else 0
    if isinstance(raw_code, int):
        return int(raw_code)
    _safe_stderr(err_stream, raw_code)
    return 1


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
    except (AttributeError, io.UnsupportedOperation):
        return False
    except (OSError, ValueError):
        return True
    if not isinstance(fd, int) or isinstance(fd, bool) or fd < 0:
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


def _silence_broken_stdout(stream: Any) -> None:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or isinstance(fd, bool) or fd < 0 or not _stdout_fd_broken(stream):
        return
    devnull = -1
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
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
    if orig_out is None or _is_closed(orig_out):
        return 1
    if _stdout_fd_broken(orig_out):
        _silence_broken_stdout(orig_out)
        return 1
    try:
        hand.emit({"ok": False, "error": "bad arguments to hands/chart"})
        if not _is_closed(orig_out):
            orig_out.flush()
    except (BrokenPipeError, OSError, ValueError):
        _silence_broken_stdout(orig_out)
    except (AttributeError, UnicodeEncodeError):
        pass
    return 1


def run(argv: Sequence[str] | None = None) -> int:
    """Run the chart CLI with bounded argv validation and closed-stream guards."""
    raw_args: Any = sys.argv[1:] if argv is None else argv
    orig_out = sys.stdout
    orig_err = sys.stderr
    try:
        if orig_out is None or _is_closed(orig_out):
            return 1
        if _stdout_fd_broken(orig_out):
            _silence_broken_stdout(orig_out)
            return 1
        if (
            not isinstance(raw_args, Sequence)
            or isinstance(raw_args, (str, bytes, bytearray, memoryview, range))
            or len(raw_args) > _MAX_ARGV_LEN
            or any(not isinstance(item, str) or _has_control_or_invisible(item) for item in raw_args)
        ):
            return _safe_emit_bad_args(orig_out)

        replace_err = orig_err is None or _is_closed(orig_err)
        boundary = _BoundaryStdout(orig_out)
        try:
            sys.stdout = boundary  # type: ignore[assignment]
            if replace_err:
                sys.stderr = _NullStderr()  # type: ignore[assignment]
            try:
                code = _normalize_exit(main(list(raw_args)), orig_err)
            except SystemExit as exc:
                code = _normalize_exit(exc.code, orig_err)
            if _is_closed(orig_out):
                return 1
            orig_out.flush()
            if _stdout_fd_broken(orig_out):
                _silence_broken_stdout(orig_out)
                return 1
            return code
        except _StdoutBoundaryError:
            if _stdout_fd_broken(orig_out):
                _silence_broken_stdout(orig_out)
            return 1
        except BrokenPipeError:
            if _stdout_fd_broken(orig_out):
                _silence_broken_stdout(orig_out)
            return 1
        except (OSError, ValueError):
            if _stdout_fd_broken(orig_out):
                _silence_broken_stdout(orig_out)
            return 1
        except UnicodeEncodeError:
            return _safe_emit_bad_args(orig_out)
        finally:
            sys.stdout = orig_out
            sys.stderr = orig_err
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(run())
