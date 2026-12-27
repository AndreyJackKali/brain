"""Package facade and isolated runner (`brain/skills/home-tools/__init__.py`) over `home/tools/<name>/`."""
from __future__ import annotations

import ast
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

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_TOOLS_DIR = REPO_ROOT / "home" / "tools"
TOOL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")
_ENTRIES = ("run.py", "run.sh", "run")
_MAX_ARGV = 256
_MAX_ARG_LEN = 16_384

__all__ = ["DEFAULT_TOOLS_DIR", "list_tools", "resolve_tool", "run_tool"]


class _StdoutBoundaryError(Exception):
    """Raised when writing or flushing sys.stdout fails while running a tool."""


class _BoundaryBinaryStream:
    def __init__(self, stream: object) -> None:
        self._stream = stream

    def write(self, data: object) -> int:
        try:
            return self._stream.write(data)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def writelines(self, lines: object) -> None:
        try:
            self._stream.writelines(lines)  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    def flush(self) -> None:
        try:
            self._stream.flush()  # type: ignore[attr-defined]
        except (BrokenPipeError, OSError, ValueError) as exc:
            raise _StdoutBoundaryError from exc

    @property
    def raw(self) -> object:
        return _BoundaryBinaryStream(getattr(self._stream, "raw"))

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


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

    @property
    def buffer(self) -> object:
        return _BoundaryBinaryStream(getattr(self._stream, "buffer"))

    def __getattr__(self, name: str) -> object:
        return getattr(self._stream, name)


def _is_closed(stream: object) -> bool:
    try:
        return bool(getattr(stream, "closed", False))
    except ValueError:
        return True


def _emit_stderr(message: object) -> None:
    err = sys.stderr
    if err is None:
        return
    try:
        if getattr(err, "closed", False):
            return
        err.write(f"{message}\n")
        err.flush()
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        pass


def _stdout_fd_broken(stream: object) -> bool:
    if stream is None or _is_closed(stream):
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


def resolve_tool(name: str, root: Path | str | None = None) -> Path:
    """Resolve `name` to its verified entrypoint file inside `root` without symlink escape."""
    tools_root = _resolve_root(root)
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


def list_tools(root: Path | str | None = None) -> tuple[str, ...]:
    """Return sorted valid tool names under `root` whose entrypoints pass symlink containment."""
    tools_root = _resolve_root(root)
    found: list[str] = []
    for child in sorted(tools_root.iterdir(), key=lambda p: p.name):
        if child.is_symlink() or not child.is_dir() or not TOOL_NAME_RE.fullmatch(child.name):
            continue
        try:
            resolve_tool(child.name, tools_root)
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


def _is_main_guard_test(node: ast.AST) -> bool:
    if (
        not isinstance(node, ast.Compare)
        or len(node.ops) != 1
        or not isinstance(node.ops[0], ast.Eq)
        or len(node.comparators) != 1
    ):
        return False
    left, right = node.left, node.comparators[0]
    return (
        isinstance(left, ast.Name)
        and left.id == "__name__"
        and isinstance(right, ast.Constant)
        and right.value == "__main__"
    ) or (
        isinstance(right, ast.Name)
        and right.id == "__name__"
        and isinstance(left, ast.Constant)
        and left.value == "__main__"
    )


def _has_main_guard(entry: Path) -> bool:
    try:
        tree = ast.parse(entry.read_bytes(), filename=str(entry))
    except (OSError, SyntaxError, ValueError):
        return False

    def _scan(stmts: list[ast.stmt]) -> bool:
        for stmt in stmts:
            if isinstance(stmt, ast.If):
                if _is_main_guard_test(stmt.test) or _scan(stmt.body) or _scan(stmt.orelse):
                    return True
            elif isinstance(stmt, ast.With) and _scan(stmt.body):
                return True
            elif isinstance(stmt, ast.Try):
                if (
                    _scan(stmt.body)
                    or any(_scan(h.body) for h in stmt.handlers)
                    or _scan(stmt.orelse)
                    or _scan(stmt.finalbody)
                ):
                    return True
        return False

    return _scan(tree.body)


def _path_within(candidate: str | Path, directory: Path) -> bool:
    try:
        Path(candidate).resolve().relative_to(directory)
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def _is_tool_module(module: object, tool_dir: Path) -> bool:
    if module is None:
        return True
    mod_file = getattr(module, "__file__", None)
    if isinstance(mod_file, str) and _path_within(mod_file, tool_dir):
        return True
    mod_paths = getattr(module, "__path__", None)
    if mod_paths is not None:
        try:
            for item in mod_paths:
                if isinstance(item, str) and _path_within(item, tool_dir):
                    return True
        except TypeError:
            pass
    return mod_file is None and mod_paths is None


