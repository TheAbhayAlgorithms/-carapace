"""In-process coverage tests for expand, jobs, variables, lexer, and parser edge cases."""

from __future__ import annotations

import os
import signal
import unittest

from carapace.expand import expand_scalar, expand_words
from carapace.expand.arithmetic import evaluate_arithmetic
from carapace.expand.brace import expand_braces
from carapace.expand.parameter import ExpansionError
from carapace.jobs import JobSpecError, JobStatus, JobTable
from carapace.lexer import LexerError, tokenize
from carapace.parser import ParseError, parse
from carapace.variables import ReadonlyVariableError, ShellState


class TestExpandAndJobsEdgeCoverage(unittest.TestCase):
    """In-process tests for expansion, job table, variables, and lexer/parser edges."""

    def test_expand_brace_arith_parameter_and_split_edges(self) -> None:
        """Exercise brace ranges, arithmetic ternary/bitwise/unary, and parameter errors."""
        self.assertEqual(expand_braces("{1..3}"), ["1", "2", "3"])
        self.assertEqual(expand_braces("{z..a}"), ["{z..a}"])
        self.assertEqual(expand_braces(r"\{a,b\}"), [r"\{a,b\}"])

        st = ShellState(env={"A": "5", "B": "2"})
        self.assertEqual(evaluate_arithmetic("A > B ? (1 << 2) : (8 >> 1)", st), 4)
        self.assertEqual(evaluate_arithmetic("~0 & 7 | 8 ^ 1", st), 15)
        self.assertEqual(evaluate_arithmetic("!0 + +3 - -2 + (2 ** 3)", st), 14)
        self.assertEqual(evaluate_arithmetic("A == 5 && B != 3", st), 1)
        with self.assertRaises(ExpansionError):
            evaluate_arithmetic("1 / 0", st)
        with self.assertRaises(ExpansionError):
            evaluate_arithmetic("1 % 0", st)

        self.assertEqual(expand_scalar("${MISSING:-fallback}", st), "fallback")
        self.assertEqual(expand_scalar("${ASSIGNED:=val}", st), "val")
        self.assertEqual(st.get("ASSIGNED"), "val")
        with self.assertRaises(ExpansionError):
            expand_scalar("${MISSING:?must be set}", st)

        st.set_var("IFS", ":")
        words, _ = expand_words(["$X"], ShellState(env={"X": "a:b:c", "IFS": ":"}))
        self.assertEqual(words, ["a", "b", "c"])

    def test_job_table_ambiguous_and_variable_readonly(self) -> None:
        """Exercise JobTable ambiguous specs, %?substr, and ReadonlyVariableError."""
        table = JobTable()
        j1 = table.add_job(10, "sleep 10", [10], background=True)
        j2 = table.add_job(20, "sleep 20", [20], background=True)
        with self.assertRaises(JobSpecError):
            table.get_job("%sleep")
        with self.assertRaises(JobSpecError):
            table.get_job("badspec")
        table.mark_process_status(10, (signal.SIGSTOP << 8) | 0x7F)
        self.assertEqual(j1.status, JobStatus.STOPPED)
        self.assertEqual(table.get_job("%?20"), j2)

        st = ShellState(env={})
        st.mark_readonly("LOCKED", "1")
        with self.assertRaises(ReadonlyVariableError):
            st.set_var("LOCKED", "2")
        with self.assertRaises(ReadonlyVariableError):
            st.unset_var("LOCKED")

    def test_lexer_and_parser_error_edges(self) -> None:
        """Exercise lexer line continuations, comments, and parser syntax errors."""
        toks = tokenize("echo \\\nhi # comment\n")
        self.assertTrue(any(t.value == "echo" for t in toks))
        with self.assertRaises(LexerError):
            tokenize("echo 'unclosed")
        with self.assertRaises(ParseError):
            parse("if true; then echo")
        with self.assertRaises(ParseError):
            parse("case x in a) echo 1")


if __name__ == "__main__":
    unittest.main()
