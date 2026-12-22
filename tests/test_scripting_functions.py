"""Tests for shell functions, local variables, positional params, return, and recursion."""

from __future__ import annotations

import unittest

from tests.sandbox import Sandbox


class TestScriptingFunctions(unittest.TestCase):
    """Sandbox tests for FunctionDef, local scoping, positional params, and return."""

    def test_function_positional_params_local_and_return(self) -> None:
        """Verify function args ($1, $#), local shadowing, and return status."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "X=outer\n"
                    "greet() {\n"
                    "  local X=inner\n"
                    "  echo $X:$1:$#\n"
                    "  return 42\n"
                    "  echo unreachable\n"
                    "}\n"
                    "set -- orig1 orig2\n"
                    "greet alice bob\n"
                    "echo ret:$?:$X:$1:$#\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "inner:alice:2\nret:42:outer:orig1:2\n")

    def test_unset_f_and_recursion_depth_limit(self) -> None:
        """Verify unset -f removes a function and infinite recursion is bounded."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "f() { echo ok; }\n"
                    "f\n"
                    "unset -f f\n"
                    "f\n"
                    "echo after_unset:$?\n"
                    "inf() { inf; }\n"
                    "inf\n"
                    "echo after_rec:$?\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertIn("ok\n", res.stdout)
            self.assertIn("after_unset:127\n", res.stdout)
            self.assertIn("after_rec:1\n", res.stdout)
            self.assertIn("maximum function recursion depth exceeded", res.stderr)


if __name__ == "__main__":
    unittest.main()
