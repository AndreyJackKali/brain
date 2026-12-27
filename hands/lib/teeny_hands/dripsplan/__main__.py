"""Entry point for `python -m teeny_hands.dripsplan`."""
from __future__ import annotations

from collections.abc import Sequence
import os
import sys
from typing import Any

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
        or not all(isinstance(item, str) for item in raw_args)
    ):
        _safe_stderr(_USAGE)
        return 2

    orig_out = sys.stdout
    orig_err = sys.stderr
    replace_out = orig_out is None
    replace_err = orig_err is None or bool(getattr(orig_err, "closed", False))
    try:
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
