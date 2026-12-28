"""Registry and safe in-process runner for Teeny's shipped home/tools/<name>/ packages."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import importlib.util
import inspect
import io
import itertools
import os
from pathlib import Path
import re
import select
import sys
from types import ModuleType

TOOLS_DIR = Path(__file__).resolve().parent / "tools"
TOOL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_ENTRYPOINTS = ("run.py", "run.sh", "run")
_MAX_ARGV = 256
_MAX_ARG_LEN = 16_384


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails while running a tool."""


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


def _is_within(child: Path, root: Path) -> bool:
    try:
        child.resolve(strict=True).relative_to(root.resolve(strict=True))
        return True
    except (OSError, ValueError):
        return False


def resolve_tool(name: str, *, root: Path | None = None) -> Path:
    """Resolve a validated tool directory strictly contained within `root` (default `home/tools`)."""
    if not isinstance(name, str) or not TOOL_NAME_RE.match(name):
        raise ValueError(f"invalid tool name: {name!r}")
    base = (TOOLS_DIR if root is None else Path(root)).resolve(strict=True)
    candidate = base / name
    if candidate.is_symlink() or not candidate.is_dir() or not _is_within(candidate, base):
        raise LookupError(f"unknown tool: {name!r}")
    for entry in _ENTRYPOINTS:
        ep = candidate / entry
        if not ep.is_symlink() and ep.is_file() and _is_within(ep, candidate):
            return candidate
    raise LookupError(f"tool {name!r} has no valid entrypoint")


def list_tools(*, root: Path | None = None) -> tuple[str, ...]:
    """Return sorted names of valid tools shipped under `root` (default `home/tools`)."""
    base = (TOOLS_DIR if root is None else Path(root)).resolve(strict=True)
    found: list[str] = []
    for child in sorted(base.iterdir(), key=lambda p: p.name):
        if not TOOL_NAME_RE.match(child.name):
            continue
        try:
            resolve_tool(child.name, root=base)
        except (LookupError, ValueError):
            continue
        found.append(child.name)
    return tuple(found)


def load_tool(name: str, *, root: Path | None = None) -> ModuleType:
    """Load a Python tool's `run.py` module from its validated directory."""
    tool_dir = resolve_tool(name, root=root)
    run_py = tool_dir / "run.py"
    if run_py.is_symlink() or not run_py.is_file() or not _is_within(run_py, tool_dir):
        raise LookupError(f"tool {name!r} does not have a Python run.py entrypoint")
    mod_name = f"teeny_home_tools_{name.replace('-', '_')}_run"
    spec = importlib.util.spec_from_file_location(mod_name, run_py)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {run_py}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_tool(
    name: str,
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    root: Path | None = None,
) -> int:
    """Run a Python `home/tools/<name>/run.py` tool in-process with stdio and env isolation."""
    try:
        out = sys.stdout
        if _stdout_fd_broken(out):
            return 1
        try:
            resolve_tool(name, root=root)
        except (LookupError, ValueError):
            return 1
        raw_argv: object = ([] if argv is None else argv)
        if isinstance(raw_argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(raw_argv, Sequence):
            return 1
        args = list(itertools.islice(iter(raw_argv), _MAX_ARGV + 1))
        if len(args) > _MAX_ARGV or not all(
            isinstance(arg, str) and len(arg) <= _MAX_ARG_LEN and "\x00" not in arg for arg in args
        ):
            return 1
        if env is not None:
            if not isinstance(env, Mapping) or not all(
                isinstance(k, str) and k != "" and "=" not in k and isinstance(v, str)
                and "\x00" not in k and "\x00" not in v
                for k, v in env.items()
            ):
                return 1
        try:
            module = load_tool(name, root=root)
        except (ImportError, LookupError, ValueError):
            return 1
        entry = getattr(module, "main", None)
        if not callable(entry):
            return 1
        sig = inspect.signature(entry)
        accepts_argv = any(
            p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
            for p in sig.parameters.values()
        )
        proxy = _BoundaryStdout(out)
        wrapped = sys.stdout is out
        saved_argv = list(sys.argv) if isinstance(sys.argv, list) else sys.argv
        saved_env = os.environ.copy() if env is not None else None
        if wrapped:
            sys.stdout = proxy  # type: ignore[assignment]
        try:
            if env is not None:
                requested_env = dict(env)
                os.environ.clear()
                os.environ.update(requested_env)
            sys.argv = [str(module.__file__ or name), *args]
            res = entry(args) if accepts_argv else entry()
            code = 0 if res is None else int(res)
        except _StdoutBoundaryError:
            return 1
        except SystemExit as exc:
            if exc.code is None:
                code = 0
            elif isinstance(exc.code, bool):
                code = int(exc.code)
            elif isinstance(exc.code, int):
                code = exc.code
            else:
                if sys.stderr is not None and not getattr(sys.stderr, "closed", False):
                    try:
                        print(exc.code, file=sys.stderr)
                    except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError):
                        pass
                code = 1
        finally:
            if isinstance(saved_argv, list):
                sys.argv = saved_argv
            if saved_env is not None:
                os.environ.clear()
                os.environ.update(saved_env)
            if wrapped and sys.stdout is proxy:
                sys.stdout = out  # type: ignore[assignment]
        if getattr(out, "closed", False):
            return 1
        try:
            out.flush()
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError):
            return 1
        return code
    except KeyboardInterrupt:
        return 130


__all__ = [
    "TOOLS_DIR",
    "TOOL_NAME_RE",
    "list_tools",
    "load_tool",
    "resolve_tool",
    "run_tool",
]
