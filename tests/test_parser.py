"""Unit tests for the Carapace recursive-descent parser."""

from __future__ import annotations

import unittest

from carapace.ast import SimpleCommand
from carapace.parser import parse


class TestParserSimpleCommands(unittest.TestCase):
    """Test simple commands, prefix assignments, and redirections."""

    def test_empty_and_whitespace_only_input(self) -> None:
        """Verify empty or comment-only input produces an empty CommandList."""
        self.assertEqual(parse("").items, [])
        self.assertEqual(parse("   # comment\n\n").items, [])

    def test_simple_command_with_assignments_and_args(self) -> None:
        """Verify leading NAME=VAL assignments are separated from command words."""
        tree = parse("FOO=1 BAR=two echo baz=3")
        cmd = tree.items[0].and_or.first.commands[0]
        assert isinstance(cmd, SimpleCommand)
        self.assertEqual([(a.name, a.value) for a in cmd.assignments], [("FOO", "1"), ("BAR", "two")])
        self.assertEqual(cmd.words, ["echo", "baz=3"])

    def test_redirections_with_io_number_and_heredoc(self) -> None:
        """Verify redirections attach fd, operator, target, and heredoc body."""
        tree = parse("cat 0<in.txt 2>>err.log <<'EOF'\nline1\nEOF\n")
        cmd = tree.items[0].and_or.first.commands[0]
        assert isinstance(cmd, SimpleCommand)
        self.assertEqual(cmd.words, ["cat"])
        self.assertEqual(len(cmd.redirects), 3)
        self.assertEqual((cmd.redirects[0].fd, cmd.redirects[0].op, cmd.redirects[0].target), (0, "<", "in.txt"))
        self.assertEqual((cmd.redirects[1].fd, cmd.redirects[1].op, cmd.redirects[1].target), (2, ">>", "err.log"))
        self.assertEqual(cmd.redirects[2].op, "<<")
        self.assertEqual(cmd.redirects[2].heredoc_body, "line1\n")
        self.assertTrue(cmd.redirects[2].heredoc_quoted)


if __name__ == "__main__":
    unittest.main()
