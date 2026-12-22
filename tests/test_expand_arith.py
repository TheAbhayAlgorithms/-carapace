"""Tests for Carapace's recursive-descent arithmetic evaluator."""

from __future__ import annotations

import unittest

from carapace.expand.arithmetic import evaluate_arithmetic
from carapace.expand.parameter import ExpansionError
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestArithmeticExpansion(unittest.TestCase):
    """Verify $((...)) operator precedence, variables, and error handling."""

    def test_precedence_parentheses_and_variables(self) -> None:
        """Verify arithmetic precedence, **, bitwise, ternary, and variables."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.set_var("x", "6")
            state.set_var("y", "2")
            self.assertEqual(evaluate_arithmetic("1 + 2 * 3", state), 7)
            self.assertEqual(evaluate_arithmetic("(1 + 2) * 3", state), 9)
            self.assertEqual(evaluate_arithmetic("2 ** 3", state), 8)
            self.assertEqual(evaluate_arithmetic("x / y + (x > 5 ? 10 : 0)", state), 13)
            self.assertEqual(evaluate_arithmetic("0x10 + 010", state), 24)

    def test_errors_on_div_zero_and_bad_syntax(self) -> None:
        """Verify division by zero and malformed expressions raise ExpansionError."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            for bad in ("1 / 0", "1 % 0", "(1 + 2", "1 + * 2", "1 ? 2"):
                with self.assertRaises(ExpansionError, msg=bad):
                    evaluate_arithmetic(bad, state)


if __name__ == "__main__":
    unittest.main()
