"""hands/chan: 4chan, read only (docs/hands.md, "chan").

Teeny never posts to 4chan: its API (https://github.com/4chan/4chan-API) is
read only and needs no key. What it reads there is raw material for the
backroom and the studio: an anonymous stranger's conspiracy, theory or
premise, to collide with an idea of Teeny's own. It is never a fact, never
quoted, never credited.

  client  where the API is, the boards Teeny may read, and the one-a-second pace
  reads   the read verbs, through the read cache (`chan_cache`); 4chan's HTML as
          text; every post screened by the guard's lexicon before it leaves
  cli     the verbs
"""
from __future__ import annotations

import sys
from typing import Any

__all__ = ["boards", "catalog", "main", "sparks", "thread"]

_MAX_SEED_LEN = 128


def _has_control_or_surrogate(value: str) -> bool:
    return any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F or 0xD800 <= ord(ch) <= 0xDFFF
        for ch in value
    )


def _require_int_in_range(value: Any, low: int, high: int, name: str) -> int:
    from .. import hand

    if isinstance(value, bool) or not isinstance(value, int) or not (low <= value <= high):
        raise hand.HandError(f"{name} is {low}..{high}")
    return value


def _clean_boards(boards_value: Any) -> str | None:
    from .. import hand

    if boards_value is None:
        return None
    if (
        not isinstance(boards_value, str)
        or not boards_value.strip()
        or _has_control_or_surrogate(boards_value)
        or not boards_value.isprintable()
    ):
        raise hand.HandError("boards must name one or more comma-separated printable boards")
    parts = [part.strip() for part in boards_value.split(",")]
    if any(not part for part in parts):
        raise hand.HandError("boards must not contain empty board entries")
    return ",".join(parts)


def _clean_seed(seed: Any) -> str | None:
    from .. import hand

    if seed is None:
        return None
    if (
        not isinstance(seed, str)
        or not seed
        or not seed.strip()
        or len(seed) > _MAX_SEED_LEN
        or _has_control_or_surrogate(seed)
        or not seed.isprintable()
    ):
        raise hand.HandError(f"seed is 1..{_MAX_SEED_LEN} printable characters")
    return seed


def boards() -> dict[str, Any]:
    from . import reads

    return reads.boards()


def catalog(board: Any, max_results: int = 15, *, api: Any = None) -> dict[str, Any]:
    from . import reads

    limit = _require_int_in_range(max_results, 1, 50, "max_results")
    return reads.catalog(board, limit, api=api)


def thread(board: Any, no: Any, max_posts: int = 20, *, api: Any = None) -> dict[str, Any]:
    from . import reads

    limit = _require_int_in_range(max_posts, 1, 100, "max_posts")
    return reads.thread(board, no, limit, api=api)


def sparks(
    boards_value: str | None = None,
    max_results: int = 3,
    seed: str | None = None,
    *,
    per_board: int = 40,
    api: Any = None,
) -> dict[str, Any]:
    from . import reads

    clean_b = _clean_boards(boards_value)
    limit = _require_int_in_range(max_results, 1, 20, "max_results")
    clean_s = _clean_seed(seed)
    pool_limit = _require_int_in_range(per_board, 1, 200, "per_board")
    return reads.sparks(clean_b, limit, seed=clean_s, per_board=pool_limit, api=api)


def main(argv: list[str] | None = None) -> int:
    from . import cli

    return cli.main(sys.argv[1:] if argv is None else argv)
