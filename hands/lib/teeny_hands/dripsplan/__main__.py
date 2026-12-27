"""Entry point for `python -m teeny_hands.dripsplan`."""
from __future__ import annotations

from collections.abc import Sequence
import os
import select
import sys
from typing import Any
import unicodedata

from . import cli

_MAX_ARGV_LEN = 16
_USAGE = "usage: dripsplan validate <config.yaml|json> | dripsplan emit <config.yaml|json>"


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


def _valid_arg(item: Any) -> bool:
    if not isinstance(item, str):
        return False
    if "\x00" in item or any(0xD800 <= ord(ch) <= 0xDFFF for ch in item):
        return False
    if any(unicodedata.category(ch) == "Cf" for ch in item):
        if not any(not ch.isspace() and unicodedata.category(ch) != "Cf" for ch in item):
            return False
    return True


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


def _silence_broken_stdout(stream: Any) -> None:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or fd < 0 or not _stdout_fd_broken(stream):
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


def _safe_stderr(message: str) -> None:
    err = sys.stderr
    if err is None or getattr(err, "closed", False):
        return
    try:
        err.write(message + "\n")
        err.flush()
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        pass


def run(argv: Sequence[str] | None = None) -> int:
    """Run the dripsplan CLI with bounded argv validation and safe stdio guards."""
    raw_args: Any = sys.argv[1:] if argv is None else argv
    if (
        not isinstance(raw_args, Sequence)
        or isinstance(raw_args, (str, bytes, bytearray, memoryview, range))
        or len(raw_args) > _MAX_ARGV_LEN
        or not all(_valid_arg(item) for item in raw_args)
    ):
        _safe_stderr(_USAGE)
        return 2

    orig_out = sys.stdout
    orig_err = sys.stderr
    replace_out = orig_out is None
    replace_err = orig_err is None or bool(getattr(orig_err, "closed", False))
    try:
        if not replace_out and _stdout_fd_broken(orig_out):
            _silence_broken_stdout(orig_out)
            return 1
        if replace_out:
            sys.stdout = _MissingStdout()  # type: ignore[assignment]
        if replace_err:
            sys.stderr = _NullStderr()  # type: ignore[assignment]
        code = int(cli.main(list(raw_args)))
        if sys.stdout is not orig_out or orig_out is None:
            return code
        if getattr(orig_out, "closed", False):
            return code
        orig_out.flush()
        if _stdout_fd_broken(orig_out):
            _silence_broken_stdout(orig_out)
            return 1
        return code
    except KeyboardInterrupt:
        return 130
    except (BrokenPipeError, OSError, ValueError):
        _silence_broken_stdout(orig_out)
        return 1
    except UnicodeEncodeError:
        return 1
    finally:
        if replace_out:
            sys.stdout = orig_out
        if replace_err:
            sys.stderr = orig_err


if __name__ == "__main__":
    raise SystemExit(run())
