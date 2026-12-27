"""hands/dripsplan: plan and validate a Drips funding config, offline.

v1 is config-layer only: it reads a config, validates it, and emits the
ordered call plan a signer would run. It never signs, never touches the
network, and never reads a key. Drips facts beyond this file (npm package
name, split-weight unit) are unverified, so the SDK stays out by design.

  config   read and validate a Drips config (YAML or JSON)
  plan     the ordered calls: create the Drip List, set splits, fund
  cli      validate, emit
"""
from __future__ import annotations

from collections.abc import Sequence
import importlib
import itertools
import sys
from typing import Any

_SUBMODULES = ("cli", "config", "plan")
__all__ = ["cli", "config", "emit", "main", "plan", "validate"]
_MAX_ARGV_LEN = 16


def __getattr__(name: str) -> Any:
    if name in _SUBMODULES:
        mod = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def validate(doc: Any, source: Any = "<config>") -> dict[str, Any]:
    """Validate an already-parsed Drips config mapping via `dripsplan.config`."""
    from . import config as _config
    from . import plan as _plan

    label = _plan._clean_source(source)
    return _config.validate(doc, label)


def emit(path: Any, source: Any = None) -> dict[str, Any]:
    """Read, validate, and emit the deterministic call plan for `path`."""
    from . import plan as _plan

    return _plan.plan(path, source=source)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the `dripsplan` CLI on a general argument sequence."""
    from . import cli as _cli

    if argv is None:
        return _cli.main(sys.argv[1:])
    if isinstance(argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(argv, Sequence):
        return _cli.main(None)
    bounded = list(itertools.islice(argv, _MAX_ARGV_LEN + 1))
    if len(bounded) > _MAX_ARGV_LEN:
        return _cli.main(None)
    return _cli.main(bounded)
