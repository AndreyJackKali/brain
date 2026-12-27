"""Regression tests for dripsplan.cli closed stdio streams and whitespace/filler config paths."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from teeny_hands.dripsplan import cli

GOOD_YAML = "recipient: teeny\nnote: test\nentries:\n  - tiny-terminal/refusal-ledger\nweights: [100]\n"
BAD_YAML = "entries:\n  - not-a-slug\nweights: [100]\n"


class DripsplanCliClosedStreamsAndPathsTest(unittest.TestCase):
    def test_closed_stdout_and_closed_stderr_do_not_raise_value_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good_cfg = Path(tmp) / "good.yaml"
            good_cfg.write_text(GOOD_YAML, encoding="utf-8")
            bad_cfg = Path(tmp) / "bad.yaml"
            bad_cfg.write_text(BAD_YAML, encoding="utf-8")

            for argv in (["--help"], ["validate", str(good_cfg)], ["emit", str(good_cfg)]):
                closed_out = io.StringIO()
                closed_out.close()
                with contextlib.redirect_stdout(closed_out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(cli.main(argv), 1)

            for argv, expected in (
                (None, 2),
                ([], 2),
                (["validate"], 2),
                (["validate", ""], 1),
                (["validate", str(bad_cfg)], 1),
            ):
                closed_err = io.StringIO()
                closed_err.close()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(closed_err):
                    self.assertEqual(cli.main(argv), expected)  # type: ignore[arg-type]

    def test_rejects_whitespace_only_and_invisible_filler_config_paths(self) -> None:
        for bad_path in (" ", "   ", "\u3164", "good\u3164.yaml", "\uffa0", "\u2800", "\ufe0f", "\u0301"):
            for verb in ("validate", "emit"):
                with self.subTest(verb=verb, path=repr(bad_path)):
                    out = io.StringIO()
                    err = io.StringIO()
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = cli.main([verb, bad_path])
                    self.assertEqual(code, 1)
                    self.assertEqual(out.getvalue(), "")
                    self.assertEqual(err.getvalue().splitlines(), ["error: invalid config path"])


if __name__ == "__main__":
    unittest.main()
