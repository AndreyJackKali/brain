"""CLI and directory entrypoint (`python3 -m home` / `python3 home`) for home/tools/<name>/ packages."""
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
import subprocess
import sys

DEFAULT_TOOLS_DIR = Path(__file__).resolve().parent / "tools"
TOOL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_ENTRIES = ("run.py", "run.sh", "run")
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


def _emit_stderr(message: object) -> None:
    err = sys.stderr
    if err is None or getattr(err, "closed", False):
        return
    try:
        err.write(f"{message}\n")
        err.flush()
    except (AttributeError, OSError, ValueError):
        pass


def _stdout_fd_broken(stream: object) -> bool:
    if stream is None or getattr(stream, "closed", False):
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
        for _, event in poller.poll(0):
            if event & (select.POLLERR | select.POLLNVAL):
                return True
    return False


def _resolve_root(root: Path | str | None) -> Path:
    base = DEFAULT_TOOLS_DIR if root is None else Path(root)
    if base.is_symlink():
        raise LookupError(f"refusing symlinked tools root: {base}")
    resolved = base.resolve()
    if not resolved.is_dir():
        raise LookupError(f"tools directory does not exist: {base}")
    return resolved


def _resolve_tool_entry(name: str, tools_root: Path) -> Path:
    if not isinstance(name, str) or not TOOL_NAME_RE.fullmatch(name):
        raise ValueError(f"invalid tool name: {name!r}")
    folder = tools_root / name
    if folder.is_symlink() or not folder.is_dir():
        raise LookupError(f"unknown or symlinked tool: {name}")
    folder_real = folder.resolve()
    try:
        folder_real.relative_to(tools_root)
    except ValueError as exc:
        raise LookupError(f"tool directory escapes tools root: {name}") from exc
    for entry_name in _ENTRIES:
        candidate = folder / entry_name
        if candidate.is_symlink() or not candidate.is_file():
            continue
        candidate_real = candidate.resolve()
        try:
            candidate_real.relative_to(folder_real)
        except ValueError:
            continue
        return candidate_real
    raise LookupError(f"tool has no valid entrypoint: {name}")


def _list_valid_tools(tools_root: Path) -> tuple[str, ...]:
    found: list[str] = []
    for child in sorted(tools_root.iterdir(), key=lambda p: p.name):
        if child.is_symlink() or not child.is_dir() or not TOOL_NAME_RE.fullmatch(child.name):
            continue
        try:
            _resolve_tool_entry(child.name, tools_root)
        except (LookupError, ValueError):
            continue
        found.append(child.name)
    return tuple(found)


def _snapshot_env(env: Mapping[str, str] | None) -> dict[str, str] | None:
    if env is None:
        return None
    if not isinstance(env, Mapping):
        raise ValueError("env must be a string mapping")
    snap: dict[str, str] = {}
    for k, v in dict(env).items():
        if not isinstance(k, str) or not isinstance(v, str) or not k or "=" in k or "\x00" in k or "\x00" in v:
            raise ValueError("invalid environment entry")
        snap[k] = v
    return snap


def _normalize_exit(raw_code: object) -> int:
    if raw_code is None:
        return 0
    if isinstance(raw_code, bool):
        return 1 if raw_code else 0
    if isinstance(raw_code, int):
        return int(raw_code)
    _emit_stderr(raw_code)
    return 1


