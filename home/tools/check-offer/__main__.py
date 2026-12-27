"""Directory and package entrypoint for `python3 home/tools/check-offer`."""
from __future__ import annotations

from collections.abc import Sequence
import importlib.util
import os
from pathlib import Path
import sys


def _repair_preclosed_stdio() -> None:
    for target_fd, flags in ((1, os.O_WRONLY), (2, os.O_WRONLY)):
        try:
            os.fstat(target_fd)
            continue
        except OSError:
            pass
        devnull = -1
        try:
            devnull = os.open(os.devnull, flags)
            if devnull != target_fd:
                os.dup2(devnull, target_fd)
        except OSError:
            pass
        finally:
            if devnull >= 0 and devnull != target_fd:
                try:
                    os.close(devnull)
                except OSError:
                    pass


def _silence_stdout(stream: object) -> None:
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or fd < 0:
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


def _load_run_module():
    if __package__:
        from . import run as pkg_run  # type: ignore[attr-defined]

        return pkg_run
    run_path = Path(__file__).resolve().parent / "run.py"
    spec = importlib.util.spec_from_file_location("teeny_check_offer_tool_run", run_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {run_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(argv: Sequence[str] | None = None) -> int:
    try:
        _repair_preclosed_stdio()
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
        out = sys.stdout
        try:
            rc = int(mod.main(args))
        except SystemExit as exc:
            rc = 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
        except BrokenPipeError:
            _silence_stdout(out)
            return 1
        if out is not None and not getattr(out, "closed", False):
            try:
                out.flush()
            except (BrokenPipeError, OSError):
                _silence_stdout(out)
                return 1
        return rc
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(run())