def _local_import_names(tool_dir: Path, entry_name: str) -> set[str]:
    stdlib_names = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    names: set[str] = set()
    try:
        children = list(tool_dir.iterdir())
    except OSError:
        return names
    for child in children:
        if child.name == entry_name or child.name.startswith("."):
            continue
        if child.is_file() and child.suffix == ".py" and child.stem.isidentifier():
            if child.stem not in stdlib_names:
                names.add(child.stem)
        elif child.is_dir() and child.name.isidentifier():
            if child.name not in stdlib_names:
                names.add(child.name)
    return names


def _execute_entry(entry: Path, tool_args: list[str], env_snap: dict[str, str] | None) -> int:
    if entry.name == "run.py":
        tool_dir = entry.parent.resolve()
        has_guard = _has_main_guard(entry)
        mod_name = "__main__" if has_guard else f"_teeny_home_tools_skill_{entry.parent.name.replace('-', '_')}"
        saved_argv = list(sys.argv)
        saved_path = list(sys.path)
        saved_env = dict(os.environ)
        saved_modules = dict(sys.modules)
        local_names = _local_import_names(tool_dir, entry.name)
        try:
            for existing_key in list(sys.modules):
                if existing_key.split(".", 1)[0] in local_names:
                    sys.modules.pop(existing_key, None)
            if env_snap is not None:
                os.environ.clear()
                os.environ.update(env_snap)
            sys.argv = [str(entry), *tool_args]
            sys.path.insert(0, str(tool_dir))
            spec = importlib.util.spec_from_file_location(mod_name, entry)
            if spec is None or spec.loader is None:
                return 1
            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module
            spec.loader.exec_module(module)
            if has_guard:
                return 0
            fn = getattr(module, "main", None)
            if callable(fn):
                sig = inspect.signature(fn)
                params = list(sig.parameters.values())
                accepts_args = any(
                    p.kind
                    in (
                        inspect.Parameter.POSITIONAL_ONLY,
                        inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        inspect.Parameter.VAR_POSITIONAL,
                    )
                    for p in params
                )
                ret = fn(list(tool_args)) if accepts_args else fn()
                return _normalize_exit(ret)
            return 0
        finally:
            sys.argv = saved_argv
            sys.path[:] = saved_path
            os.environ.clear()
            os.environ.update(saved_env)
            for mod_key, mod_obj in list(sys.modules.items()):
                if mod_key in saved_modules:
                    sys.modules[mod_key] = saved_modules[mod_key]
                elif mod_key == mod_name or _is_tool_module(mod_obj, tool_dir):
                    sys.modules.pop(mod_key, None)
            for mod_key, prev_mod in saved_modules.items():
                if mod_key not in sys.modules:
                    sys.modules[mod_key] = prev_mod

    cmd = ["bash", str(entry), *tool_args] if entry.name == "run.sh" else [str(entry), *tool_args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env_snap, check=False)
    except (OSError, UnicodeDecodeError) as exc:
        _emit_stderr(exc)
        return 1
    if proc.stdout:
        sys.stdout.write(proc.stdout)
    if proc.stderr:
        _emit_stderr(proc.stderr.rstrip("\n"))
    if proc.returncode < 0:
        return 128 + (-proc.returncode)
    return proc.returncode


def run_tool(
    name: str,
    argv: Sequence[str] | None = None,
    *,
    root: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    """Execute shipped `home/tools/<name>/` safely with env, module, and fd1 guards."""
    try:
        out = sys.stdout
        if _stdout_fd_broken(out):
            return 1

        if argv is None:
            raw_iter: Sequence[str] = ()
        elif isinstance(argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(argv, Sequence):
            return 1
        else:
            raw_iter = argv

        tool_args: list[str] = []
        for item in itertools.islice(raw_iter, _MAX_ARGV + 1):
            if not isinstance(item, str) or "\x00" in item or len(item) > _MAX_ARG_LEN:
                return 1
            tool_args.append(item)
        if len(tool_args) > _MAX_ARGV:
            return 1

        try:
            env_snap = _snapshot_env(env)
        except ValueError:
            return 1

        try:
            entry = resolve_tool(name, root=root)
        except (LookupError, ValueError) as exc:
            _emit_stderr(exc)
            return 2

        boundary = _BoundaryStdout(out)
        try:
            sys.stdout = boundary  # type: ignore[assignment]
            code = _execute_entry(entry, tool_args, env_snap)
        except SystemExit as exc:
            code = _normalize_exit(exc.code)
        except _StdoutBoundaryError:
            return 1
        finally:
            sys.stdout = out

        if _is_closed(out):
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
