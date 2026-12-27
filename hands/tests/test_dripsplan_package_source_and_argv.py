"""Regression tests for teeny_hands.dripsplan package source sanitization, broken PathLike handling, and sys.argv bounds."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
LIB = str(REPO / "hands" / "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

import teeny_hands.dripsplan as dripsplan  # noqa: E402
from teeny_hands.dripsplan import config  # noqa: E402


class _BrokenPath(os.PathLike[str]):
    def __fspath__(self) -> str:
        raise RuntimeError("boom in fspath")


class DripsplanPackageSourceAndArgvTest(unittest.TestCase):
    def test_validate_defaults_none_source_and_rejects_invisible_fillers_or_broken_pathlike(self) -> None:
        doc = {"entries": ["alice/repo"], "weights": [100]}
        validated = dripsplan.validate(doc, source=None)
        self.assertEqual(validated["weights"], [100])

        for bad_source in ("\u3164", "cfg\ufe0f.yaml", "cfg\u202e.yaml", "x" * 1025, _BrokenPath()):
            with self.subTest(source=bad_source):
                with self.assertRaises(config.ConfigError):
                    dripsplan.validate(doc, source=bad_source)

    def test_emit_converts_broken_pathlike_and_filler_paths_or_sources_into_config_error(self) -> None:
        with self.assertRaises(config.ConfigError):
            dripsplan.emit(_BrokenPath())
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "drips.json"
            cfg.write_text('{"entries":["alice/repo"],"weights":[100]}\n', encoding="utf-8")
            with self.assertRaises(config.ConfigError):
                dripsplan.emit(cfg, source=_BrokenPath())
            with self.assertRaises(config.ConfigError):
                dripsplan.emit(cfg, source="\u2800")

    def test_main_bounds_oversized_or_non_string_sys_argv_when_argv_is_none(self) -> None:
        with mock.patch.object(sys, "argv", ["dripsplan", *(["validate"] * 25)]):
            with mock.patch("teeny_hands.dripsplan.cli.main", wraps=dripsplan.cli.main) as spy:
                rc = dripsplan.main(None)
                self.assertEqual(rc, 2)
                spy.assert_called_once_with(None)

        with mock.patch.object(sys, "argv", ["dripsplan", 123]):  # type: ignore[list-item]
            self.assertEqual(dripsplan.main(None), 2)


if __name__ == "__main__":
    unittest.main()
