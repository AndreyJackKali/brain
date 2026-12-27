"""Regression tests for hands/lib/teeny_hands/dripsplan/cli.py argv validation, path hygiene, and -- separator."""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from teeny_hands.dripsplan import cli

GOOD_YAML = "recipient: teeny\nnote: test\nentries:\n  - tiny-terminal/refusal-ledger\nweights: [100]\n"


class DripsplanCliArgvAndPathsTest(unittest.TestCase):
    def run_cli(self, argv: object, *, strict_stderr: bool = False) -> tuple[int, str, str]:
        out = io.StringIO()
        raw_err = io.BytesIO()
        err = io.TextIOWrapper(raw_err, encoding="utf-8", errors="strict") if strict_stderr else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)  # type: ignore[arg-type]
        if strict_stderr:
            err.flush()
            err_text = raw_err.getvalue().decode("utf-8")
        else:
            err_text = err.getvalue()  # type: ignore[attr-defined]
        return code, out.getvalue(), err_text

    def test_rejects_non_sequence_or_non_string_argv_and_surrogate_verbs_with_exit_2(self) -> None:
        for bad_argv in ("validate", b"validate", None, 123, [None], ["validate", None], ["\udcff"]):
            with self.subTest(argv=repr(bad_argv)):
                code, out, err = self.run_cli(bad_argv, strict_stderr=True)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("usage:", err)

    def test_rejects_empty_control_newline_or_surrogate_paths_without_multiline_forging(self) -> None:
        for bad_path in (
            "",
            "missing.yaml\nok: forged: 1 entries, weights sum to 100",
            "missing.yaml\rerror: forged",
            "bad\x00path.yaml",
            "bad\x1b[31m.yaml",
            "bad\udcff.yaml",
        ):
            for verb in ("validate", "emit"):
                with self.subTest(verb=verb, path=repr(bad_path)):
                    code, out, err = self.run_cli([verb, bad_path], strict_stderr=True)
                    self.assertEqual(code, 1)
                    self.assertEqual(out, "")
                    lines = err.splitlines()
                    self.assertEqual(len(lines), 1)
                    self.assertTrue(lines[0].startswith("error:"))

    def test_supports_double_dash_separator_for_dash_prefixed_config_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dash_file = Path(tmp) / "--help"
            dash_file.write_text(GOOD_YAML, encoding="utf-8")
            with contextlib.chdir(tmp):
                code_v, out_v, err_v = self.run_cli(["validate", "--", "--help"])
                self.assertEqual(code_v, 0, err_v)
                self.assertIn("ok: --help: 1 entries, weights sum to 100", out_v)

                code_e, out_e, err_e = self.run_cli(["emit", "--", "--help"])
                self.assertEqual(code_e, 0, err_e)
                doc = json.loads(out_e.splitlines()[-1])
                self.assertEqual(doc["config"], "--help")

        for bad_dash in (["validate", "--"], ["validate", "--", "a.yaml", "b.yaml"], ["--", "validate", "a.yaml"]):
            with self.subTest(argv=bad_dash):
                code, _, err = self.run_cli(bad_dash)
                self.assertEqual(code, 2)
                self.assertIn("usage:", err)


if __name__ == "__main__":
    unittest.main()
