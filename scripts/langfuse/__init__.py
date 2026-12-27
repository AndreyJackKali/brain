"""Package facade, safe SQL literal quoting, and CLI runner for scripts/langfuse."""
from __future__ import annotations

from collections.abc import Sequence
import errno
import importlib.util
import io
import os
from pathlib import Path
import select
import sys
from types import ModuleType

_LF_PATH = Path(__file__).resolve().with_name("lf.py")
_STDOUT_WRITE_ERRNOS = frozenset(
    getattr(errno, name)
    for name in ("EBADF", "EPIPE", "EIO", "ENOSPC", "EDQUOT", "EFBIG", "EINVAL", "ECONNRESET")
    if hasattr(errno, name)
)


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails inside lf.main()."""


class _BoundaryStdout:
    def __init__(self, stream: object) -> None:
        self._stream = stream

    def write(self, data: str) -> int:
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

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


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


def _emit_stderr(message: object) -> None:
    err = sys.stderr
    if err is None or getattr(err, "closed", False):
        return
    try:
        err.write(f"{message}\n")
        err.flush()
    except (AttributeError, OSError, ValueError):
        pass


def load_lf() -> ModuleType:
    """Load scripts/langfuse/lf.py as an isolated module instance."""
    spec = importlib.util.spec_from_file_location("teeny_scripts_langfuse_lf_pkg", _LF_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {_LF_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def quote(value: str) -> str:
    """Quote a ClickHouse SQL string literal while rejecting NUL bytes and lone surrogates."""
    if not isinstance(value, str):
        raise ValueError("SQL string literal must be a str")
    for ch in value:
        code = ord(ch)
        if code == 0 or 0xD800 <= code <= 0xDFFF:
            raise ValueError("SQL string literal cannot contain NUL bytes or lone surrogates")
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def run(argv: Sequence[str] | None = None) -> int:
    """Run scripts/langfuse/lf.py with argv validation, stdout-boundary guards, and SIGINT handling."""
    try:
        out = sys.stdout
        if _stdout_fd_broken(out):
            return 1
        if argv is None:
            args = list(sys.argv[1:])
        elif (
            isinstance(argv, (str, bytes, bytearray, memoryview, range))
            or not isinstance(argv, Sequence)
            or not all(isinstance(a, str) for a in argv)
        ):
            return 1
        else:
            args = list(argv)

        module = load_lf()
        proxy = _BoundaryStdout(out)
        wrapped = sys.stdout is out
        if wrapped:
            sys.stdout = proxy  # type: ignore[assignment]
        try:
            module.main(args)
            code = 0
        except _StdoutBoundaryError:
            return 1
        except SystemExit as exc:
            if exc.code is None:
                code = 0
            elif isinstance(exc.code, int):
                code = int(exc.code)
            else:
                _emit_stderr(exc.code)
                code = 1
        except (BrokenPipeError, OSError):
            if getattr(out, "closed", False) or _stdout_fd_broken(out):
                return 1
            raise
        finally:
            if wrapped and sys.stdout is proxy:
                sys.stdout = out  # type: ignore[assignment]

        if getattr(out, "closed", False):
            return 1
        try:
            out.flush()
        except (BrokenPipeError, ValueError):
            return 1
        except OSError as exc:
            if exc.errno in _STDOUT_WRITE_ERRNOS or _stdout_fd_broken(out):
                return 1
            raise
        return code
    except KeyboardInterrupt:
        return 130


__all__ = ["load_lf", "quote", "run"]
