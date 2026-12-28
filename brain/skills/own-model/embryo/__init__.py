"""Package facade and allowlisted submodule loader for brain/skills/own-model/embryo."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType

from .clean import (
    ADDRESS,
    CHAT_PROMPTS,
    DATED,
    EXPLICIT,
    HANDLE,
    HARM,
    HASHTAG,
    OPENER,
    PRICE,
    SMOL_SYSTEM,
    SYSTEM,
    VOCATIVE,
    explicit,
    first_line,
    first_sentence,
    harmful,
    keep,
    lr_at,
    sentences,
    setup,
    tidy,
    with_system,
)
from . import clean as _clean_module

_PACKAGE_DIR = Path(__file__).resolve().parent
SUBMODULES = ("clean", "make_release", "sample", "story", "train")
_ALLOWED = frozenset(SUBMODULES)


def load_submodule(name: str) -> ModuleType:
    """Load one of embryo's sibling scripts without leaking the package path onto sys.path."""
    if not isinstance(name, str) or name not in _ALLOWED:
        raise ValueError(f"unknown embryo submodule: {name!r}")
    if name == "clean":
        return _clean_module
    target = _PACKAGE_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{__name__}.{name}", target)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load embryo submodule {name!r}")
    module = importlib.util.module_from_spec(spec)
    had_clean = "clean" in sys.modules
    prev_clean = sys.modules.get("clean")
    had_path = str(_PACKAGE_DIR) in sys.path
    sys.modules["clean"] = _clean_module
    try:
        spec.loader.exec_module(module)
    finally:
        if not had_path:
            while str(_PACKAGE_DIR) in sys.path:
                sys.path.remove(str(_PACKAGE_DIR))
        if had_clean and prev_clean is not None:
            sys.modules["clean"] = prev_clean
        else:
            sys.modules.pop("clean", None)
    return module


__all__ = [
    "ADDRESS",
    "CHAT_PROMPTS",
    "DATED",
    "EXPLICIT",
    "HANDLE",
    "HARM",
    "HASHTAG",
    "OPENER",
    "PRICE",
    "SMOL_SYSTEM",
    "SUBMODULES",
    "SYSTEM",
    "VOCATIVE",
    "explicit",
    "first_line",
    "first_sentence",
    "harmful",
    "keep",
    "load_submodule",
    "lr_at",
    "sentences",
    "setup",
    "tidy",
    "with_system",
]