def _execute_tool(entry: Path, tool_args: list[str], env_snap: dict[str, str] | None) -> int:
    if entry.name == "run.py":
        mod_name = f"_teeny_home_tool_{entry.parent.name.replace('-', '_')}"
        saved_argv = list(sys.argv)
        saved_path = list(sys.path)
        saved_env = dict(os.environ)
        had_mod = mod_name in sys.modules
        prev_mod = sys.modules.get(mod_name)
        try:
            if env_snap is not None:
                os.environ.clear()
                os.environ.update(env_snap)
            sys.argv = [str(entry), *tool_args]
            sys.path.insert(0, str(entry.parent))
            spec = importlib.util.spec_from_file_location(mod_name, entry)
            if spec is None or spec.loader is None:
                return 1
            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module
            spec.loader.exec_module(module)
            fn = getattr(module, "main", None)
            if callable(fn):
                sig = inspect.signature(fn)
                params = list(sig.parameters.values())
                accepts_args = any(
                    p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
                    for p in params
                )
                ret = fn(list(tool_args)) if accepts_args else fn()
                if isinstance(ret, bool):
                    return 1 if ret else 0
                return int(ret) if isinstance(ret, int) else 0
            return 0
        finally:
            sys.argv = saved_argv
            sys.path[:] = saved_path
            if env_snap is not None:
                os.environ.clear()
                os.environ.update(saved_env)
            if had_mod:
                sys.modules[mod_name] = prev_mod  # type: ignore[assignment]
            else:
                sys.modules.pop(mod_name, None)

    cmd = ["bash", str(entry), *tool_args] if entry.name == "run.sh" else [str(entry), *tool_args]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env_snap, check=False)
    if proc.stdout:
        sys.stdout.write(proc.stdout)
    if proc.stderr:
        _emit_stderr(proc.stderr.rstrip("\n"))
    return proc.returncode


def run(
    argv: Sequence[str] | None = None,
    *,
    root: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    """Execute the `home` CLI over shipped `home/tools/<name>/` packages safely."""
    try:
        out = sys.stdout
        if _stdout_fd_broken(out):
            return 1

        if argv is None:
            raw_iter: Sequence[str] = sys.argv[1:]
        elif isinstance(argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(argv, Sequence):
            return 1
        else:
            raw_iter = argv

        args: list[str] = []
        for item in itertools.islice(raw_iter, _MAX_ARGV + 1):
            if not isinstance(item, str) or "\x00" in item or len(item) > _MAX_ARG_LEN:
                return 1
            args.append(item)
        if len(args) > _MAX_ARGV:
            return 1

        try:
            env_snap = _snapshot_env(env)
        except ValueError:
            return 1

        try:
            tools_root = _resolve_root(root)
        except LookupError as exc:
            _emit_stderr(exc)
            return 2

        boundary = _BoundaryStdout(out)
        sys.stdout = boundary  # type: ignore[assignment]
        try:
            if not args or args[0] in ("--list", "list"):
                if len(args) > 1:
                    _emit_stderr("usage: python3 -m home [--list | --check <tool> | [run] <tool> [args...]]")
                    return 2
                for tool_name in _list_valid_tools(tools_root):
                    sys.stdout.write(f"{tool_name}\n")
                code = 0
            elif args[0] in ("--check", "check"):
                if len(args) != 2:
                    _emit_stderr("usage: python3 -m home --check <tool>")
                    return 2
                try:
                    entry = _resolve_tool_entry(args[1], tools_root)
                except (LookupError, ValueError) as exc:
                    _emit_stderr(exc)
                    return 2
                sys.stdout.write(f"{entry}\n")
                code = 0
            elif args[0] in ("-h", "--help"):
                sys.stdout.write("usage: python3 -m home [--list | --check <tool> | [run] <tool> [args...]]\n")
                code = 0
            else:
                if args[0] == "run":
                    if len(args) < 2:
                        _emit_stderr("usage: python3 -m home run <tool> [args...]")
                        return 2
                    target_name = args[1]
                    tool_args = args[2:]
                else:
                    target_name = args[0]
                    tool_args = args[1:]
                try:
                    entry = _resolve_tool_entry(target_name, tools_root)
                except (LookupError, ValueError) as exc:
                    _emit_stderr(exc)
                    return 2
                code = _execute_tool(entry, tool_args, env_snap)
        except SystemExit as exc:
            code = _normalize_exit(exc.code)
        except _StdoutBoundaryError:
            return 1
        finally:
            if sys.stdout is boundary:
                sys.stdout = out

        if getattr(out, "closed", False):
            return 1
        try:
            out.flush()
        except (BrokenPipeError, OSError, UnicodeEncodeError, ValueError):
            return 1
        if _stdout_fd_broken(out):
            return 1
        return code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(run())
