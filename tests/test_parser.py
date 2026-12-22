"""Unit tests for the Carapace recursive-descent parser."""

from __future__ import annotations

import unittest

from carapace.ast import Group, SimpleCommand, Subshell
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


class TestParserPipelinesAndLists(unittest.TestCase):
    """Test pipelines, ! negation, &&/|| lists, and ;/& separators."""

    def test_negated_pipeline(self) -> None:
        """Verify ! prefix negates a multi-stage pipeline."""
        tree = parse("! echo a | grep b | wc -l")
        pipe = tree.items[0].and_or.first
        self.assertTrue(pipe.negated)
        self.assertEqual(len(pipe.commands), 3)

    def test_and_or_and_background_lists(self) -> None:
        """Verify &&, ||, ;, and & build the expected CommandList structure."""
        tree = parse("cmd1 && cmd2 || cmd3; sleep 1 & echo done")
        self.assertEqual(len(tree.items), 3)
        self.assertFalse(tree.items[0].background)
        self.assertEqual([op for op, _ in tree.items[0].and_or.rest], ["&&", "||"])
        self.assertTrue(tree.items[1].background)
        self.assertFalse(tree.items[2].background)


class TestParserGroupsAndSubshells(unittest.TestCase):
    """Test subshells ( ) and brace groups { } with redirections."""

    def test_subshell_with_trailing_redirect(self) -> None:
        """Verify ( ... ) parses inner CommandList and trailing redirection."""
        tree = parse("(echo a; echo b) > out.txt")
        node = tree.items[0].and_or.first.commands[0]
        assert isinstance(node, Subshell)
        self.assertEqual(len(node.body.items), 2)
        self.assertEqual(node.redirects[0].op, ">")
        self.assertEqual(node.redirects[0].target, "out.txt")

    def test_brace_group_in_pipeline(self) -> None:
        """Verify { ...; } parses inside a pipeline."""
        tree = parse("{ echo a; echo b; } | cat")
        pipe = tree.items[0].and_or.first
        self.assertEqual(len(pipe.commands), 2)
        self.assertIsInstance(pipe.commands[0], Group)


if __name__ == "__main__":
    unittest.main()
