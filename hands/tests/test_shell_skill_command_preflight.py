"""Regression tests for brain/skills/shell/__init__.py command preflight checker."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
INIT_PATH = REPO / "brain" / "skills" / "shell" / "__init__.py"


def _load_mod():
    assert INIT_PATH.is_file(), f"missing {INIT_PATH}"
    spec = importlib.util.spec_from_file_location("shell_skill_command_preflight_test", INIT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class ShellSkillCommandPreflightTest(unittest.TestCase):
    def test_loads_checked_policy_and_accepts_valid_commands(self) -> None:
        mod = _load_mod()
        pol = mod.load_shell_policy()
        self.assertIn("grep", pol.allowed_programs)
        self.assertIn("rev-parse", pol.git_subcommands)
        self.assertIn("npx", pol.refused_runners)
        self.assertIn("wallet", pol.closed_hands)

        for cmd in (
            "git -C work/lib rev-parse HEAD",
            "grep -r 'needle' --include '*.py' repo && head -n 20 work/out.txt",
            'bin/teeny pr "$(cat work/pr.json)"',
            "timeout 120 npm test 2>&1",
            "hands/x metrics list --days 14",
        ):
            res = mod.check_shell_command(cmd, pol)
            self.assertTrue(res["ok"], f"{cmd} -> {res}")

    def test_refuses_disallowed_programs_closed_hands_and_syntax_escapes(self) -> None:
        mod = _load_mod()
        pol = mod.load_shell_policy()
        for bad in (
            "cd work/lib",
            "hands/wallet balance",
            "npx vitest",
            "pnpm dlx create-next-app",
            "git clone -c core.sshCommand=evil https://example.com/r.git",
            "git --exec-path=/tmp status",
            "find repo -name '*.py' -delete",
            "sort -o out.txt in.txt",
            "jq -f filter.jq data.json",
            "FOO=1 ls",
            "ls *.py",
            "echo $HOME",
            "(ls && pwd)",
            "ls\npwd",
            "ls &",
        ):
            res = mod.check_shell_command(bad, pol)
            self.assertFalse(res["ok"], f"expected refusal for: {bad}")

    def test_cli_json_output_and_detached_stdout_guard(self) -> None:
        mod = _load_mod()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mod.main(["--check", "git status"]), 0)
        self.assertTrue(json.loads(out.getvalue())["ok"])

        out_bad = io.StringIO()
        with contextlib.redirect_stdout(out_bad):
            self.assertEqual(mod.main(["--check", "hands/wallet pay"]), 1)
        self.assertFalse(json.loads(out_bad.getvalue())["ok"])

        detached = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        detached.detach()
        with contextlib.redirect_stdout(detached):
            self.assertEqual(mod.main(["--check", "git status"]), 1)


if __name__ == "__main__":
    unittest.main()
