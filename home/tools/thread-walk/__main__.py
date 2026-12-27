"""Directory and package entrypoint for `python3 home/tools/thread-walk`."""
from __future__ import annotations

from collections.abc import Sequence
import errno
import importlib.util
import io
import os
from pathlib import Path
import select
import sys

_RUN_PATH = Path(__file__).resolve().with_name("run.py")
_STDOUT_WRITE_ERRNOS = frozenset(
    getattr(errno, name)
    for name in ("EBADF", "EPIPE", "EIO", "ENOSPC", "EDQUOT", "EFBIG", "EINVAL", "ECONNRESET")
    if hasattr(errno, name)
)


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


def _load_run_module():
    spec = importlib.util.spec_from_file_location("teeny_home_thread_walk_run", _RUN_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {_RUN_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(argv: Sequence[str] | None = None) -> int:
    """Execute thread-walk with argv isolation, stdio validation, and SIGINT handling."""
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

        module = _load_run_module()
        prev_argv = sys.argv
        try:
            sys.argv = [str(_RUN_PATH), *args]
            module.main()
            code = 0
        except SystemExit as exc:
            if exc.code is None:
                code = 0
            elif isinstance(exc.code, bool):
                code = int(exc.code)
            elif isinstance(exc.code, int):
                code = exc.code
            else:
                _emit_stderr(exc.code)
                code = 1
        except BrokenPipeError:
            return 1
        finally:
            sys.argv = prev_argv

        if getattr(out, "closed", False):
            return 1
        try:
            out.flush()
        except BrokenPipeError:
            return 1
        except OSError as exc:
            if exc.errno in _STDOUT_WRITE_ERRNOS or _stdout_fd_broken(out):
                return 1
            raise
        except ValueError:
            if getattr(out, "closed", False) or _stdout_fd_broken(out):
                return 1
            raise
        return code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(run())
