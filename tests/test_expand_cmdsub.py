"""Tests for pipe-based command substitution."""

from __future__ import annotations

import unittest

from carapace.executor import Executor
from carapace.expand.command_sub import run_command_substitution
from carapace.parser import parse
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestCommandSubstitution(unittest.TestCase):
    """Verify $(...) runs in a forked subshell and strips trailing newlines."""

    def test_captures_stdout_strips_trailing_newlines_and_isolates_state(self) -> None:
        """Verify $(...) captures stdout, strips \\n, and does not mutate parent state."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)

            def runner(cmd_text: str, sub_state: ShellState) -> int:
                return Executor(sub_state).execute(parse(cmd_text))

            out, status = run_command_substitution(
                "INNER=yes; /bin/echo hello", state, runner
            )
            self.assertEqual(status, 0)
            self.assertEqual(out, "hello")
            self.assertIsNone(state.get("INNER"))


if __name__ == "__main__":
    unittest.main()
