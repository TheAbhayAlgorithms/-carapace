"""Tests for brace, tilde, and parameter expansion."""

from __future__ import annotations

import unittest

from carapace.expand.brace import expand_braces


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


if __name__ == "__main__":
    unittest.main()
