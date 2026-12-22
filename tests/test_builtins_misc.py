"""Tests for alias, unalias, history, trap, wait, kill, umask, help, and explain."""

from __future__ import annotations

import io
import os
import unittest

from carapace.builtins import BuiltinContext
from carapace.builtins.env_misc import (
    builtin_alias,
    builtin_explain,
    builtin_help,
    builtin_history,
    builtin_kill,
    builtin_trap,
    builtin_umask,
    builtin_unalias,
    builtin_wait,
)
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestMiscBuiltins(unittest.TestCase):
    """Verify alias, history, trap, wait, kill, umask, help, and explain."""

    def test_alias_unalias_and_history_clear(self) -> None:
        """Verify alias/unalias and history -c."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.history_entries.extend(["echo 1", "pwd"])
            out = io.StringIO()
            ctx = BuiltinContext(state, io.StringIO(), out, io.StringIO())

            self.assertEqual(builtin_alias(["ll=ls -la"], ctx), 0)
            self.assertEqual(state.aliases["ll"], "ls -la")
            self.assertEqual(builtin_unalias(["ll"], ctx), 0)
            self.assertNotIn("ll", state.aliases)

            self.assertEqual(builtin_history(["-c"], ctx), 0)
            self.assertEqual(state.history_entries, [])

    def test_trap_wait_kill_and_umask(self) -> None:
        """Verify trap registration, wait with no children, kill error, and umask."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            out = io.StringIO()
            err = io.StringIO()
            ctx = BuiltinContext(state, io.StringIO(), out, err)

            self.assertEqual(builtin_trap(["echo bye", "SIGINT"], ctx), 0)
            self.assertEqual(state.traps["INT"], "echo bye")
            self.assertEqual(builtin_wait([], ctx), 0)
            self.assertEqual(builtin_kill(["not_a_pid"], ctx), 1)

            orig = os.umask(0o077)
            try:
                self.assertEqual(builtin_umask(["027"], ctx), 0)
                out_u = io.StringIO()
                ctx_u = BuiltinContext(state, io.StringIO(), out_u, err)
                self.assertEqual(builtin_umask([], ctx_u), 0)
                self.assertEqual(out_u.getvalue().strip(), "0027")
            finally:
                os.umask(orig)

    def test_help_and_explain_builtins(self) -> None:
        """Verify help lists builtins and explain prints AST without executing."""
        with Sandbox() as sb:
            out = io.StringIO()
            ctx = BuiltinContext(ShellState(env=sb.env), io.StringIO(), out, io.StringIO())
            self.assertEqual(builtin_help(["exit", "cd"], ctx), 0)
            self.assertIn("special builtin", out.getvalue())
            self.assertIn("regular builtin", out.getvalue())

            out_ex = io.StringIO()
            ctx_ex = BuiltinContext(ShellState(env=sb.env), io.StringIO(), out_ex, io.StringIO())
            self.assertEqual(builtin_explain(["echo ok"], ctx_ex), 0)
            self.assertIn("Tokens:", out_ex.getvalue())
            self.assertIn("AST:", out_ex.getvalue())


if __name__ == "__main__":
    unittest.main()
