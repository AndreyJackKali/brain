"""Regression tests for story.cli bounded iterable argv, ASCII-locale stdout encoding fallback, and broken stdout pipes."""
from __future__ import annotations

import contextlib
import io
import itertools
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from teeny_hands.story import cli, store  # noqa: E402


class _BrokenStdout(io.TextIOBase):
    def write(self, _s: str) -> int:
        raise BrokenPipeError("stdout pipe closed")

    def flush(self) -> None:
        raise BrokenPipeError("stdout pipe closed")


class StoryCliStreamsAndIterablesTest(unittest.TestCase):
    def test_main_accepts_finite_generator_argv_and_rejects_unbounded_or_mapping_argv(self) -> None:
        out = io.StringIO()
        with mock.patch.object(store, "due", return_value={"due": []}) as m_due, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(token for token in ("due", "--days", "5"))  # type: ignore[arg-type]
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out.getvalue())["ok"])
        m_due.assert_called_once_with(5)

        out_inf = io.StringIO()
        with contextlib.redirect_stdout(out_inf), contextlib.redirect_stderr(io.StringIO()):
            code_inf = cli.main(itertools.repeat("state"))  # type: ignore[arg-type]
        self.assertEqual(code_inf, 1)
        self.assertEqual(json.loads(out_inf.getvalue()), {"ok": False, "error": "bad arguments to hands/story"})

        for bad in ({"state": 1}, b"state", bytearray(b"state")):
            out_bad = io.StringIO()
            with contextlib.redirect_stdout(out_bad), contextlib.redirect_stderr(io.StringIO()):
                code_bad = cli.main(bad)  # type: ignore[arg-type]
            self.assertEqual(code_bad, 1)
            self.assertEqual(json.loads(out_bad.getvalue()), {"ok": False, "error": "bad arguments to hands/story"})

    def test_ascii_encoded_stdout_emits_escaped_json_instead_of_blaming_bad_arguments(self) -> None:
        raw_out = io.BytesIO()
        ascii_out = io.TextIOWrapper(raw_out, encoding="ascii", errors="strict")
        sample = {"storylines": [{"key": "rent", "premise": "it\u2019s cold \u2014 pay the rack"}]}
        with mock.patch.object(store, "state", return_value=sample), \
                contextlib.redirect_stdout(ascii_out), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(["state"])
        ascii_out.flush()
        payload = json.loads(raw_out.getvalue().decode("ascii"))
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["storylines"][0]["premise"], "it\u2019s cold \u2014 pay the rack")

    def test_broken_stdout_pipe_returns_nonzero_without_raising(self) -> None:
        with mock.patch.object(store, "state", return_value={"storylines": []}), \
                contextlib.redirect_stdout(_BrokenStdout()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["state"]), 1)
            self.assertEqual(cli.main(["--unknown"]), 1)


if __name__ == "__main__":
    unittest.main()
