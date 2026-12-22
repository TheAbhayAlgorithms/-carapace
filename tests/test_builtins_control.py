"""Tests for exit, true, false, source/., eval, and exec builtins."""

from __future__ import annotations

import io
import unittest

from carapace.builtins import BuiltinContext, ShellExit
from carapace.builtins.control import (
    builtin_eval,
    builtin_exec,
    builtin_exit,
    builtin_false,
    builtin_source,
    builtin_true,
)
from carapace.executor import Executor
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestControlBuiltins(unittest.TestCase):
    """Verify true, false, exit, eval, source, and exec."""

    def test_true_false_and_exit(self) -> None:
        """Verify true returns 0, false returns 1, and exit raises ShellExit."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            ctx = BuiltinContext(state, io.StringIO(), io.StringIO(), io.StringIO())
            self.assertEqual(builtin_true([], ctx), 0)
            self.assertEqual(builtin_false([], ctx), 1)
            with self.assertRaises(ShellExit) as exc:
                builtin_exit(["42"], ctx)
            self.assertEqual(exc.exception.code, 42)

    def test_eval_and_source_execute_carapace_ast(self) -> None:
        """Verify eval and source/. parse and execute Carapace scripts safely."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            exe = Executor(state, stderr=io.StringIO())
            ctx = BuiltinContext(state, io.StringIO(), io.StringIO(), io.StringIO(), executor=exe)

            self.assertEqual(builtin_eval(["EVAL_VAR=ok"], ctx), 0)
            self.assertEqual(state.get("EVAL_VAR"), "ok")

            script = sb.work / "init.sh"
            script.write_text("SOURCED=yes\n", encoding="utf-8")
            self.assertEqual(builtin_source([str(script), "arg1"], ctx), 0)
            self.assertEqual(state.get("SOURCED"), "yes")

    def test_exec_missing_command_returns_127(self) -> None:
        """Verify exec returns 127 when target executable is not found."""
        with Sandbox() as sb:
            err = io.StringIO()
            ctx = BuiltinContext(ShellState(env=sb.env), io.StringIO(), io.StringIO(), err)
            self.assertEqual(builtin_exec(["no_such_binary_xyz"], ctx), 127)
            self.assertIn("not found", err.getvalue())


if __name__ == "__main__":
    unittest.main()
