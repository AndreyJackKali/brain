"""Directory and package entrypoint for `python3 home/tools/voice-data-gate`."""
from __future__ import annotations

from collections.abc import Sequence
import errno
import importlib.util
import io
import os
from pathlib import Path
import select
import sys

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


def _repair_preclosed_stdio() -> None:
    for target_fd, flags in ((1, os.O_WRONLY), (2, os.O_WRONLY)):
        try:
            os.fstat(target_fd)
            continue
        except OSError:
            pass
        sink = -1
        try:
            sink = os.open(os.devnull, flags)
            if sink != target_fd:
                os.dup2(sink, target_fd)
        except OSError:
            pass
        finally:
            if sink >= 0 and sink != target_fd:
                try:
                    os.close(sink)
                except OSError:
                    pass


def _silence_broken_stdout(stream: object, *, force: bool = False) -> None:
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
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


def _load_run_module():
    if __package__:
        from . import run as pkg_run  # type: ignore[attr-defined]

        return pkg_run
    run_path = Path(__file__).resolve().parent / "run.py"
    spec = importlib.util.spec_from_file_location("teeny_voice_data_gate_tool_run", run_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {run_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(argv: Sequence[str] | None = None) -> int:
    try:
        _repair_preclosed_stdio()
        out = sys.stdout
        if out is None or getattr(out, "closed", False):
            return 1
        if _stdout_fd_broken(out):
            _silence_broken_stdout(out, force=True)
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

        mod = _load_run_module()
        prev_argv = sys.argv
        try:
            if argv is not None:
                sys.argv = [str(Path(__file__).resolve().parent / "run.py"), *args]
            rc = int(mod.main())
        except SystemExit as exc:
            rc = 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
        except BrokenPipeError:
            _silence_broken_stdout(out, force=True)
            return 1
        finally:
            sys.argv = prev_argv
        if getattr(out, "closed", False):
            return 1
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
        return rc
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(run())
