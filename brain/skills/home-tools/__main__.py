"""CLI and directory entrypoint (`python3 brain/skills/home-tools`) for `home/tools/<name>/`."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import importlib.util
import io
import os
from pathlib import Path
import re
import select
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TOOLS_DIR = REPO_ROOT / "home" / "tools"
TOOL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")
BOX_ARG_RE = re.compile(r"^[A-Za-z0-9._=:@,+/-]{1,64}\Z")
_ENTRIES = ("run.py", "run.sh", "run")
_MAX_ARGV = 256
_MAX_BOX_ARGS = 8
_MAX_ARG_LEN = 16_384


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails at the CLI boundary."""


class _BoundaryStream:
    def __init__(self, stream: object, *, binary: bool = False) -> None:
        self._stream = stream
        self._errs = (BrokenPipeError, OSError, ValueError) if binary else (BrokenPipeError, OSError, UnicodeEncodeError, ValueError)

    def write(self, data: object) -> int:
        try:
            return self._stream.write(data)  # type: ignore[attr-defined]
        except self._errs as exc:
            raise _StdoutBoundaryError from exc

    def writelines(self, lines: object) -> None:
        try:
            self._stream.writelines(lines)  # type: ignore[attr-defined]
        except self._errs as exc:
            raise _StdoutBoundaryError from exc

    def flush(self) -> None:
        try:
            self._stream.flush()  # type: ignore[attr-defined]
        except self._errs as exc:
            raise _StdoutBoundaryError from exc

    @property
    def buffer(self) -> object:
        return _BoundaryStream(getattr(self._stream, "buffer"), binary=True)

    @property
    def raw(self) -> object:
        return _BoundaryStream(getattr(self._stream, "raw"), binary=True)

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


_BoundaryStdout = _BoundaryStream


def _has_unsafe_char(value: str) -> bool:
    for ch in value:
        c = ord(ch)
        if c <= 0x1F or 0x7F <= c <= 0x9F or 0x200B <= c <= 0x200F or 0x202A <= c <= 0x202E or 0x2060 <= c <= 0x2069 or c == 0xFEFF or 0xD800 <= c <= 0xDFFF:
            return True
    return False


def _emit_stderr(msg: object) -> None:
    err = sys.stderr
    if err is None:
        return
    try:
        if not getattr(err, "closed", False):
            err.write(f"{msg}\n")
            err.flush()
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        pass


def _stdout_broken(stream: object) -> bool:
    if stream is None:
        return True
    try:
        if bool(getattr(stream, "closed", False)):
            return True
    except ValueError:
        return True
    if isinstance(stream, io.TextIOWrapper):
        try:
            _ = stream.buffer
        except ValueError:
            return True
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, io.UnsupportedOperation):
        return not callable(getattr(stream, "write", None))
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
        if any(ev & (select.POLLERR | select.POLLNVAL) for _, ev in poller.poll(0)):
            return True
    return False


def _normalize_system_exit(exc: SystemExit) -> int:
    code = exc.code
    if code is None or code is False:
        return 0
    if code is True:
        return 1
    if isinstance(code, int):
        return code
    _emit_stderr(code)
    return 1


def _resolve_tools_root(root: Path | str | None) -> Path:
    base = DEFAULT_TOOLS_DIR if root is None else Path(root)
    if base.is_symlink():
        raise LookupError(f"refusing symlinked tools root: {base}")
    resolved = base.resolve()
    if not resolved.is_dir():
        raise LookupError(f"tools root is not a directory: {base}")
    return resolved


def resolve_tool_entry(name: str, root: Path | str | None = None) -> Path:
    tools_root = _resolve_tools_root(root)
    if not isinstance(name, str) or not TOOL_NAME_RE.fullmatch(name):
        raise ValueError(f"invalid tool name: {name!r}")
    folder = tools_root / name
    if folder.is_symlink() or not folder.is_dir():
        raise LookupError(f"unknown or symlinked tool: {name}")
    folder_real = folder.resolve()
    try:
        folder_real.relative_to(tools_root)
    except ValueError as exc:
        raise LookupError(f"tool directory escapes root: {name}") from exc
    for entry in _ENTRIES:
        candidate = folder / entry
        if candidate.is_symlink() or not candidate.is_file():
            continue
        candidate_real = candidate.resolve()
        try:
            candidate_real.relative_to(folder_real)
        except ValueError:
            continue
        return candidate_real
    raise LookupError(f"tool has no valid entrypoint: {name}")


