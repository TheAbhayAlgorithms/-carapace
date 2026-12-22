"""Tests for brace, tilde, and parameter expansion."""

from __future__ import annotations

import unittest

from carapace.expand.brace import expand_braces
from carapace.expand.parameter import ExpansionError, expand_braced_param
from carapace.expand.tilde import expand_tilde
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestBraceExpansion(unittest.TestCase):
    """Verify brace expansion lists, ranges, and quote respect."""

    def test_lists_and_integer_ranges(self) -> None:
        """Verify {a,b,c} and {1..3} / {3..1} expand in order."""
        self.assertEqual(expand_braces("pre_{a,b}_post"), ["pre_a_post", "pre_b_post"])
        self.assertEqual(expand_braces("f{1..3}.txt"), ["f1.txt", "f2.txt", "f3.txt"])
        self.assertEqual(expand_braces("{3..1}"), ["3", "2", "1"])

    def test_quoted_or_escaped_braces_are_not_expanded(self) -> None:
        """Verify quoted or ${...} braces are left untouched."""
        self.assertEqual(expand_braces("'{a,b}'"), ["'{a,b}'"])
        self.assertEqual(expand_braces('"{a,b}"'), ['"{a,b}"'])
        self.assertEqual(expand_braces("${x:-a,b}"), ["${x:-a,b}"])


class TestTildeAndParameterExpansion(unittest.TestCase):
    """Verify tilde expansion and all POSIX ${...} parameter forms."""

    def test_tilde_expansion(self) -> None:
        """Verify ~ and ~/path expand using HOME while quoted/named stays literal."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            self.assertEqual(expand_tilde("~", state), str(sb.home))
            self.assertEqual(expand_tilde("~/docs", state), str(sb.home / "docs"))
            self.assertEqual(expand_tilde("'~'", state), "'~'")

    def test_parameter_modifiers_length_and_trimming(self) -> None:
        """Verify :-, :=, :?, :+, #, %, %%, #, ##, and nounset."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.set_var("FILE", "archive.tar.gz")
            state.set_var("EMPTY", "")

            self.assertEqual(expand_braced_param("MISSING:-def", state), "def")
            self.assertEqual(expand_braced_param("EMPTY:-def", state), "def")
            self.assertEqual(expand_braced_param("ASSIGN:=val", state), "val")
            self.assertEqual(state.get("ASSIGN"), "val")
            self.assertEqual(expand_braced_param("FILE:+yes", state), "yes")
            self.assertEqual(expand_braced_param("#FILE", state), "14")
            self.assertEqual(expand_braced_param("FILE%.gz", state), "archive.tar")
            self.assertEqual(expand_braced_param("FILE%%.*", state), "archive")
            self.assertEqual(expand_braced_param("FILE#*.", state), "tar.gz")
            self.assertEqual(expand_braced_param("FILE##*.", state), "gz")

            with self.assertRaises(ExpansionError):
                expand_braced_param("MISSING:?must be set", state)

            state.options.add("u")
            with self.assertRaises(ExpansionError):
                expand_braced_param("UNBOUND", state)


if __name__ == "__main__":
    unittest.main()
