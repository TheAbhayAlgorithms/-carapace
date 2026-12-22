"""End-to-end tests for builtin dispatch and security guarantees."""

from __future__ import annotations

import io
import unittest

from carapace.builtins import is_special_builtin
from carapace.executor import Executor
from carapace.parser import parse
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestBuiltinDispatch(unittest.TestCase):
    """Verify Executor dispatches special/regular builtins and REPL handles exit."""

    def test_special_vs_regular_classification(self) -> None:
        """Verify POSIX special builtins are separated from regular builtins."""
        for name in ("exit", "export", "unset", "readonly", "set", "shift", ".", "eval", "exec", "trap"):
            self.assertTrue(is_special_builtin(name), name)
        for name in ("cd", "pwd", "echo", "printf", "read", "test", "[", "true", "false", "help"):
            self.assertFalse(is_special_builtin(name), name)

    def test_executor_runs_builtins_end_to_end(self) -> None:
        """Verify Executor dispatches echo, test, export, and exit in Sandbox."""
        with Sandbox() as sb:
            out = io.StringIO()
            state = ShellState(env=sb.env)
            exe = Executor(state, stdout=out, stderr=io.StringIO())
            status = exe.execute(parse("export GREETING=hi; echo ok && test -n hi"))
            self.assertEqual(status, 0)
            self.assertEqual(out.getvalue().strip(), "ok")
            self.assertEqual(state.export_env()["GREETING"], "hi")

            res = sb.run_carapace(stdin_data="echo hi\nexit 7\n")
            self.assertEqual(res.returncode, 7)
            self.assertIn("hi", res.stdout)

    def test_builtin_errors_sanitize_ansi_and_omit_env_values(self) -> None:
        """Verify builtin error messages escape ANSI codes and never print env values."""
        with Sandbox() as sb:
            err = io.StringIO()
            env = dict(sb.env)
            env["SECRET_KEY"] = "super_secret_token_value"
            state = ShellState(env=env)
            state.mark_readonly("SECRET_KEY")
            exe = Executor(state, stdout=io.StringIO(), stderr=err)

            exe.execute(parse("export SECRET_KEY=new; unset SECRET_KEY; cd bad\x1b[31mdir"))
            err_text = err.getvalue()
            self.assertNotIn("super_secret_token_value", err_text)
            self.assertNotIn("\x1b", err_text)
            self.assertIn(r"\x1b", err_text)


if __name__ == "__main__":
    unittest.main()
