"""The chart hand: candles of the token Teeny holds in, a PNG and the numbers a post may quote out."""
from __future__ import annotations

from collections.abc import Sequence
import itertools
import os
import stat
import sys
from pathlib import Path
from typing import Any
import unicodedata

__all__ = ["DAYS", "DEFAULT_COIN", "draw", "fetch", "main", "path_for", "read", "rows"]

DEFAULT_COIN = "tiny-humans-ai"
DAYS = (1, 7, 14, 30, 90, 180, 365)
_MAX_COIN_LEN = 64
_MAX_ARGV_LEN = 32
_MAX_PATH_LEN = 4096
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


def _has_control_or_invisible(value: str) -> bool:
    if not value.isprintable():
        return True
    for ch in value:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            code < 0x20
            or 0x7F <= code <= 0x9F
            or 0xD800 <= code <= 0xDFFF
            or ch in _INVISIBLE_FILLERS
            or 0xFE00 <= code <= 0xFE0F
            or 0xE0100 <= code <= 0xE01EF
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
        ):
            return True
    return False


def _has_trailing_dir_syntax(raw_path: str) -> bool:
    seps = ("/", os.sep) + ((os.altsep,) if os.altsep else ())
    if any(raw_path.endswith(sep) for sep in seps):
        return True
    stripped = raw_path.strip()
    if stripped in (".", ".."):
        return True
    return any(raw_path.endswith(f"{sep}.") or raw_path.endswith(f"{sep}..") for sep in seps)


def _has_any_symlink(target: Path, raw_path: str = "") -> bool:
    current = target
    seen: set[Path] = set()
    while current not in seen:
        seen.add(current)
        try:
            if current.is_symlink():
                return True
        except OSError:
            return True
        parent = current.parent
        if parent == current:
            break
        current = parent
    if raw_path and not target.is_absolute():
        try:
            anchor = Path.cwd()
        except OSError:
            return True
        walk = anchor
        normalized = raw_path.replace(os.altsep, "/") if os.altsep else raw_path
        for part in normalized.replace(os.sep, "/").split("/"):
            if not part or part == ".":
                continue
            walk = walk / part
            try:
                if walk.is_symlink():
                    return True
            except OSError:
                return True
    return False


def _clean_coin(coin: Any) -> str:
    from .. import hand

    if (
        not isinstance(coin, str)
        or not coin
        or len(coin) > _MAX_COIN_LEN
        or not all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in coin)
    ):
        raise hand.HandError("coin must be 1..64 ASCII letters, digits, - or _")
    return coin


def _clean_days(days: Any) -> int:
    from .. import hand

    if isinstance(days, bool) or not isinstance(days, int) or days not in DAYS:
        allowed = ", ".join(str(d) for d in DAYS)
        raise hand.HandError(f"days is one of {allowed}")
    return days


def fetch(coin: str = DEFAULT_COIN, days: int = 7) -> dict[str, Any]:
    from . import candles

    return candles.fetch(_clean_coin(coin), _clean_days(days))


def rows(coin: str = DEFAULT_COIN, days: int = 7) -> list[tuple]:
    from . import candles

    return candles.rows(_clean_coin(coin), _clean_days(days))


def path_for(coin: str = DEFAULT_COIN, days: int = 7) -> Path:
    from . import render as _render

    return _render.path_for(_clean_coin(coin), _clean_days(days))


def draw(candles_data: Any, path: str | os.PathLike[str]) -> dict[str, Any]:
    from .. import hand
    from . import render as _render

    if not isinstance(path, (str, os.PathLike)):
        raise hand.Refused("chart: invalid output path")
    try:
        raw_path = os.fspath(path)
    except (TypeError, ValueError):
        raise hand.Refused("chart: invalid output path") from None
    if (
        not isinstance(raw_path, str)
        or not raw_path.strip()
        or len(raw_path) > _MAX_PATH_LEN
        or _has_control_or_invisible(raw_path)
        or _has_trailing_dir_syntax(raw_path)
    ):
        raise hand.Refused("chart: invalid output path")
    target = Path(raw_path)
    if _has_any_symlink(target, raw_path):
        raise hand.Refused("chart: invalid output path")
    try:
        st = os.lstat(target)
    except FileNotFoundError:
        st = None
    except OSError:
        raise hand.Refused("chart: invalid output path") from None
    if st is not None and not stat.S_ISREG(st.st_mode):
        raise hand.Refused("chart: invalid output path")
    return _render.render(candles_data, target)


def read(coin: str = DEFAULT_COIN, days: int = 7) -> dict[str, Any]:
    clean_c = _clean_coin(coin)
    clean_d = _clean_days(days)
    fetched = fetch(clean_c, clean_d)
    drawn = draw(rows(clean_c, clean_d), path_for(clean_c, clean_d))
    return {**drawn, "coin": fetched["coin"], "days": fetched["days"]}


def main(argv: Sequence[str] | None = None) -> int:
    from . import cli

    raw_args: Any = sys.argv[1:] if argv is None else argv
    if isinstance(raw_args, (str, bytes, bytearray, memoryview, range)) or not isinstance(raw_args, Sequence):
        return cli.main(None)  # type: ignore[arg-type]
    try:
        bounded = list(itertools.islice(iter(raw_args), _MAX_ARGV_LEN + 1))
    except Exception:
        return cli.main(None)  # type: ignore[arg-type]
    if (
        len(bounded) > _MAX_ARGV_LEN
        or any(not isinstance(item, str) or _has_control_or_invisible(item) for item in bounded)
    ):
        return cli.main(None)  # type: ignore[arg-type]
    return cli.main(bounded)