def discover_tools(root: Path | str | None = None) -> tuple[str, ...]:
    tools_root = _resolve_tools_root(root)
    names: list[str] = []
    for item in sorted(tools_root.iterdir(), key=lambda p: p.name):
        if item.is_symlink() or not item.is_dir() or not TOOL_NAME_RE.fullmatch(item.name):
            continue
        try:
            resolve_tool_entry(item.name, tools_root)
        except (LookupError, ValueError):
            continue
        names.append(item.name)
    return tuple(names)


def _execute_entry(entry: Path, tool_args: list[str]) -> int:
    if entry.name == "run.py":
        spec = importlib.util.spec_from_file_location(f"_home_tool_{entry.parent.name}", entry)
        if spec is None or spec.loader is None:
            raise LookupError(f"unable to load python tool: {entry}")
        mod = importlib.util.module_from_spec(spec)
        saved_argv = sys.argv[:]
        saved_path = sys.path[:]
        try:
            sys.argv = [str(entry), *tool_args]
            sys.path.insert(0, str(entry.parent))
            spec.loader.exec_module(mod)
            main_fn = getattr(mod, "main", None)
            if callable(main_fn):
                res = main_fn(tool_args) if main_fn.__code__.co_argcount >= 1 else main_fn()
                if isinstance(res, bool):
                    return 1 if res else 0
                return int(res) if isinstance(res, int) else 0
            return 0
        finally:
            sys.argv = saved_argv
            sys.path[:] = saved_path
    cmd = ["sh", str(entry), *tool_args] if entry.name == "run.sh" else [str(entry), *tool_args]
    proc = subprocess.run(cmd, check=False)
    return int(proc.returncode)


def main(argv: Sequence[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    if isinstance(raw, (str, bytes, bytearray, memoryview, range, Mapping)) or not isinstance(raw, Sequence) or len(raw) > _MAX_ARGV:
        _emit_stderr("home-tools: invalid argv")
        return 2
    args: list[str] = []
    for item in raw:
        if not isinstance(item, str) or len(item) > _MAX_ARG_LEN or _has_unsafe_char(item):
            _emit_stderr("home-tools: invalid argument token")
            return 2
        args.append(item)
    if _stdout_broken(sys.stdout):
        _emit_stderr("home-tools: stdout is unavailable")
        return 1

    root: Path | None = None
    box_args_only = False
    idx = 0
    while idx < len(args) and args[idx].startswith("--"):
        flag = args[idx]
        if flag == "--":
            idx += 1
            break
        if flag == "--box-args":
            box_args_only = True
            idx += 1
        elif flag == "--root" and idx + 1 < len(args):
            root = Path(args[idx + 1])
            idx += 2
        elif flag in ("--list", "--check", "--help"):
            break
        else:
            _emit_stderr(f"home-tools: invalid option {flag}")
            return 2

    rest = args[idx:]
    saved_stdout = sys.stdout
    proxy = _BoundaryStdout(saved_stdout)
    sys.stdout = proxy  # type: ignore[assignment]
    try:
        if not rest or rest == ["--help"]:
            proxy.write("usage: python3 brain/skills/home-tools [--root DIR] [--box-args] (--list | --check | <tool> [args...])\n")
            proxy.flush()
            return 0
        if rest == ["--list"]:
            for name in discover_tools(root):
                proxy.write(f"{name}\n")
            proxy.flush()
            return 0
        if rest == ["--check"]:
            tools = discover_tools(root)
            proxy.write(f"ok ({len(tools)} tools)\n")
            proxy.flush()
            return 0
        tool_name, tool_args = rest[0], rest[1:]
        if box_args_only:
            if len(tool_args) > _MAX_BOX_ARGS or any(not BOX_ARG_RE.fullmatch(a) or a.startswith("-") or ".." in a for a in tool_args):
                _emit_stderr("home-tools: arguments violate bin/box plain-word policy")
                return 2
        entry = resolve_tool_entry(tool_name, root)
        rc = _execute_entry(entry, tool_args)
        proxy.flush()
        return rc
    except _StdoutBoundaryError:
        return 1
    except KeyboardInterrupt:
        return 130
    except SystemExit as exc:
        return _normalize_system_exit(exc)
    except (LookupError, ValueError) as exc:
        _emit_stderr(f"home-tools: {exc}")
        return 2
    finally:
        sys.stdout = saved_stdout


if __name__ == "__main__":
    raise SystemExit(main())
