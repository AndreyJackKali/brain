"""Package facade for home/tools/hello with closed-fd1 and stdout-boundary guards."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import errno
import importlib.util
import io
import os
from pathlib import Path
import select
import sys
from types import ModuleType

_RUN_PATH = Path(__file__).resolve().with_name("run.py")
_STDOUT_WRITE_ERRNOS = frozenset(
    getattr(errno, name)
    for name in ("EBADF", "EPIPE", "EIO", "ENOSPC", "EDQUOT", "EFBIG", "EINVAL", "ECONNRESET")
    if hasattr(errno, name)
)


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails inside hello.main()."""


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


def load_run_module() -> ModuleType:
    """Load home/tools/hello/run.py as an isolated module instance."""
    spec = importlib.util.spec_from_file_location("teeny_home_tools_hello_run", _RUN_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {_RUN_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    """Execute home/tools/hello/run.py safely with closed-fd1, stdout-boundary, and SIGINT guards."""
    try:
        out = sys.stdout
        if _stdout_fd_broken(out):
            return 1
        if argv is not None and (
            isinstance(argv, (str, bytes, bytearray, memoryview, range))
            or not isinstance(argv, Sequence)
        ):
            return 2
        module = load_run_module()
        proxy = _BoundaryStdout(out)
        wrapped = sys.stdout is out
        if wrapped:
            sys.stdout = proxy  # type: ignore[assignment]
        try:
            code = int(module.main(argv, env=env))
        except _StdoutBoundaryError:
            return 1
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


main = run

__all__ = ["load_run_module", "main", "run"]
