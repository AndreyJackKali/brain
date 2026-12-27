"""Directory and package entrypoint for `python3 brain/skills/own-model/embryo`."""
from __future__ import annotations

from collections.abc import Sequence
import importlib.util
import os
from pathlib import Path
import sys

_SUBCOMMANDS: dict[str, str] = {
    "sample": "sample.py",
    "story": "story.py",
    "make-release": "make_release.py",
    "make_release": "make_release.py",
    "train": "train.py",
}
_USAGE = "usage: embryo <sample|story|make-release|train> [args...]"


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


def _write_line(stream: object, text: str) -> bool:
    if stream is None or getattr(stream, "closed", False):
        return False
    try:
        stream.write(text + "\n")  # type: ignore[attr-defined]
        stream.flush()  # type: ignore[attr-defined]
        return True
    except (BrokenPipeError, OSError, ValueError):
        return False


def _load_submodule(filename: str):
    here = Path(__file__).resolve().parent
    here_str = str(here)
    if here_str not in sys.path:
        sys.path.insert(0, here_str)
    target = here / filename
    spec = importlib.util.spec_from_file_location(f"teeny_embryo_{target.stem}", target)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {target}")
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
            _write_line(sys.stderr, _USAGE)
            return 2
        else:
            args = list(argv)

        if not args:
            _write_line(sys.stderr, _USAGE)
            return 2
        cmd, rest = args[0], args[1:]
        if cmd in ("-h", "--help"):
            if not _write_line(sys.stdout, _USAGE):
                _silence_stdout(sys.stdout)
                return 1
            return 0
        filename = _SUBCOMMANDS.get(cmd)
        if filename is None:
            _write_line(sys.stderr, f"embryo: unknown command {cmd!r}\n{_USAGE}")
            return 2
        if filename == "train.py" and rest:
            _write_line(sys.stderr, "embryo train takes no positional arguments (configure via environment)")
            return 2

        mod = _load_submodule(filename)
        try:
            if filename == "make_release.py":
                mod.cli(rest)
                rc = 0
            elif filename == "train.py":
                mod.main()
                rc = 0
            else:
                res = mod.main(rest)
                rc = 0 if res is None else int(res)
        except SystemExit as exc:
            if exc.code is None:
                rc = 0
            elif isinstance(exc.code, int):
                rc = exc.code
            else:
                _write_line(sys.stderr, str(exc.code))
                rc = 1

        out = sys.stdout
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
